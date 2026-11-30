# Kiểm thử một nút rồi suy ra đầy đủ hành vi khi chạy phân tán

Một kiểm thử chạy thành công với một tiến trình cơ sở dữ liệu chỉ chứng minh hành vi trong cấu hình đó. Nó chưa chứng minh ứng dụng Java sẽ xử lý đúng khi dữ liệu được sao chép, chia phân vùng, chuyển nút giữ vai trò ghi hoặc mất kết nối ở giữa một thao tác.

Trong truy cập NoSQL, khác biệt này xuất hiện ở cả bốn mô hình: document với MongoDB, key-value với Redis, wide-column với Cassandra và graph với Neo4j. Driver có thể tìm topology, chọn nút, định tuyến yêu cầu và thử lại một số thao tác, nhưng ứng dụng vẫn phải xác định điều kiện thành công, cách xử lý kết quả chưa rõ và giới hạn nhất quán chấp nhận được.

Sau bài học, bạn cần phân biệt được điều một kiểm thử một nút đã chứng minh với điều còn thiếu; chọn topology và lỗi thử nghiệm phù hợp; đồng thời viết tiêu chí đạt dựa trên trạng thái nghiệp vụ và cam kết nhất quán cụ thể.

## 1. Sai lầm thường bắt đầu từ một kết luận quá rộng

Một nhóm phát triển chức năng cộng điểm thưởng. Khi chạy cục bộ, ứng dụng Java kết nối trực tiếp một nút, tăng điểm rồi đọc lại và luôn thấy kết quả đúng. Nhóm kết luận rằng driver đã xử lý độ tin cậy của tầng lưu trữ.

Khi chạy phân tán, có thể xuất hiện chuỗi sự kiện khác:

1. Nút nhận ghi áp dụng thao tác tăng điểm.
2. Phản hồi về ứng dụng bị mất hoặc hết thời gian chờ.
3. Ứng dụng coi thao tác là thất bại và thử lại.
4. Điểm thưởng bị cộng hai lần.

Một kịch bản khác là ứng dụng đã nhận xác nhận ghi, nhưng dữ liệu chưa được sao chép tới nút sẽ tiếp quản. Sau chuyển vai trò, một lần đọc có thể không thấy giá trị vừa ghi. Khả năng này có xảy ra hay không phụ thuộc hệ quản trị, cấu hình xác nhận, độ bền lưu trữ và loại lỗi; không thể suy ra từ một lượt CRUD trên một nút.

Sai lầm không nằm ở việc dùng môi trường một nút. Sai lầm là dùng bằng chứng từ môi trường đó để kết luận về những cơ chế chưa hề tham gia kiểm thử.

## 2. Một nút kiểm thử được gì và bỏ sót gì?

| Phạm vi | Một nút thường giúp kiểm tra | Điều cần thêm topology hoặc lỗi thực tế |
|---|---|---|
| Biểu diễn dữ liệu | Ánh xạ Java, BSON/JSON, kiểu giá trị, bảng hoặc đồ thị | Tác động của vị trí dữ liệu và sao chép tới kết quả quan sát |
| Truy vấn | Cú pháp, bộ lọc, tham số, kết quả mẫu | Định tuyến theo shard, coordinator, vai trò ghi/đọc |
| Chỉ mục | Có chỉ mục, ràng buộc áp dụng, kế hoạch truy vấn cục bộ | Phân bố dữ liệu, điểm nóng, truy vấn qua nhiều phân vùng |
| Giao dịch | Logic giao dịch trong cấu hình hỗ trợ | Chuyển leader/primary, retry, kết quả commit chưa rõ |
| Kết nối | Thông tin xác thực, kết nối ban đầu | Tìm lại topology, địa chỉ quảng bá, nhiều pool và nút không tới được |
| Nhất quán | Đọc sau ghi trên đường đi đơn giản | Đọc qua bản sao khác, quorum, phiên nhân quả, độ trễ sao chép |
| Hiệu năng | Đường cơ sở và lỗi truy vấn rõ ràng | Chi phí mạng, sao chép, phân tán tải, phục hồi và thay đổi topology |

