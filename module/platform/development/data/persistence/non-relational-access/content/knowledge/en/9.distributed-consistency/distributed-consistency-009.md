# Định tuyến đọc theo yêu cầu nghiệp vụ thay vì chỉ theo độ trễ

## 1. Nút đọc gần nhất chưa chắc trả lời đúng câu hỏi

Một ứng dụng Java sử dụng cơ sở dữ liệu phân tán thường có nhiều nơi có thể nhận truy vấn đọc: primary, secondary, replica địa phương, bản sao ở data center khác, cache Redis hoặc một projection được cập nhật bất đồng bộ. Chọn nút có độ trễ mạng thấp nhất giúp phản hồi nhanh hơn trong một số tình huống, nhưng không bảo đảm giá trị trả về đáp ứng **yêu cầu nghiệp vụ về độ mới và tính nhất quán**.

Hãy xem hệ thống giao vận:

1. Nhân viên quét hàng và nhận phản hồi “đã cập nhật trạng thái giao thành công”.
2. Ngay sau đó, nhân viên mở màn hình xác nhận để in biên nhận.
3. Ứng dụng đọc từ một replica gần người dùng nhất nhưng replica chưa nhận được bản ghi mới.
4. Màn hình hiển thị “đang vận chuyển”, mặc dù thao tác ghi đã được ứng dụng xác nhận.

Một replica có thể rất nhanh mà vẫn trả **trạng thái quá cũ**. Với màn hình danh sách gợi ý, điều đó có thể chấp nhận; với bước hoàn tất giao hàng hoặc giải ngân, nó có thể gây sai quyết định.

Trong chương **Nhất quán phân tán** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ta tìm hiểu cách ứng dụng Java truy cập MongoDB (document), Redis (key-value), Cassandra (wide-column), Neo4j (graph). Bài này tập trung vào câu hỏi: **định tuyến một lần đọc tới đâu, dưới chính sách nào và xác minh kết quả ra sao**, khi hệ thống phân tán có replication, failover và nhiều kiểu truy cập.

Mục tiêu không phải biến mọi lần đọc thành “mạnh nhất” hay mọi lần đọc thành “nhanh nhất”, mà là **dùng chính sách phù hợp với hành động nghiệp vụ** và đo được sự đánh đổi giữa độ mới, khả dụng, độ trễ và chi phí.

## 2. Phân biệt yêu cầu nghiệp vụ với thuật ngữ nhất quán

Trước khi quyết định primary hay replica, đội phát triển cần diễn đạt trải nghiệm mà người dùng hoặc quy trình nghiệp vụ phải nhận được.

| Yêu cầu | Diễn giải có thể kiểm thử | Ví dụ |
| --- | --- | --- |
| **Read-your-writes (RYW)** | Sau khi một người dùng đã nhận xác nhận ghi, các lần đọc tiếp theo của họ không được nhìn thấy phiên bản trước thao tác đó trong phạm vi bảo đảm đã xác định | Sửa địa chỉ giao rồi tải lại |
| **Monotonic reads** | Trong cùng luồng người dùng, không nhìn thấy phiên bản cũ hơn phiên bản đã quan sát | Trang trạng thái không đi từ `delivered` về `in_transit` |
| **Causal consistency** | Những thao tác có quan hệ nhân quả được quan sát theo thứ tự phù hợp; thường cần ngữ cảnh phiên/bookmark hoặc cơ chế tương đương | Đọc dữ liệu sau khi ghi phụ thuộc |
| **Bounded staleness** | Dữ liệu được phép cũ trong ngân sách cụ thể, ví dụ tối đa 30 giây, nếu hệ thống có cách đo/chứng minh | Bảng thống kê vận hành |
| **Eventual consistency** | Khi không còn cập nhật mới và hệ hoạt động bình thường theo các giả thiết đã nêu, các bản sao cuối cùng hội tụ; không hứa thời hạn cố định | Dữ liệu gợi ý ít quan trọng |
| **Linearizability** | Các thao tác được quan sát như xảy ra nguyên tử tại một điểm giữa lúc gọi và trả lời, bảo toàn thứ tự thực tế giữa các thao tác đã hoàn thành | Quyết định duy nhất cho một tài nguyên nếu thực sự yêu cầu |
| **Snapshot/transactional read** | Các dữ liệu được đọc thuộc một ảnh chụp có quy tắc nhất quán đã cam kết | Báo cáo hoặc thao tác đọc nhiều thực thể liên quan |

Những tính chất này **không đồng nghĩa**. Chẳng hạn, đọc từ primary không tự làm một chuỗi gồm nhiều thao tác trên nhiều kho trở thành transaction; đọc ở mức quorum không tự biến mọi phép ghi có điều kiện thành linearizable; một cache có TTL 30 giây không bảo đảm dữ liệu cũ **không quá 30 giây** nếu cơ chế invalidation và refresh không đúng.

Trong thiết kế thực tế, hãy viết ngắn gọn một **hợp đồng độ mới** cho từng thao tác, ví dụ:

> “Sau khi thao tác đổi trạng thái kiện hàng trả về thành công, cùng phiên người dùng phải đọc được phiên bản trạng thái ít nhất bằng phiên bản vừa xác nhận. Nếu không thể đáp ứng trong 2 giây, trả lỗi tạm thời; không hiển thị dữ liệu cũ như thể đó là trạng thái cuối cùng.”

Ngưỡng 2 giây ở đây là ví dụ học tập, không phải tính năng cố định của một database.

### 2.1. Từ “đọc mạnh” thường quá mơ hồ

Cần làm rõ **phạm vi**:

- Một giá trị/khóa? Một document? Một partition? Nhiều bản ghi?
- Cùng phiên đọc, cùng user, hay mọi client trên toàn hệ thống?
- Trong một data center hay trên nhiều vùng địa lý?
- Hành vi khi mất kết nối giữa các nút là trả lỗi, chờ, hay trả bản sao cũ?
- Ghi thế nào được coi là “đã xác nhận”: server nhận lệnh, nhiều replica xác nhận, hay giao dịch đã commit ở mức yêu cầu?

Nếu không định nghĩa phạm vi, câu “dùng strong consistency cho đơn hàng” không thể chuyển thành cấu hình driver và kiểm thử đáng tin cậy.

## 3. Phân loại luồng đọc bằng nhu cầu nghiệp vụ

Lấy ví dụ hệ thống bán hàng đa vùng:

| Mã | Đường đọc | Độ mới mong muốn | Nếu nguồn phù hợp không sẵn sàng | Chọn đường đọc theo ý định |
| --- | --- | --- | --- | --- |
| R1 | Kiểm tra đơn ngay sau thanh toán | Thấy trạng thái đã ghi và xác nhận | Trả trạng thái “đang xác minh”/lỗi tạm thời, không khẳng định chưa thanh toán | Nguồn có thẩm quyền, có cơ chế quan sát phiên bản |
| R2 | Xác nhận giữ tồn kho | Đủ mạnh để không quyết định vượt tồn | Từ chối hoặc trì hoãn, không dựa vào cache cũ | Thao tác nguyên tử/có điều kiện tại nguồn tồn kho |
| R3 | Trang chi tiết đơn của người vừa sửa | Read-your-writes trong phiên | Có thể chờ có giới hạn, sau đó trả lỗi rõ | Ưu tiên đường hỗ trợ RYW, mang theo phiên bản đã ghi |
| R4 | Trang theo dõi công khai | Có thể cũ vài giây theo SLO được chốt | Có thể hiển thị “cập nhật lúc …” nếu dữ liệu đủ mới | Replica/cache có kiểm soát độ cũ |
| R5 | Bảng thống kê theo giờ | Chấp nhận trễ theo chu kỳ tổng hợp | Hiển thị watermark hoặc thời điểm cập nhật | Projection/warehouse gần người dùng |
| R6 | Phân tích quan hệ rủi ro | Kết quả phải nhất quán với phiên bản dữ liệu được dùng để quyết định | Từ chối quyết định nếu projection chưa bắt kịp | Graph projection có kiểm chứng lag hoặc đọc nguồn phù hợp |