Ngay cả một tiến trình được cấu hình thành replica set hoặc thành viên cluster cũng chưa tương đương một cụm nhiều nút. Nó có thể mở được một API hoặc tính năng vốn không có ở chế độ standalone, nhưng không tạo ra tình huống một bản sao mất liên lạc với bản sao khác.

Ngược lại, ba container trên cùng máy vẫn có ích để kiểm thử bầu chọn và định tuyến. Chúng chỉ chưa mô phỏng được đầy đủ lỗi nguồn điện, vùng khả dụng, độ trễ liên vùng hoặc tranh chấp tài nguyên của các máy độc lập. Giá trị của môi trường kiểm thử phải được mô tả theo giới hạn đó.

## 3. Bắt đầu bằng hợp đồng, không bắt đầu bằng số nút

Trước khi dựng cụm, hãy mô tả yêu cầu của một luồng nghiệp vụ bằng những câu kiểm chứng được:

- Một yêu cầu cộng điểm có `operationId` ổn định; gửi lại cùng yêu cầu không làm cộng thêm điểm.
- Sau khi ứng dụng trả về thành công, dữ liệu cần tồn tại qua những lỗi nào đã được xác định: mất một tiến trình, mất một máy hay mất cả một vùng?
- Người dùng có được phép nhìn thấy dữ liệu cũ trong bao lâu và trong những màn hình nào?
- Khi không thể đạt mức nhất quán yêu cầu, hệ thống trả lỗi, trả trạng thái đang xử lý hay dùng kết quả cũ?
- Thời gian phục hồi tối đa được tính từ lúc nào, với tải và điều kiện mạng nào?

Không nên viết một tiêu chí chung như “mọi ghi được xác nhận đều phải còn sau mọi lỗi”. Một phản hồi ghi thành công chỉ mang ý nghĩa mà cấu hình thực tế cung cấp. Nếu nghiệp vụ đòi hỏi mạnh hơn, cần đổi cấu hình, mô hình dữ liệu, quy trình xác nhận hoặc lựa chọn công nghệ.

Ví dụ, một hệ thống dùng Redis với sao chép bất đồng bộ không thể mặc nhiên coi xác nhận từ primary là bằng chứng dữ liệu đã có mặt an toàn trên mọi nút có thể tiếp quản. Kiểm thử cần phát hiện khoảng cách giữa yêu cầu nghiệp vụ và cơ chế đang dùng, thay vì sửa kỳ vọng để mọi lượt chạy đều xanh.

### 3.1. Mô hình lỗi phải nói rõ điều gì bị hỏng

“Tắt database” quá mơ hồ. Một kế hoạch nên phân biệt ít nhất:

| Loại lỗi | Ví dụ | Câu hỏi cần trả lời |
|---|---|---|
| Tiến trình | Dừng nút đang nhận ghi | Driver tìm được nút thay thế và ứng dụng phục hồi đúng không? |
| Đường truyền ứng dụng–database | Chặn phản hồi về client | Ứng dụng xử lý kết quả ghi chưa rõ thế nào? |
| Đường truyền giữa các nút | Cách ly một phần cụm | Phía nào còn phục vụ và cam kết nào còn giữ được? |
| Chậm thay vì chết | Tăng độ trễ, giới hạn băng thông | Timeout, pool và hàng đợi có tăng mất kiểm soát không? |
| Thay đổi topology | Thêm nút, chuyển shard, đổi vai trò | Client cập nhật định tuyến và truy cập được địa chỉ mới không? |
| Khởi động lại | Nút rời cụm rồi quay lại | Đồng bộ, phục hồi và tải nền ảnh hưởng thế nào? |

Lỗi mạng có thể không đối xứng. Ứng dụng vẫn tới được một nút trong khi nút đó không tới được các bản sao khác; hoặc yêu cầu đi được nhưng phản hồi bị mất. Chỉ dừng container không bao phủ hết những trường hợp này.

## 4. Chọn topology phù hợp từng hệ NoSQL