Bảng này chỉ mô tả **chính sách giả định**. Mỗi sản phẩm phải tự xác nhận ngưỡng thực tế với nghiệp vụ và SLO.

Điểm quan trọng: một API `GET /orders/{id}` có thể được gọi từ nhiều màn hình. Đường đọc dành cho trang lịch sử chấp nhận dữ liệu chậm cập nhật có thể **không** phù hợp với đường xác nhận chuyển tiền, dù đều lấy một `Order` theo cùng ID.

### 3.1. Đừng lấy “đọc lại” thay cho quy tắc ghi đúng

Với bất biến “không bán quá số lượng tồn”, nếu hai client cùng đọc số tồn bằng 1 rồi cùng trừ 1, chọn replica nào đọc nhanh hơn **không đủ** để bảo vệ bất biến. Cần một thao tác kiểm tra và cập nhật tồn kho **nguyên tử/có điều kiện** tại nguồn có thẩm quyền, theo khả năng của kho và mô hình giao dịch.

Định tuyến đọc giúp đáp ứng hợp đồng quan sát dữ liệu; nó **không thay thế** điều kiện ghi, khóa, transaction hoặc idempotency cần thiết cho quy trình nghiệp vụ.

## 4. Vẽ đường đi của dữ liệu trước khi chọn read preference

Một hệ thống dùng nhiều kho có thể trông như sau:

```mermaid
flowchart TB
    A[Java application] --> P[Business read policy]
    P -->|Quyết định quan trọng| S[(Authoritative write store)]
    S --> E[Outbox / change feed]
    E --> C[(Redis cache)]
    E --> H[(Read replica / materialized view)]
    E --> G[(Neo4j graph projection)]
    P -->|Có thể cũ trong giới hạn| C
    P -->|Truy vấn lịch sử| H
    P -->|Duyệt quan hệ| G
    P --> V[Verify version / freshness / scope]
    S --> V
    C --> V
    H --> V
    G --> V
    V --> R[Result or controlled failure]
```

Một kho có thẩm quyền không nhất thiết là MongoDB. Nó có thể là kho khác tùy khả năng bảo vệ bất biến và giao dịch. Sơ đồ cũng không đòi triển khai đồng thời bốn kho; **mỗi bản sao bổ sung thêm chi phí đồng bộ, xử lý lỗi và khôi phục**.

Các quyết định cần được ghi rõ:

1. **Nguồn có thẩm quyền:** khi nhiều bản sao lệch nhau, hệ thống tin nguồn nào để ra quyết định?
2. **Ranh giới xác nhận ghi:** lúc nào ứng dụng được phép nói “đã lưu”?
3. **Đường sao chép:** replica đồng bộ theo cơ chế nào, projection cập nhật qua sự kiện hay batch, có mất/thứ tự sai/lặp event không?
4. **Dấu mốc độ mới:** version, sequence, offset hoặc watermark nào đủ để biết đã theo kịp?
5. **Hành vi khi mất bằng chứng:** nếu không thể xác minh độ mới, có được trả dữ liệu cũ, hay phải từ chối có kiểm soát?

Một chỉ số `latency=10 ms` không trả lời được câu hỏi số 4.

## 5. Những tín hiệu có thể dùng để quyết định đường đọc

Dưới đây là các yếu tố mà một bộ định tuyến đọc có thể xem xét. Không phải driver nào cũng hỗ trợ tất cả; ứng dụng có thể phải phối hợp với tầng domain, gateway, cache hoặc một service riêng.

| Tín hiệu | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| Vai trò server | Primary, secondary, leader, reader, writer | Vai trò không tự chứng minh dữ liệu “mới nhất” trong mọi phạm vi |
| Địa lý/DC | Nút gần người dùng hoặc trong vùng dữ liệu được phép | Gần không đồng nghĩa đủ mới hoặc có đủ quyền |
| Read preference | Mong muốn chọn nhóm node được phép đọc | Là ý định chọn nơi đọc, không thay thế read concern |
| Read/write concern hoặc consistency level | Mức xác nhận/đồng bộ mà thao tác yêu cầu | Phải kết hợp với cấu hình replication và phạm vi thao tác |
| Version/sequence | Mốc tối thiểu mà client đã thấy hoặc vừa ghi | Phải có định nghĩa thứ tự và được trả/kiểm tra nhất quán |
| Replication lag/watermark | Độ trễ của một replica hoặc projection | Metric lag không luôn đủ chứng minh từng khóa đã cập nhật |
| Trạng thái transaction/session | Ngữ cảnh nhân quả hoặc ảnh chụp phù hợp | Có giới hạn vòng đời, chi phí và cách truyền giữa request |
| Deadline và trạng thái lỗi | Có đủ thời gian chờ nguồn thỏa hợp đồng không? | Chờ vô hạn gây lỗi khả dụng; fallback sai làm hỏng tính đúng |
| Quyền dữ liệu | Nút/region nào được phép nhận dữ liệu | Ràng buộc pháp lý/bảo mật có thể ưu tiên hơn độ trễ |

Nếu API phát hiện bản sao trả `version=42` nhưng client cần ít nhất `version=43`, nó **không được coi phản hồi 42 là thành công đáp ứng read-your-writes**. Hệ thống có thể thử đọc lại có giới hạn ở nguồn phù hợp hoặc trả lỗi rõ ràng.

### 5.1. Đừng đo lag theo đồng hồ không tin cậy một cách mù quáng

Một cơ chế phổ biến là so `now - updatedAt`. Nhưng đồng hồ JVM, đồng hồ server và thời điểm nghiệp vụ ghi có thể khác nhau; `updatedAt` có thể phản ánh thời gian sự kiện phát sinh chứ không phải thời điểm replication hoàn tất. Một bản ghi tồn tại từ 5 ngày trước cũng không có nghĩa nó đã stale nếu nó chưa từng được cập nhật.

Để kiểm tra **“replica đã thấy ít nhất thay đổi X chưa?”**, một version/sequence hoặc token nhân quả phù hợp thường có ý nghĩa hơn một timestamp ứng dụng không được đồng bộ. Với yêu cầu *bounded staleness*, phải định nghĩa rõ mốc nguồn, cách đo và sai số; nếu không đo được, hãy trả trạng thái **chưa thể xác minh**, thay vì khẳng định đáp ứng.

## 6. MongoDB: read preference không phải read concern

Trong MongoDB replica set, Java driver nhận biết primary/secondary thông qua cơ chế khám phá và theo dõi topology. Khi ứng dụng thực hiện lệnh đọc, có hai nhóm cấu hình cần phân biệt:

- **Read preference:** driver được phép chọn **loại server nào** để xử lý đọc, ví dụ `primary`, `secondary`, `secondaryPreferred` hoặc `nearest` (theo điều kiện chọn server).
- **Read concern:** xác định **ngữ nghĩa nhất quán/độ bền của dữ liệu được đọc** theo chế độ hỗ trợ, ví dụ `local`, `majority`, `snapshot` hoặc `linearizable` trong những điều kiện được sản phẩm cho phép.

Dùng `readPreference=nearest` vì latency thấp **không** tự bảo đảm dữ liệu mới hơn. Dùng `readConcern=majority` cũng **không** có nghĩa mọi lần đọc từ secondary luôn thấy bản ghi vừa được client khác commit. Cần xem xét yêu cầu phiên đọc, mức ghi, nguồn đọc và đường failover.

### 6.1. Chọn chính sách theo trường hợp

| Trường hợp | Ví dụ hướng cấu hình | Điều cần nhớ |
| --- | --- | --- |
| Cần đọc sau ghi trong luồng người dùng | Ưu tiên primary và duy trì ngữ cảnh cần thiết; cân nhắc causal session | Primary đơn lẻ không tự bảo vệ mọi chuỗi liên quan nhiều nguồn |
| Truy vấn báo cáo cho phép cũ | Có thể dùng secondary nếu replica lag đáp ứng ngân sách | `secondaryPreferred` có thể fallback theo chính sách; cần hiểu hành vi |
| Màn hình chỉ cần bản sao đã xác nhận majority | Đánh giá `readConcern=majority` với read preference phù hợp | Majority read không tự tương đương linearizable |
| Cần yêu cầu tuyến tính hóa cho một phép đọc được hỗ trợ | Xem điều kiện sử dụng `linearizable` trên primary cùng mức write concern phù hợp | Chi phí, tính khả dụng và phạm vi áp dụng cần được kiểm thử |
| Cần snapshot của nhiều bản ghi | Xem session/transaction hoặc snapshot read phù hợp deployment | Chi phí giữ snapshot và thời hạn phải được kiểm soát |

Đây là gợi ý **để đánh giá**, không phải cấu hình chung áp dụng máy móc. Chẳng hạn, MongoDB đọc `linearizable` có những điều kiện áp dụng cụ thể, không phải một tùy chọn có thể trộn tùy ý với mọi read preference và mọi kiểu cluster.

### 6.2. Ví dụ Java phân biệt nơi đọc và mức read concern

```java
import com.mongodb.ReadConcern;
import com.mongodb.ReadPreference;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

// client được tạo/chia sẻ ở cấu hình ứng dụng.
final class MongoReadBindings {
    private final MongoCollection<Document> authoritativeReads;
    private final MongoCollection<Document> tolerantReads;

    MongoReadBindings(MongoClient client) {
        var source = client.getDatabase("shipping")
            .getCollection("shipments");

        // Đọc theo primary với dữ liệu đạt majority commit.
        // Không tự coi đây là bảo đảm tuyến tính hóa cho mọi thao tác.
        authoritativeReads = source
            .withReadPreference(ReadPreference.primary())
            .withReadConcern(ReadConcern.MAJORITY);

        // Chỉ dùng cho luồng chấp nhận độ trễ sao chép.
        tolerantReads = source
            .withReadPreference(ReadPreference.secondaryPreferred())
            .withReadConcern(ReadConcern.MAJORITY);
    }

    MongoCollection<Document> forImportantRead() {
        return authoritativeReads;
    }

    MongoCollection<Document> forTolerantRead() {
        return tolerantReads;
    }
}
```

Ví dụ này tách hai đường truy cập về **ý định định tuyến**. Nó không tự thực hiện kiểm tra version/lag. Một ứng dụng có thể cần xem kết quả đọc rồi so với `minVersion` và xử lý phản hồi stale theo chính sách, đặc biệt khi có nhiều writer, cache hoặc chuyển vùng.

### 6.3. Causal sessions và read-your-writes

MongoDB hỗ trợ cơ chế **causal consistency** với session trong điều kiện phù hợp, thường cần dùng read concern `majority` và write concern `majority` để có các bảo đảm nhân quả liên quan. Điểm cần kiểm tra:

- Ghi và đọc có chia sẻ đúng **ngữ cảnh phiên** không?
- Nếu hai API request khác nhau, ứng dụng làm sao truyền thông tin nhân quả hoặc session context phù hợp?
- Có lẫn đọc qua cache/projection không tham gia cùng cơ chế nhân quả không?
- Trong failover, retry có còn giữ kết quả đã ghi và thứ tự quan sát cần thiết không?

Không nên gắn nhãn “có read-your-writes” cho toàn hệ chỉ vì bật `retryWrites` hoặc chọn `primary`. Cần viết một bài thử **ghi thành công → đọc tức thì** có kiểm tra giá trị/phiên bản, chạy khi có tải và trong chuyển vai trò.

## 7. Redis: master, replica, cache và giới hạn của replication

Redis thường có đường đọc rất nhanh, nhưng độ mới phụ thuộc mô hình deployment:

- **Standalone:** đọc cùng instance nơi ghi tránh vấn đề replica lag nhưng vẫn cần xét durability và những thao tác khác cùng cập nhật.
- **Sentinel replication:** master nhận ghi, replica nhận bản sao qua replication; trong điều kiện thông thường replication có tính bất đồng bộ, nên replica có thể chậm.
- **Redis Cluster:** client chọn node theo hash slot; đọc từ replica cần chế độ client/hạ tầng phù hợp. Replica không mặc nhiên đáp ứng read-your-writes.
- **Redis làm cache:** dữ liệu có thể cũ vì TTL, invalidation trễ, cache fill sai thời điểm hoặc sự kiện cập nhật chưa đến, dù instance Redis vẫn hoàn toàn khỏe.

Ví dụ timeline:

```text
t0  Source of truth: order-101 = paid, version=8
t1  Application writes version=9 ("refunded") to source
t2  User sees "Refund accepted"
t3  Cache still serves version=8 ("paid"), very quickly
t4  Invalidation/update arrives, cache serves version=9
```

Tại `t3`, nhanh không đồng nghĩa đúng với màn hình xác nhận hoàn tiền. Một đường đọc cho phép eventual consistency có thể hiển thị `version=8` cùng thời gian cập nhật; một đường đọc bắt buộc thấy `version=9` phải kiểm tra phiên bản hoặc đọc nguồn có thẩm quyền.

### 7.1. Các cách thiết kế định tuyến đọc với cache

| Chiến lược | Có thể dùng khi | Rủi ro cần kiểm soát |
| --- | --- | --- |
| Cache-aside, miss đọc nguồn | Dữ liệu ít nhạy với độ mới hoặc có invalidation hiệu quả | Stale hit có thể tồn tại lâu hơn một thay đổi |
| Bỏ qua cache cho thao tác quan trọng | Giao dịch yêu cầu đọc nguồn có thẩm quyền | Tăng tải và latency ở nguồn chính |
| Cache có version/watermark | Cần đọc nhanh nếu bản sao đủ mới | Phải xác minh version có cùng nghĩa/nguồn |
| Chờ cache bắt kịp có deadline | Projection thường theo kịp nhanh và có tín hiệu tiến độ | Khi chậm/hỏng phải trả lỗi hoặc fallback rõ |
| Trả dữ liệu kèm “cập nhật lúc” | Người dùng có thể chấp nhận độ trễ có hiển thị | Timestamp không tự chứng minh version mới nhất |