### 4.1. MongoDB: phân biệt standalone, replica set và sharded cluster

Một MongoDB standalone phù hợp với nhiều kiểm thử ánh xạ document và truy vấn. Nó không chứng minh hành vi replica set, và không hỗ trợ đầy đủ các khả năng giao dịch nhiều document như một deployment hỗ trợ giao dịch.

Một replica set một thành viên có thể giúp kiểm thử API giao dịch trong cấu hình hỗ trợ, nhưng vẫn thiếu bầu chọn giữa nhiều nút và độ trễ sao chép giữa các bản sao. Muốn kiểm thử chuyển primary, cần nhiều thành viên với vai trò và phiếu bầu phù hợp; cần phân biệt thành viên có dữ liệu với thành viên chỉ tham gia phân xử nếu có dùng.

Các tình huống quan trọng gồm:

- Primary thay đổi giữa các yêu cầu hoặc khi thao tác đang diễn ra.
- Write concern hoặc read concern không đáp ứng được dưới lỗi đã tạo.
- Đọc được định tuyến sang secondary trong lúc bản sao này đang trễ.
- Ứng dụng nhận lỗi hoặc timeout ở thời điểm không biết ghi hay commit đã hoàn tất.
- Mỗi địa chỉ thành viên mà driver khám phá đều phải truy cập được từ mạng của ứng dụng.

Nếu hệ thống triển khai có sharding, replica set đơn thuần chưa chứng minh định tuyến qua router, tác động shard key, truy vấn qua nhiều shard hoặc giao dịch liên shard. Chỉ cần đưa những yếu tố này vào bộ kiểm thử khi chúng nằm trong kiến trúc thực tế hoặc là rủi ro cần đánh giá.

### 4.2. Redis: standalone, Sentinel và Cluster giải các bài toán khác nhau

Redis standalone giúp kiểm tra lệnh, kiểu dữ liệu, TTL và tính nguyên tử trong phạm vi mà lệnh hoặc script thực sự bảo đảm. Nó không có quá trình failover tự động của một deployment được điều phối bên ngoài, cũng không có chia slot của Redis Cluster.

Sentinel và Cluster không phải hai tên gọi của cùng một cơ chế:

- Với Sentinel, client cần tìm đúng primary sau chuyển vai trò trong mô hình primary–replica.
- Với Cluster, client cần theo dõi ánh xạ slot, xử lý chuyển hướng `MOVED`/`ASK` và việc một số thao tác nhiều key đòi hỏi các key nằm cùng slot.

Một bài kiểm thử chỉ dùng một key sẽ không phát hiện thiết kế nhiều key bị lỗi `CROSSSLOT`. Một bài kiểm thử kết nối trực tiếp một địa chỉ cũng không chứng minh client tìm lại primary qua Sentinel.

Cần kiểm tra cả sao chép và độ bền theo cấu hình. `WAIT` tăng mức xác nhận sao chép mà client có thể quan sát, nhưng không biến deployment thành một hệ có tính nhất quán mạnh cho mọi lỗi. Xác nhận sao chép, dữ liệu đã được ghi bền xuống đĩa và an toàn qua failover là những điều cần phân biệt.

### 4.3. Cassandra: hệ số sao chép và consistency level phải cùng có ý nghĩa

Một Cassandra một nút với replication factor bằng một không tạo ra xung đột giữa các bản sao hoặc lựa chọn quorum thực tế. Đổi tên consistency level trong mã không tự tạo những bản sao còn thiếu.

Ví dụ, với replication factor bằng ba trong một datacenter, `LOCAL_QUORUM` cần phản hồi theo quorum của các bản sao trong datacenter cục bộ. Kiểm thử nên cho một bản sao không khả dụng, sau đó mở rộng lỗi đến mức không còn đạt quorum và quan sát sự khác biệt.

Những điều cần chú ý:

- Nút ứng dụng kết nối ban đầu có thể đóng vai trò coordinator; dữ liệu của một partition thuộc tập replica do phân vùng xác định.
- Driver khám phá topology, datacenter và các địa chỉ khác. Mọi nút được chọn phải có khả năng truy cập đúng từ môi trường ứng dụng.
- Thay đổi consistency level có thể đổi cả tính sẵn sàng, độ trễ và dữ liệu đọc được.
- Quy tắc giao nhau của tập đọc/ghi là một phần của lập luận về nhất quán; nó không tự chứng minh mọi thao tác đều tuyến tính hóa được, đặc biệt với ghi đồng thời và cơ chế timestamp.
- Lightweight transaction có ngữ nghĩa và cấu hình serial consistency riêng; không suy ngữ nghĩa đó từ kiểm thử ghi thông thường.

Nếu vận hành nhiều datacenter, môi trường một datacenter chưa bao phủ sự cố liên vùng hoặc hành vi của chính sách định tuyến theo datacenter. Chỉ nên tuyên bố đã kiểm thử những topology thực sự chạy.

### 4.4. Neo4j: định tuyến và quan hệ nhân quả cần được thử qua nhiều máy chủ

Với Neo4j, một máy chủ có thể kiểm tra Cypher, ánh xạ kết quả và ràng buộc đồ thị. Kiểm thử cluster cần xác nhận driver tìm được máy chủ phù hợp cho tác vụ ghi hoặc đọc và cập nhật khi vai trò thay đổi.

Trong deployment hỗ trợ định tuyến, URI dạng `neo4j://` được dùng để khám phá thông tin định tuyến; kết nối trực tiếp dạng `bolt://` hướng vào một máy chủ cụ thể. Các biến thể có TLS cần tuân theo cấu hình bảo mật thực tế. Một kết nối trực tiếp thành công không chứng minh toàn bộ địa chỉ trong bảng định tuyến đều tới được.

Nếu một phiên ghi tạo dữ liệu rồi phiên khác cần đọc theo quan hệ nhân quả, phải kiểm thử việc truyền và sử dụng bookmark phù hợp. Bookmark không có nghĩa phiên đọc luôn nhìn thấy mọi ghi đồng thời của tất cả người dùng.

Một số API giao dịch do driver quản lý có thể chạy lại hàm callback khi gặp lỗi có thể retry. Vì vậy, gửi email hoặc gọi thanh toán ngay trong callback có thể gây hiệu ứng ngoài database lặp lại. Kiểm thử lỗi phải quan sát cả hiệu ứng đó, không chỉ số node hoặc relationship cuối cùng. Topology cluster cụ thể còn phụ thuộc phiên bản và khả năng được cấp phép của deployment đang dùng.

## 5. Thiết kế nhiều tầng kiểm thử có mục đích rõ ràng

Không cần chạy mọi kiểm thử qua một cụm lớn. Một cách tổ chức hữu ích là:

1. **Kiểm thử logic trong tiến trình:** chuẩn hóa `operationId`, phân loại kết quả, quy tắc nghiệp vụ và xử lý lỗi tại ranh giới repository.
2. **Kiểm thử tích hợp một nút:** ánh xạ dữ liệu, cú pháp truy vấn, chỉ mục, TTL, quyền truy cập và các ràng buộc được hỗ trợ trong cấu hình đó.
3. **Kiểm thử topology nhiều nút:** khám phá cụm, định tuyến, failover, sao chép, quorum và điều kiện nhiều shard/slot khi có dùng.
4. **Kiểm thử phục hồi dưới tải:** ảnh hưởng tới độ trễ, hàng đợi, pool, số lần retry và thời gian trở lại mức phục vụ mục tiêu.

Các container dùng cho kiểm thử tích hợp, kể cả khi được khởi tạo tự động bằng thư viện hỗ trợ, không mặc nhiên tạo topology tương đương triển khai thật. Cần kiểm tra cấu hình bên trong, số tiến trình, vai trò và mức sao chép thay vì suy từ tên image hoặc tên fixture.

Mỗi tầng nên ghi rõ phạm vi bằng chứng. Ví dụ: “đã kiểm thử chuyển primary trong replica set ba thành viên có dữ liệu, cùng một máy chủ chạy container” là thông tin hữu ích hơn “đã kiểm thử high availability”.