Trong Redis, lệnh `WAIT` có thể chờ các replica xác nhận đã nhận lượng dữ liệu đã ghi theo kết nối và điều kiện hỗ trợ; **nó không tự biến Redis thành một hệ có strong consistency hoặc bảo đảm dữ liệu không mất sau mọi failover**. Cần phân biệt acknowledgment replication, persistence và tính đúng đắn của hoạt động nhiều bước.

### 7.2. Dữ liệu quan trọng không nên quyết định từ cache cũ

Một kiểm tra như “còn đủ tồn kho để giữ 2 sản phẩm?” không nên được thực hiện bằng cách đọc số lượng từ cache rồi gửi hai lệnh ghi không có điều kiện. Nếu sử dụng Redis làm nguồn có thẩm quyền cho một invariant, hãy thiết kế một thao tác nguyên tử/có điều kiện phù hợp và kiểm thử failover/durability. Nếu Redis chỉ là cache, thao tác giữ tồn cần được thực hiện tại **nguồn có thẩm quyền**.

Để tránh cache stampede, có thể kết hợp giới hạn đồng thời, coalescing, TTL jitter và bảo vệ lần tải lại, nhưng không được làm sai hợp đồng độ mới vì tối ưu hiệu năng.

## 8. Cassandra: consistency level và topology quyết định đường đọc

Cassandra có kiến trúc ngang hàng, trong đó client chọn một node làm **coordinator** cho truy vấn; coordinator phối hợp đọc từ các replica liên quan. Quy tắc chọn coordinator có thể ưu tiên data center địa phương hoặc token-aware routing, nhưng **coordinator gần không xác định đủ tính nhất quán của dữ liệu trả về**.

Đối với ứng dụng Java, hai nhóm quyết định thường tách nhau:

1. **Load balancing/driver routing:** chọn coordinator phù hợp với địa lý, data center và metadata token.
2. **Consistency level của statement:** quy định số bản sao cần đáp ứng theo mức như `ONE`, `LOCAL_ONE`, `QUORUM`, `LOCAL_QUORUM` (tùy deployment và thao tác).

### 8.1. Thí dụ đơn giản về quorum

Giả sử một data center có replication factor `RF = 3` cho partition đang xét, với các replica hoạt động theo mô hình replication thông thường. Một thiết kế có thể chọn:

```text
Write: LOCAL_QUORUM -> cần phản hồi từ 2 replica trong local DC
Read:  LOCAL_QUORUM -> cần phản hồi từ 2 replica trong local DC

R + W = 2 + 2 = 4 > RF (3)
```

Công thức `R + W > RF` mô tả điều kiện giao nhau theo cách diễn giải đơn giản trong phạm vi cùng tập replica, giả thiết liên quan và chế độ đọc/ghi. **Không được suy từ công thức đó rằng Cassandra tự có giao dịch tuyến tính hóa cho mọi thao tác**, đặc biệt khi nhiều cập nhật đồng thời, read/write tại nhiều DC, repair chưa hoàn tất, network partition hoặc yêu cầu compare-and-set. Các bất biến cần một quy trình kiểm thử riêng; thao tác điều kiện có thể cần Lightweight Transactions (LWT) theo khả năng và giới hạn của Cassandra.

### 8.2. Chọn consistency level theo use case

| Use case | Hướng đánh giá | Đánh đổi |
| --- | --- | --- |
| Timeline thống kê cho phép trễ | Có thể cân nhắc `LOCAL_ONE` | Latency/khả dụng tốt trong một số tình huống, nhưng có thể stale |
| Đọc sau ghi trong một DC | Cân nhắc `LOCAL_QUORUM` cho các thao tác tương ứng và kiểm thử | Có thể mất khả dụng khi không đủ replica đạt ngưỡng |
| Ghi/đọc xuyên DC | Đánh giá replication, CL và cách chuyển vùng | `LOCAL_QUORUM` ở DC A không đảm bảo ngay tức thì DC B đã theo kịp |
| Kiểm tra cập nhật có điều kiện | Đánh giá LWT và hợp đồng của thao tác | Chi phí cao hơn thao tác thông thường; không suy từ CL đọc đơn thuần |

Cassandra có các yêu cầu riêng đối với `SERIAL` / `LOCAL_SERIAL` trong quy trình LWT; chúng không phải nhãn chung thay thế mọi mức đọc/ghi. Cần dựa vào driver và tài liệu sản phẩm của deployment đang chạy.

### 8.3. Ví dụ đặt consistency level trên Java statement

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

final class CassandraStatusQuery {
    private final CqlSession session;

    CassandraStatusQuery(CqlSession session) {
        this.session = session;
    }

    String readStatus(String shipmentId) {
        var statement = SimpleStatement.newInstance(
                "SELECT status_code FROM shipment_state WHERE shipment_id = ?",
                shipmentId)
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);

        var row = session.execute(statement).one();
        return row == null ? null : row.getString("status_code");
    }
}
```

Đoạn mã giả định bảng `shipment_state` cho phép tra cứu bằng `shipment_id` là partition key. Nó minh họa nơi đặt **consistency level của thao tác đọc**; chưa có kiểm tra `minVersion`, quyền truy cập, deadline và cách xác định kết quả không tồn tại. Việc dùng `LOCAL_QUORUM` chỉ có ý nghĩa khi cấu hình replication/DC của keyspace tương ứng được xác minh.

Trong một hệ thống có nhiều use case, đừng ép toàn bộ truy vấn đọc dùng cùng CL chỉ vì nó nằm trong một `CqlSession`. Hãy xác định chính sách tại từng đường dữ liệu và đo kết quả theo loại thao tác.

## 9. Neo4j: reader/writer routing và bookmark cho quan hệ nhân quả

Neo4j cluster có thể định tuyến giao dịch đọc tới reader và giao dịch ghi tới writer theo routing table. Java driver có thể chọn mục tiêu dựa trên URI routing và kiểu giao dịch. Tuy nhiên, một reader ở gần có thể chưa quan sát được tất cả thay đổi vừa xảy ra trong một phiên khác.

Khi ứng dụng thực hiện:

```text
Write: tạo quan hệ (Customer)-[:PLACED]->(Order)
Read:  truy vấn các đơn của khách vừa tạo
```

thì đường đọc cần nêu rõ có yêu cầu **đọc sau ghi** không. Nếu có, hãy đánh giá **bookmark/causal chaining** do Neo4j driver cung cấp, cũng như cách truyền ngữ cảnh giữa các session/request. Bookmark giúp thiết lập điều kiện nhân quả theo khả năng của deployment, nhưng không làm một projection Redis/Cassandra bên ngoài tự tham gia cùng cơ chế đó.

### 9.1. Ví dụ Java: giao dịch đọc/ghi rõ mục đích

```java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

final class Neo4jOrderRelations {
    private final Driver driver;

    Neo4jOrderRelations(Driver driver) {
        this.driver = driver;
    }