## 6. Một ma trận kịch bản thực dụng

| Kịch bản | Cách tạo điều kiện | Điều cần quan sát |
|---|---|---|
| Mất nút nhận ghi trước thao tác | Dừng hoặc cách ly trước khi gửi | Lỗi được phân loại, thời gian chờ hữu hạn, định tuyến phục hồi |
| Mất phản hồi sau khi ghi | Gây lỗi tại đường phản hồi, có dấu mốc thực thi | Không biến kết quả chưa rõ thành thất bại chắc chắn; retry không lặp nghiệp vụ |
| Chuyển vai trò khi có tải | Dùng cơ chế chuyển vai trò hoặc lỗi phù hợp hệ quản trị | Lượt ghi nào thành công, thất bại chắc chắn hoặc chưa xác định |
| Bản sao đọc bị trễ | Giảm tốc hoặc gián đoạn sao chép trong môi trường thử nghiệm | Độ cũ của dữ liệu có nằm trong hợp đồng không |
| Không còn đủ phản hồi | Cách ly đủ số replica | Lỗi/timeout phù hợp; không tự hạ mức nhất quán ngoài chính sách |
| Client còn địa chỉ cũ | Thay đổi vai trò hoặc topology | Driver làm mới thông tin và tới được địa chỉ mới |
| Giao dịch được thử lại | Chèn lỗi có thể retry tại thời điểm được kiểm soát | Callback và tác dụng ngoài database không gây trùng nghiệp vụ |
| Thao tác qua nhiều vị trí dữ liệu | Dùng key/partition/shard khác nhau có chủ đích | Giới hạn nguyên tử, định tuyến và độ trễ thể hiện đúng |
| Nút trở lại cụm | Khôi phục kết nối hoặc tiến trình | Hội tụ dữ liệu theo cam kết, tải phục hồi, hàng đợi giảm về bình thường |

Không phải mọi hệ quản trị đều có cùng kiểu lỗi hoặc cùng cơ chế chèn lỗi. Nếu không điều khiển được thời điểm mất phản hồi, hãy mô tả đó là thử nghiệm xác suất và ghi mức bao phủ; đừng khẳng định đã kiểm tra chính xác cửa sổ “áp dụng xong nhưng phản hồi bị mất”.

## 7. Timeout không phải bằng chứng thao tác chưa xảy ra

Một luồng ghi có ít nhất ba kết quả ở góc nhìn ứng dụng:

```text
SUCCESS   Đã nhận được xác nhận theo hợp đồng của thao tác.
REJECTED  Có bằng chứng thao tác bị từ chối hoặc chưa được áp dụng
          theo ngữ nghĩa lỗi cụ thể.
UNKNOWN   Không đủ bằng chứng để xác định thao tác đã được áp dụng hay chưa.
```

Không thể ánh xạ mọi ngoại lệ kết nối thành `REJECTED`. Thời điểm lỗi, loại thao tác và thông tin do driver cung cấp quyết định cách diễn giải. Timeout tìm máy chủ trước khi gửi có thể khác timeout chờ kết quả của một ghi đã được gửi; lỗi giao dịch cũng có thể phân biệt giữa cần chạy lại giao dịch và cần xác minh kết quả commit.

### 7.1. Retry cần một định danh nghiệp vụ ổn định

Giả sử cộng điểm dựa trên một đơn hàng. `operationId` phải được tạo trước lần thử đầu tiên và dùng lại qua các lần retry. Nếu tạo mã mới trong mỗi lần retry, cơ chế chống trùng không còn nhận ra cùng một yêu cầu.

Đoạn Java sau mô tả ranh giới thiết kế, không phải một API dùng chung có sẵn cho bốn cơ sở dữ liệu:

```java
record AddPoints(String operationId, String accountId, long amount) {}

enum ApplyState {
    APPLIED,
    ALREADY_APPLIED,
    REJECTED,
    UNKNOWN
}

interface PointsRepository {
    ApplyState applyOnce(AddPoints command);
}
```

`applyOnce` là một cam kết phải được hiện thực bằng cơ chế phù hợp với hệ lưu trữ. Nó cần bảo đảm việc ghi nhận mã thao tác và cập nhật điểm không bị tách thành hai bước độc lập có thể hỏng ở giữa. Cách thực hiện có thể dùng cập nhật nguyên tử trong phạm vi dữ liệu phù hợp, ràng buộc duy nhất kết hợp giao dịch hoặc một quy trình nghiệp vụ có đối soát; không thể lấy tên phương thức làm bằng chứng.

Cần lưu cả thông tin đủ để nhận ra trường hợp cùng `operationId` nhưng khác payload. Hai yêu cầu có cùng mã mà khác tài khoản hoặc số điểm phải bị phát hiện, thay vì coi mù quáng yêu cầu thứ hai là đã xử lý đúng.

Các kiểm thử quan trọng là:

- Gửi cùng lệnh nhiều lần, kể cả đồng thời, chỉ có một hiệu ứng nghiệp vụ.
- Mất phản hồi rồi gửi lại cùng lệnh vẫn cho kết quả có thể đối soát.
- Tiến trình ứng dụng dừng giữa luồng xử lý không để lại trạng thái mà hệ thống không thể khôi phục.
- Nếu lưu mã chống trùng có TTL, thời hạn đó phải bao phủ cửa sổ retry hoặc phát lại mà hợp đồng cho phép.

Driver retry và chống trùng nghiệp vụ giải quyết những phạm vi khác nhau. Một driver có thể retry an toàn một số thao tác theo giao thức, nhưng không mặc nhiên chống được việc hàng đợi phát lại một sự kiện sau vài giờ hay người dùng gửi lại một HTTP request.

### 7.2. Thử lại có giới hạn và có ngân sách

Driver, lớp repository, dịch vụ và hàng đợi đều có thể retry. Nếu mỗi lớp tự lặp nhiều lần, một sự cố nhỏ sẽ nhân số yêu cầu lên rất nhanh.

Kiểm thử nên ghi nhận số lần thử thực tế, tổng thời gian từ đầu đến cuối và số thao tác đang chờ. Dùng thời hạn tổng cho yêu cầu và giới hạn retry phù hợp với phân loại lỗi. Đánh dấu một câu lệnh là idempotent chỉ khi ngữ nghĩa của chính câu lệnh, dữ liệu và hệ quản trị cho phép; không bật cờ này đồng loạt để giảm số lỗi quan sát được.

## 8. Kiểm thử nhất quán cần lịch sử thao tác

Một câu lệnh “ghi xong, ngủ hai giây, đọc lại” thường chỉ cho biết kết quả cuối cùng trong một lần chạy. Nó có thể bỏ qua giai đoạn người dùng thấy dữ liệu cũ hoặc kết quả đảo chiều trong lúc failover.

Nên ghi lịch sử tối thiểu cho từng thao tác:

```text
operationId, clientId, key/partition
thời điểm bắt đầu, thời điểm kết thúc
loại thao tác, giá trị yêu cầu, giá trị trả về
kết quả: SUCCESS / REJECTED / UNKNOWN
cấu hình đọc/ghi, thông tin nút nếu driver cung cấp
```

Từ lịch sử đó, kiểm tra đúng thuộc tính đã yêu cầu:

- **Đọc sau ghi trong một luồng:** một lần đọc sau ghi đã được xác nhận có thấy dữ liệu theo ngữ nghĩa phiên, bookmark hoặc cấu hình đã chọn không?
- **Đọc không lùi trong phạm vi hợp đồng:** cùng một luồng có quan sát trạng thái cũ hơn sau khi đã thấy trạng thái mới không?
- **Hội tụ:** khi lỗi đã được gỡ, hệ thống có đạt trạng thái mong đợi trong điều kiện và thời hạn đã định không?
- **Không lặp hiệu ứng:** các lần thực thi cùng mã nghiệp vụ có tạo ra đúng số hiệu ứng được phép không?
- **Tính nguyên tử theo phạm vi:** có xuất hiện trạng thái trung gian mà hợp đồng giao dịch hoặc thao tác nguyên tử không cho phép không?