    long countOrders(String customerId) {
        try (Session session = driver.session(
                SessionConfig.forDatabase("neo4j"))) {
            return session.executeRead(tx ->
                tx.run(
                    "MATCH (:Customer {id: $id})-[:PLACED]->(o:Order) "
                    + "RETURN count(o) AS total",
                    java.util.Map.of("id", customerId))
                .single()
                .get("total").asLong()
            );
        }
    }
}
```

`executeRead` là managed read transaction theo API driver tương ứng; với URI routing phù hợp, driver có thể chọn reader. Khi có chuỗi thao tác yêu cầu causal consistency, hãy tổ chức **session/bookmark manager** hoặc cơ chế tương ứng theo phiên bản driver. Đừng chỉ gọi hai session độc lập rồi mặc định lần đọc thứ hai luôn thấy kết quả của lần ghi đầu tiên.

Managed transaction callback có thể được chạy lại nếu driver áp dụng retry trên lỗi phù hợp. Không đặt side effect ngoài Neo4j (gửi email, gọi thanh toán) vào callback mà không có thiết kế idempotency.

### 9.2. Projection đồ thị không tự là nguồn quyết định cuối cùng

Nếu graph được cập nhật từ sự kiện đơn hàng qua pipeline bất đồng bộ, bookmark của chính Neo4j không chứng minh đã tiêu thụ **sự kiện nguồn** mới nhất. Khi ra quyết định rủi ro dựa trên graph, cần watermark/sequence cho projection, SLA đồng bộ và fallback phù hợp hoặc đưa quyết định về nguồn có thẩm quyền.

Cần phân biệt:

- **Nhất quán trong Neo4j cluster** theo giao dịch, routing và bookmark.
- **Nhất quán giữa Neo4j và kho nghiệp vụ khác** qua pipeline cập nhật.

Một cơ chế ở cấp database không tự giải quyết cơ chế ở cấp tích hợp giữa nhiều kho.


## 10. Thiết kế chính sách đọc ở tầng ứng dụng Java

Các khả năng khác nhau của driver nên được điều phối bởi **ý định nghiệp vụ rõ ràng**, không rải các cờ `readFromReplica=true` khắp controller.

Một thiết kế có thể chia ba lớp:

- **Use case / application service** chỉ rõ mức đảm bảo nó cần.
- **Repository port** diễn đạt hành vi đọc theo nghiệp vụ, ví dụ `readForConfirmation` khác `readForTracking`.
- **Adapter** chọn MongoDB read preference/read concern, Cassandra consistency level, Redis cache/source hoặc Neo4j routing/bookmark tương ứng; adapter phải trả lỗi nếu không thể đáp ứng cam kết.

```mermaid
flowchart TD
    REQ[Incoming Java API request] --> AUTH[Authenticate and authorize]
    AUTH --> NEED{What read guarantee is required?}
    NEED -->|Must observe committed change| A[Authoritative / causal read]
    NEED -->|Bounded stale allowed| B[Candidate replica / cache]
    NEED -->|Eventual read allowed| C[Replica / projection]
    A --> VERIFY[Validate status and minimum version]
    B --> PROOF{Freshness proof available?}
    PROOF -->|Yes, within budget| VERIFY
    PROOF -->|No| FALL[Fallback to adequate source or fail]
    FALL --> VERIFY
    C --> VERIFY
    VERIFY --> OK{Business contract satisfied?}
    OK -->|Yes| RES[Return data with appropriate freshness metadata]
    OK -->|No| ERR[Controlled unavailable / stale / unknown result]
```

Lưu ý: trong thực tế, một hệ thống có thể không có cách xác minh độ mới tuyệt đối ở cache. Khi đó không được gắn nhãn “đảm bảo cũ dưới 5 giây” chỉ vì đã đặt TTL 5 giây. Hoặc phải thay đổi yêu cầu và công bố dữ liệu *eventually consistent*, hoặc phải bổ sung tín hiệu/version đáng tin cậy.

### 10.1. Tách đường đọc yêu cầu phiên bản tối thiểu

Ví dụ Java 17 dưới đây minh họa cách làm cho hợp đồng nghiệp vụ rõ ràng. Giả định mỗi thay đổi trạng thái kiện hàng tại **cùng nguồn có thẩm quyền** tăng `version` theo một thứ tự đơn điệu; nguồn đọc và projection đều lưu đúng phiên bản đó.

```java
import java.time.Instant;
import java.util.Optional;

record ShipmentId(String value) {}
record ShipmentState(
    ShipmentId id,
    long version,
    String status,
    Instant updatedAt
) {}

record ReadFence(long minimumVersion) {
    ReadFence {
        if (minimumVersion < 0) {
            throw new IllegalArgumentException("negative version");
        }
    }
}

interface AuthoritativeShipmentReader {
    Optional<ShipmentState> find(ShipmentId id);
}

interface ShipmentReadProjection {
    Optional<ShipmentState> find(ShipmentId id);
}

final class StaleReadException extends RuntimeException {
    StaleReadException(String message) { super(message); }
}

final class ShipmentReadService {
    private final AuthoritativeShipmentReader authoritative;
    private final ShipmentReadProjection projection;

    ShipmentReadService(
        AuthoritativeShipmentReader authoritative,
        ShipmentReadProjection projection
    ) {
        this.authoritative = authoritative;
        this.projection = projection;
    }

    // Luồng quyết định: đọc từ nơi được thiết kế đáp ứng hợp đồng,
    // rồi xác minh dữ liệu không cũ hơn lần ghi đã được xác nhận.
    ShipmentState readForConfirmation(
        ShipmentId id, ReadFence fence
    ) {
        ShipmentState value = authoritative.find(id)
            .orElseThrow(() -> new IllegalStateException(
                "Missing authoritative shipment"));

        if (value.version() < fence.minimumVersion()) {
            throw new StaleReadException(
                "Authoritative read has not reached required version");
        }
        return value;
    }

    // Luồng theo dõi: có thể hiển thị projection.
    // Không tuyên bố bounded staleness từ timestamp ứng dụng.
    Optional<ShipmentState> readForTracking(ShipmentId id) {
        return projection.find(id);
    }
}
```

Mẫu này **chưa phải bộ router hoàn chỉnh**. Nó cố ý tách hai khả năng: luồng xác nhận đòi đủ phiên bản, luồng theo dõi có thể chấp nhận dữ liệu projection. Trường hợp projection không có dữ liệu có thể cần fallback theo chính sách. Lớp sản xuất còn cần quyền truy cập, deadline, timeout, quan sát, phân loại exception và kiểm tra mọi điều kiện mà nguồn có thẩm quyền hứa.

**Không lấy `version` từ một counter độc lập ở cache để so với version của nguồn chính.** Dấu mốc phải có cùng định nghĩa và phạm vi, ví dụ phiên bản trạng thái của chính `shipmentId` được sinh ra khi ghi thành công. Với nhiều thực thể liên quan, một version theo từng bản ghi có thể không đủ chứng minh snapshot nhất quán của toàn bộ giao dịch.

### 10.2. Truyền ngữ cảnh read-your-writes qua nhiều request

Giả sử `POST /shipments/{id}/status` trả:

```json
{
  "shipmentId": "S-101",
  "status": "delivered",
  "committedVersion": 43
}
```

Ngay sau đó, client gửi:

```text
GET /shipments/S-101/status
X-Min-Observed-Version: 43
```

Server cần xác minh danh tính, phạm vi phiên bản và tính hợp lệ của thông tin từ client. Header ở trên **chỉ là định dạng API minh họa**. Một client có thể cung cấp version không có thật hoặc đến từ tài nguyên khác; hệ thống không được coi header là bằng chứng đã ghi, hoặc cho phép truy cập trái quyền.

Luồng đọc có thể:

1. Đọc từ nguồn có khả năng đáp ứng yêu cầu.
2. So phiên bản quan sát với `minimumVersion` đã được xác thực/ràng buộc đúng đối tượng.
3. Nếu chưa đủ, chờ hoặc retry trong **deadline tổng** tới đường đọc phù hợp.
4. Nếu vẫn không đạt, trả trạng thái tạm thời chưa thể xác nhận, **không** trả phiên bản 42 như thể đã đạt 43.

Trong trường hợp liên quan session/bookmark của database, cần dùng đúng cơ chế nhân quả của driver. Một header phiên bản tự xây không tự thay thế được mọi bảo đảm của session và transaction.

### 10.3. Read policy không phải một enum “mạnh/yếu” duy nhất

Một `ReadPolicy.STRONG` nghe tiện nhưng mơ hồ. Hãy cân nhắc các thuộc tính tách biệt:

```java
import java.time.Duration;

enum FreshnessMode {
    AUTHORITATIVE,
    MINIMUM_VERSION,
    EVENTUAL
}

enum FailureBehavior {
    FAIL_CLOSED,
    FALLBACK_TO_AUTHORITATIVE,
    DISPLAY_STALE_WITH_LABEL
}

record ReadRequirements(
    FreshnessMode freshness,
    FailureBehavior onUnavailable,
    Duration deadline
) {}
```

Đây chỉ là cấu trúc mẫu để ghi nhận ý định; không nên cung cấp API cho caller chọn mọi tổ hợp tùy ý. Chẳng hạn, `MINIMUM_VERSION + DISPLAY_STALE_WITH_LABEL` **không thể** dùng cho một thao tác yêu cầu quyết định chính xác nếu nghiệp vụ đã cấm fallback stale. Các tổ hợp cần được kiểm soát bằng domain use case, policy validation hoặc các phương thức có tên rõ nghĩa.

## 11. Khi nguồn được chọn không sẵn sàng: ưu tiên đúng đắn trước độ trễ

Khi failover hoặc network partition xảy ra, có thể tồn tại replica vẫn phản hồi trong 5 ms nhưng chưa có thay đổi mới. Một đường đọc quan trọng có thể phải **trả lỗi tạm thời** thay vì lấy dữ liệu cũ từ replica.

| Tình huống lỗi | Đường đọc quan trọng | Đường đọc chấp nhận stale |
| --- | --- | --- |
| Không tìm được primary/writer hợp lệ | Chờ có deadline hoặc trả lỗi; không tự downgrade bảo đảm | Có thể dùng bản sao nếu chính sách cho phép và hiển thị độ mới |
| Replica địa phương chậm cập nhật | Không sử dụng nếu không đạt version/causal requirement | Có thể dùng nếu nằm trong ngân sách cũ cho phép |
| Replica đủ mới nhưng lỗi mạng | Chọn nơi khác đủ điều kiện hoặc trả lỗi | Có thể thử nơi khác, với retry có giới hạn |
| Cache Redis thiếu hoặc hết hạn | Đọc nguồn có thẩm quyền theo hợp đồng | Fallback hoặc hiển thị không có dữ liệu theo chính sách |
| Projection Neo4j chưa xử lý sự kiện mới | Không dựa vào graph để quyết định yêu cầu bản mới | Cho phép đọc lịch sử/phân tích có watermark rõ ràng |
| Timeout sau lần ghi trước đó | Chưa kết luận ghi thất bại; cần đối soát kết quả | Không dùng bản sao cũ để quyết định có cần ghi lại hay không |

Đây là điểm đánh đổi giữa **tính nhất quán và khả dụng khi có sự cố mạng**. Trong một phân hoạch mạng, có những bảo đảm khiến một thao tác phải chờ hoặc thất bại thay vì trả dữ liệu có thể sai. Không nên diễn giải CAP thành “cứ chọn một database là luôn mạnh hoặc luôn khả dụng”; lựa chọn thực tế phụ thuộc **thao tác, cấu hình và kiểu sự cố**.

### 11.1. Read fallback phải có chủ đích

Ví dụ sai:

```java
try {
    return readFromPrimary(orderId);
} catch (Exception ex) {
    return readFromAnyReplica(orderId); // âm thầm giảm bảo đảm
}
```

Nếu use case đang xác nhận thanh toán, fallback đó có thể khiến kết quả sai nhưng vẫn được gửi như một thành công.

Thay vào đó:

```java
OrderState readForPaymentConfirmation(OrderId id, long minVersion) {
    OrderState value = readFromApprovedSource(id);

    if (value.version() < minVersion) {
        throw new StaleReadException(
            "Payment state not sufficiently fresh");
    }
    return value;
}
```

Tên `readFromApprovedSource` trong ví dụ là **placeholder cho adapter đã thực hiện đúng chính sách**, không phải một API driver có sẵn. Còn cần xử lý timeout, not-found, sự cố mạng và nguồn không đáp ứng. Việc đọc tại một thời điểm không nhất thiết thay thế transaction khi nghiệp vụ cần hành động ghi tiếp dựa trên giá trị đọc.

### 11.2. Thiết kế ngân sách thời gian cho route đọc

Giả sử một API có deadline tổng 1.200 ms. Một chiến lược khả thi:

```text
0..100 ms    Kiểm tra scope, token phiên bản, điều kiện query.
100..800 ms  Thử đường đọc chính theo policy.
800..1100 ms Có thể retry/fallback chỉ tới đường vẫn giữ đúng bảo đảm.
1100..1200 ms Trả kết quả/timeout, ghi metric và trace.
```

Các khoảng chỉ **minh họa**. Trong thực tế phải tính cả xếp hàng, lấy connection từ pool, mạng, server selection, thời gian query, deserialize và retry. Đừng để từng tầng có timeout 2 giây độc lập khiến request tổng kéo dài quá deadline đã cam kết.

Một retry hợp lệ phải hỏi: thao tác đọc có idempotent không, lỗi có thể retry không, nguồn khác có đáp ứng độ mới không, còn đủ deadline không và tải retry có gây bão hay không?

## 12. Đọc từ nhiều vùng địa lý: không chỉ là bài toán ping

Ở hệ thống nhiều region, một cách tối ưu latency là đưa người dùng tới node gần nhất. Nhưng cần xét ba yếu tố riêng:

1. **Quy tắc nhất quán:** thao tác vừa ghi ở region A có bắt buộc nhìn thấy từ region B ngay không?
2. **Chủ quyền dữ liệu và bảo mật:** vùng B có được phép giữ hoặc xử lý dữ liệu đó không?
3. **Sẵn sàng và chi phí:** đọc xuyên vùng tăng RTT, chi phí băng thông và phụ thuộc mạng; chờ quorum xuyên vùng có thể tăng độ trễ hoặc lỗi.

Ví dụ người dùng ghi trạng thái tại region A, sau đó chuyển mạng sang region B. Nếu hệ thống không truyền ngữ cảnh phiên/phiên bản, một reader ở region B có thể trả phiên bản cũ. Lựa chọn hợp lý có thể là đọc từ nguồn có thẩm quyền ở region A, chờ bản sao B bắt kịp có deadline, hoặc báo dữ liệu chưa đồng bộ; **không phải mặc định luôn đọc ở B vì ping thấp**.

Đối với Cassandra, `LOCAL_QUORUM` ở một DC không tự chứng minh thay đổi mới nhất đã được nhân bản sang một DC khác. Đối với Redis replication/cache, độ trễ đồng bộ cũng cần được xem xét. Đối với MongoDB hoặc Neo4j, cấu hình routing và session/causal context phải được kiểm chứng khi truy cập qua nhiều khu vực.

## 13. Quan sát chất lượng đọc theo use case

Chỉ số `db_read_latency_ms` là cần thiết nhưng chưa đủ. Một luồng đọc nhanh mà sai phiên bản có thể là sự cố nghiệp vụ nghiêm trọng.

Các phép đo đáng theo dõi:

| Chỉ số | Câu hỏi trả lời |
| --- | --- |
| `read_latency_p50/p95/p99` theo use case | Người dùng phải chờ bao lâu, kể cả fallback/retry? |
| `read_route` theo nhóm chính sách | Đọc từ primary, replica, cache hay projection? |
| `stale_read_detected` | Bao nhiêu lần dữ liệu đọc thấp hơn `minVersion` hoặc watermark yêu cầu? |
| `freshness_unverifiable` | Bao nhiêu trường hợp không đủ dữ liệu chứng minh độ mới? |
| `read_fallback_count` | Fallback xảy ra khi nào và có giữ đúng hợp đồng không? |
| `replica_lag` / `projection_lag` | Bản sao có theo kịp sự kiện nguồn theo cách đo đã định không? |
| `consistency_timeout` | Có bao nhiêu request chờ đủ bảo đảm rồi hết deadline? |
| `read_your_writes_violation` | Có trường hợp người dùng quan sát phiên bản cũ sau ghi xác nhận không? |
| `cache_hit_ratio` | Cache có hiệu quả, nhưng không đủ chứng minh tính đúng đắn |
| `driver_pool / server_selection_latency` | Chậm do chọn node hay do query thực thi? |

Nên phân biệt **dữ liệu cũ được chấp nhận** với **dữ liệu cũ vi phạm hợp đồng**. Nếu thống kê vận hành cho phép độ trễ 60 giây, một kết quả chậm 20 giây có thể là hợp lệ; nếu màn hình xác nhận thanh toán phải đạt RYW, chậm một phiên bản đã là không phù hợp.

Không gắn `orderId`, `shipmentId`, tài khoản hoặc thông tin nhạy cảm vào nhãn metric có cardinality vô hạn. Log để điều tra có thể chứa hash/mã truy vết được kiểm soát, nhưng cần giới hạn truy cập, dữ liệu và thời hạn lưu.

### 13.1. Đo đúng staleness khó hơn đo latency

Hãy đo cả **thời điểm ghi được xác nhận tại nguồn** và **thời điểm projection quan sát phiên bản ấy**. Đừng chỉ đo thời gian từ khi HTTP request bắt đầu tới lúc hoàn thành. Nếu dùng timestamp giữa nhiều máy, cần kiểm soát sai lệch đồng hồ; sequence/offset hoặc version nguồn có thể đáng tin hơn cho thứ tự quan sát.

Một metric lag tổng hợp của cluster chưa đủ chứng minh mọi khóa đều theo kịp. Một consumer có thể xử lý phần lớn sự kiện nhưng bị kẹt ở một partition nóng; khi đó lag trung bình nhỏ vẫn che một khách đang thấy dữ liệu sai.

## 14. Kiểm thử định tuyến đọc khi hệ thống thật sự bị lỗi

Bộ kiểm thử nên bảo đảm **đúng chính sách** trước khi đo tối ưu latency. Tạo hai class use case: một yêu cầu RYW và một cho phép dữ liệu cập nhật bất đồng bộ.

### 14.1. Ma trận thí nghiệm

| ID | Kịch bản | Hành vi cần quan sát |
| --- | --- | --- |
| T1 | Ghi thành công `version=43`, đọc ngay cùng phiên | Đường đọc quan trọng nhận ít nhất 43 hoặc trả lỗi theo hợp đồng |
| T2 | Client đã thấy 43, sau đó được route sang replica đang ở 42 | Không được hiển thị 42 như một thành công monotonic read |
| T3 | Replica có `version=42`, read API yêu cầu 43 | Kiểm tra freshness/fallback/timeout, không ngầm chấp nhận stale |
| T4 | Primary/writer mất kết nối sau khi ghi | Phân biệt chưa tìm được node phù hợp với bản ghi chưa tồn tại |
| T5 | MongoDB primary chuyển vai trò | Read preference, read concern và session policy vẫn đáp ứng use case |
| T6 | Redis cache giữ bản cũ qua failover/invalidation trễ | Luồng xác nhận không coi cache hit là trạng thái cuối cùng |
| T7 | Cassandra đọc tại `LOCAL_ONE` và `LOCAL_QUORUM` dưới tải | Đo latency/availability, kiểm tra dữ liệu quan sát được theo hợp đồng |
| T8 | Chuyển client từ DC A sang DC B | RYW/monotonic yêu cầu gì khi replica chưa đồng bộ? |
| T9 | Neo4j đọc quan hệ vừa ghi qua session khác | Kiểm tra bookmark/causal context; không chỉ đếm latency |
| T10 | Graph projection chậm sự kiện nguồn | Luồng quyết định chờ/fallback/từ chối; không dựa vào graph cũ |
| T11 | Timeout sau ghi, client không biết commit hay chưa | Có thể tra cứu idempotency key/trạng thái trước khi quyết định ghi lại |
| T12 | Ứng dụng retry dồn dập trong failover | Có deadline và giới hạn retry; không tạo quá tải kéo dài |
| T13 | Dữ liệu nhạy cảm không được đi qua region B | Route tôn trọng giới hạn bảo mật dù B có latency thấp |
| T14 | Cache miss, replica down, source quá tải | Chính sách thất bại được thực thi và metrics phân loại đúng |

Mỗi test phải ghi **lúc bắt đầu lỗi, lúc phát hiện, nơi đọc được chọn, version trả về, độ trễ, loại kết quả và cách phục hồi**. Không chỉ đếm HTTP 200 và kết luận mọi thứ đúng: API có thể trả 200 kèm dữ liệu sai.

### 14.2. Ví dụ kịch bản thao tác

```text
Precondition:
    Source shipment S-101 đang ở version 10.
    Projection đã nhận version 10.