Đừng dùng đồng hồ trên các máy khác nhau để tự suy ra một thứ tự tuyệt đối khi chưa tính sai lệch đồng hồ. Bộ ghi nhận tập trung, thời gian đơn điệu tại client và quan hệ bắt đầu–kết thúc giúp lập luận chính xác hơn. Muốn đánh giá một thuộc tính mạnh như linearizability, cần mô hình trạng thái và bộ kiểm tra lịch sử phù hợp; vài phép so sánh giá trị cuối không đủ chứng minh.

Kết quả `UNKNOWN` cũng không được tùy tiện bỏ khỏi lịch sử. Một thao tác chưa rõ có thể đã thay đổi trạng thái; bộ kiểm tra và quy trình đối soát cần xét khả năng đó.

## 9. Kiểm tra cấu hình của chính ứng dụng Java

Một cụm khỏe không bảo đảm ứng dụng truy cập đúng. Nhiều lỗi chỉ xuất hiện khi client khám phá địa chỉ hoặc đổi đường đi.

### 9.1. Địa chỉ khởi tạo không phải toàn bộ topology

Ứng dụng có thể kết nối được seed node nhưng không kết nối được địa chỉ các thành viên mà server quảng bá. Điều này hay xảy ra khi container dùng tên DNS nội bộ, còn ứng dụng chạy ngoài mạng container; hoặc khi tên máy, chứng chỉ TLS và cổng khác với đường truy cập thực tế.

Kiểm thử cần chạy client từ vị trí mạng tương ứng với triển khai dự kiến và xác nhận các địa chỉ được khám phá đều hợp lệ. Một health check chỉ mở TCP tới seed node không đủ.

### 9.2. Connection pool và vòng đời client

Nhiều driver duy trì pool theo máy chủ hoặc theo kết nối định tuyến; số kết nối thực tế không nhất thiết bằng một con số pool duy nhất nhân tùy ý. Tạo client mới cho từng request có thể làm bùng nổ kết nối khi failover, nhất là khi đồng thời có retry.

Quan sát ít nhất thời gian chờ lấy kết nối, số yêu cầu đang xử lý, số kết nối và giới hạn tài nguyên phía server. Kiểm thử tải phải dùng cùng chiến lược vòng đời client như ứng dụng thật, thường là tái sử dụng đối tượng client/driver được thiết kế cho mục đích đó.

### 9.3. Timeout phải tạo thành một chính sách nhất quán

Timeout kết nối, lựa chọn máy chủ, lấy kết nối từ pool, thực thi thao tác và thời hạn request ở tầng dịch vụ có mục đích khác nhau. Không đặt tất cả thành một giá trị rồi suy rằng request sẽ kết thúc đúng bằng giá trị đó.

Hãy đo thời gian đầu cuối và kiểm tra việc hủy tác vụ nếu có. Request phía ứng dụng đã hết hạn không tự chứng minh thao tác phía database bị hủy hoặc rollback. Đây tiếp tục là lý do cần phân loại `UNKNOWN` và thiết kế đối soát.

## 10. Tạo lỗi và khôi phục có kiểm soát

Một lượt thử nghiệm nên có bốn giai đoạn rõ ràng:

1. **Đường cơ sở:** xác nhận cụm khỏe, dữ liệu và cấu hình đúng, tải ổn định.
2. **Trong lỗi:** chèn một lỗi đã mô tả, chạy hoặc duy trì tải, lưu lịch sử và số đo.
3. **Gỡ lỗi:** khôi phục tiến trình hoặc mạng bằng thao tác có thể kiểm tra được.
4. **Sau phục hồi:** xác minh trạng thái nghiệp vụ, dữ liệu, topology và tài nguyên trở về điều kiện mong đợi.

Không kết thúc kiểm thử ngay khi một thao tác đầu tiên thành công trở lại. Quá trình đồng bộ bản sao, khôi phục dữ liệu hoặc chuyển tải có thể vẫn gây độ trễ cao và backlog. Ngược lại, cũng không chờ vô hạn để một hệ thống có lỗi thiết kế “cuối cùng” tự ổn định.

Dùng polling có điều kiện với thời hạn và thông báo chẩn đoán thay cho `Thread.sleep` dài cố định. Ví dụ, điều kiện chờ có thể là “driver quan sát được nút có vai trò ghi mới và một thao tác thăm dò thỏa hợp đồng thành công”; không chỉ là “container đã ở trạng thái running”.

Trong báo cáo, ghi cả cấu hình và dữ kiện tái hiện: phiên bản server/driver, topology, mức xác nhận, chính sách đọc, hệ số sao chép, quy mô dữ liệu, tải, lỗi được tạo và điểm quan sát. Chạy lặp với lịch thời gian khác nhau có thể phát hiện thêm cửa sổ lỗi, nhưng số lần chạy nhiều không thay thế một kịch bản có mô hình đúng.

## 11. Đánh giá kết quả mà không tạo cảm giác an toàn giả

Một báo cáo đạt nên có dạng cụ thể:

> Với topology và cấu hình đã nêu, khi một nút nhận ghi bị dừng dưới tải thử nghiệm, ứng dụng tìm được đường ghi mới trong ngưỡng đã định; không phát hiện cộng điểm trùng theo `operationId`; các thao tác chưa rõ kết quả được đối soát. Kết quả này chưa bao phủ sự cố mất cả vùng và mạng không đối xứng.

Các kết luận sau cần tránh:

- “CRUD một nút đã chạy xanh nên hệ thống chịu được lỗi phân tán.”
- “Có ba container nên tương đương ba vùng khả dụng.”
- “Driver tự retry nên mọi thao tác đều an toàn.”
- “Timeout nghĩa là chưa ghi, cứ chạy lại.”
- “Sau phục hồi dữ liệu cuối đúng nên chưa từng trả kết quả sai.”
- “Một bài stress test không lỗi nên đã chứng minh nhất quán mạnh.”

Tiêu chí thành công cần bao gồm cả cách thất bại. Khi không đạt quorum hoặc không tìm được máy chủ phù hợp trong thời hạn, trả lỗi có kiểm soát có thể là hành vi đúng. Một hệ thống tự hạ mức nhất quán, cộng lặp tiền hoặc giữ vô hạn request để tránh trả lỗi có thể gây hại hơn.

## 12. Bài thực hành

Chọn một luồng nghiệp vụ Java và một trong bốn hệ lưu trữ của module, chẳng hạn ghi nhận đơn hàng với MongoDB, cộng điểm với Redis, cập nhật trạng thái thiết bị với Cassandra hoặc tạo quan hệ theo dõi với Neo4j.

1. Viết hợp đồng về xác nhận ghi, dữ liệu đọc được, retry và trạng thái chưa rõ kết quả.
2. Chạy một kiểm thử một nút, ghi lại chính xác những thuộc tính nó đã bao phủ.
3. Dựng topology có những vai trò mà kiến trúc triển khai cần; xác minh client khám phá được toàn bộ địa chỉ cần dùng.
4. Chọn hai lỗi: một lỗi làm đổi đường phục vụ và một lỗi có thể tạo kết quả thao tác chưa rõ.
5. Ghi lịch sử thao tác, kiểm tra một bất biến nghiệp vụ và đo thời gian phục hồi theo điều kiện cụ thể.
6. Khôi phục môi trường, đối soát dữ liệu và mô tả các lỗi chưa được bao phủ.

Sản phẩm cần có là một kịch bản có thể chạy lại, một hợp đồng có thể kiểm tra và một báo cáo giới hạn bằng chứng. Kỹ năng cốt lõi là biết kiểm thử hiện tại cho phép kết luận đến đâu, rồi bổ sung đúng topology và lỗi để kiểm tra những cam kết còn thiếu.