Action:
    Client ghi version 11 và nhận xác nhận thành công.
    Tạm giữ sự kiện cập nhật projection, khiến projection ở 10.
    Client yêu cầu readForConfirmation(S-101, minVersion=11).

Expected:
    Không trả trạng thái version 10 như một xác nhận thành công.
    Có thể đọc nguồn đủ điều kiện hoặc trả lỗi tạm thời.
    Ghi metric stale_detected và route đã sử dụng.

Then:
    Cho phép projection nhận version 11.
    Client yêu cầu readForTracking(S-101).
    Kết quả có thể hiển thị version 11 theo chính sách.
```

Thực hiện bài này trong môi trường thử nghiệm có kiểm soát. Không tùy tiện ngắt mạng hoặc khóa replication trên cluster sản xuất để minh họa.

### 14.3. Đo sự đánh đổi khi tăng mức nhất quán

Với cùng dataset, tải và quy tắc query, có thể so sánh một số cấu hình được phép:

- Độ trễ `p50/p95/p99` khi đọc nguồn chính và khi đọc replica/cache.
- Tỷ lệ kết quả stale vi phạm hợp đồng, kết quả không thể xác minh và timeout.
- Tỷ lệ lỗi khi một nút hoặc một data center mất kết nối.
- Số lần retry và độ trễ đầu cuối khi failover.
- CPU, network, read load, replica lag, consistency timeout và chi phí vận hành.

Không lựa chọn cấu hình chỉ vì điểm `p95` thấp nếu đó là kết quả từ một luồng trả dữ liệu cũ vượt giới hạn. Chỉ so sánh hiệu năng giữa **các phương án đã đáp ứng cùng một hợp đồng**.

## 15. Các sai lầm thiết kế phổ biến

| Sai lầm | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| Chọn `nearest` cho mọi lần đọc | Node nhanh nhất có thể chưa theo kịp | Gắn read policy với từng use case |
| Dùng replica lag thấp làm bằng chứng RYW | Lag trung bình không chứng minh khóa đang đọc đã đến version cần | Dùng causal token, version/fence hoặc đường đọc đủ bảo đảm |
| Coi TTL 30 giây nghĩa là staleness tối đa 30 giây | Cache có thể fill từ dữ liệu đã cũ; invalidation có thể trễ | Thiết kế freshness proof hoặc công bố eventual |
| Fallback sang cache khi primary lỗi | Làm sai hợp đồng của quyết định quan trọng | Trả lỗi/fallback chỉ đến nguồn vẫn đủ điều kiện |
| Dùng cùng consistency level cho tất cả query Cassandra | Tăng latency không cần thiết hoặc làm thiếu bảo đảm | Phân loại đường đọc và test từng CL |
| Coi read concern majority bằng linearizable | Hai khái niệm khác nhau | Xác định yêu cầu chính xác và mức hỗ trợ |
| Chọn reader Neo4j mà quên bookmark | Có thể không quan sát quan hệ vừa ghi theo kỳ vọng | Truyền ngữ cảnh nhân quả theo driver |
| Lấy dữ liệu graph projection làm nguồn sự thật | Projection bất đồng bộ có thể chưa cập nhật | Dùng watermark/nguồn có thẩm quyền |
| Cứ retry cho đến khi có dữ liệu mới | Gây treo request và tải dồn vào cụm | Deadline tổng, backoff, jitter và lỗi rõ |
| Coi timeout sau ghi là ghi thất bại | Có nguy cơ thực hiện lại hiệu ứng nghiệp vụ | Idempotency và đối soát theo mã yêu cầu |
| Chỉ đo latency | Không biết dữ liệu có đúng không | Đo cả version/freshness, tính đúng và failover |
| Đưa mọi thao tác đọc lên primary | Có thể quá tải nguồn ghi | Chỉ đưa những luồng cần thiết; dùng projection có chính sách cho luồng khác |

## 16. Bài thực hành: thiết kế định tuyến đọc cho ứng dụng Java

Một ứng dụng giao hàng triển khai đa vùng sử dụng:

- MongoDB replica set cho đơn hàng và trạng thái có thẩm quyền.
- Redis để cache trạng thái công khai trên màn hình theo dõi.
- Cassandra lưu sự kiện quét hàng theo thiết bị và ngày.
- Neo4j lưu graph tuyến đường được cập nhật từ pipeline sự kiện.

Yêu cầu nghiệp vụ:

1. Sau khi tài xế xác nhận giao hàng, màn hình biên nhận phải thấy trạng thái đã ghi.
2. Khách hàng theo dõi giao hàng có thể chấp nhận dữ liệu chậm cập nhật trong một ngân sách đã công bố.
3. Dashboard theo giờ dùng dữ liệu tổng hợp có thể trễ một chu kỳ.
4. Một quy trình chống gian lận dựa vào graph chỉ được quyết định khi dữ liệu quan hệ đã bao gồm một sự kiện mới cụ thể.

**Nhiệm vụ:**

1. Viết hợp đồng độ mới, thời gian chờ và hành vi lỗi cho bốn đường đọc.
2. Chỉ ra nguồn có thẩm quyền, replica/cache/projection và cơ chế tiến độ tương ứng.
3. Thiết kế hai Java repository ports: một cho đọc xác nhận với `minVersion`, một cho đọc hiển thị có freshness metadata.
4. Với từng kho, giải thích driver định tuyến thế nào và phần nào cần logic ứng dụng thêm.
5. Lập ít nhất sáu kịch bản kiểm thử failover, lag, chuyển vùng, token nhân quả và timeout.
6. Đề xuất metric phân biệt đọc **nhanh nhưng sai phiên bản** với đọc **đủ mới để đáp ứng cam kết**.
7. Nếu yêu cầu “luôn trả kết quả trong 50 ms ngay cả khi mất primary”, đánh giá xem có xung đột với cam kết nhất quán hay không, và đề xuất phương án điều chỉnh có căn cứ.

**Gợi ý:** câu trả lời tốt không chỉ là “đọc primary khi quan trọng”. Nó phải nêu rõ thế nào là ghi được xác nhận, version/phiên được truyền ra sao, khi nào replica được dùng, điều gì xảy ra khi không có nguồn đủ bảo đảm và cách kiểm chứng bằng test.

## 17. Checklist quyết định read routing

Trước khi chọn một node để đọc, hãy lần lượt trả lời:

1. **Use case cần bảo đảm nào?** RYW, monotonic, causal, bounded stale, eventual hay snapshot?
2. **Dữ liệu nào là nguồn có thẩm quyền?** Bản sao/projection có thể chậm cập nhật bao lâu?
3. **Mức xác nhận ghi là gì?** Có đủ bằng chứng để biết `version` vừa được commit chưa?
4. **Driver chọn server dựa trên gì?** Read preference, replica role, DC, consistency level, token hoặc bookmark?
5. **Có kiểm tra độ mới được không?** Version, causal context, watermark; không suy từ TTL/ping.
6. **Khi không có nơi đọc đủ điều kiện thì sao?** Chờ có deadline, fallback giữ hợp đồng hoặc trả lỗi rõ ràng.
7. **Có bảo vệ quyền truy cập và giới hạn vùng dữ liệu không?** Nhanh nhất chưa chắc được phép.
8. **Có retry được không?** Phải phân biệt lỗi đọc và kết quả ghi trước đó chưa xác định.
9. **Giám sát cả tính đúng đắn lẫn hiệu năng chưa?** Stale violations, consistency timeout, p95/p99 và tuyến đọc.
10. **Đã thử trong tình huống bất lợi chưa?** Replica lag, failover, chuyển data center, cache cũ và event bị giữ lại.

**Kết luận:** độ trễ là một tiêu chí tối ưu, nhưng **độ mới và tính nhất quán là điều kiện đúng đắn của hành động nghiệp vụ**. Một ứng dụng Java truy cập NoSQL có thiết kế tốt chỉ đưa request tới những đường đọc đáp ứng cam kết của use case; khi không thể bảo đảm, nó thất bại có kiểm soát thay vì trả dữ liệu cũ một cách âm thầm.
