# Xác định yêu cầu nhất quán và mức chấp nhận dữ liệu trễ

Một hệ thống phân tán có thể lưu cùng một dữ liệu ở database chính, read replica, cache, search index và các dịch vụ downstream. Sau khi một giao dịch được ghi thành công, những bản sao này không nhất thiết được cập nhật cùng lúc. Người dùng vừa đổi địa chỉ giao hàng có thể thấy địa chỉ mới trên màn hình tài khoản nhưng trang đơn hàng vẫn hiển thị địa chỉ cũ. Một nhân viên hỗ trợ có thể tra cứu trạng thái thanh toán từ read replica trước khi sự kiện cập nhật được đồng bộ. Những tình huống này không nhất thiết là lỗi nếu độ trễ nằm trong giới hạn đã được nghiệp vụ chấp nhận; chúng trở thành sự cố khi dữ liệu cũ làm người dùng hoặc hệ thống đưa ra quyết định sai.

**Tính nhất quán dữ liệu (data consistency)** mô tả những bảo đảm mà hệ thống cung cấp về thứ tự, khả năng nhìn thấy và giá trị của các thao tác đọc/ghi giữa nhiều client, replica hoặc dịch vụ. **Độ trễ dữ liệu (data staleness)** là khoảng cách giữa trạng thái mà một nơi đọc đang quan sát và trạng thái mới nhất đã được xác nhận ở nguồn có thẩm quyền. **Mức chấp nhận dữ liệu trễ (staleness tolerance)** là giới hạn mà nghiệp vụ cho phép một luồng sử dụng dữ liệu chưa cập nhật, xét theo thời gian, số phiên bản hoặc tác động của dữ liệu cũ.

Trong module DevOps Reliability Operations, yêu cầu nhất quán cần được xác định theo từng luồng nghiệp vụ, không chỉ theo lựa chọn database. Đội phát triển, SRE và owner nghiệp vụ cần biết dữ liệu nào phải cập nhật ngay, dữ liệu nào có thể trễ, cách phát hiện vượt ngưỡng và cách đối soát sau khi phục hồi. Đây là đầu vào quan trọng để đặt SLI/SLO, thiết kế kiến trúc và đánh giá Operational Readiness Review (ORR).

## 1. Bắt đầu từ quy tắc nghiệp vụ và điều gì phải luôn đúng

Trước khi chọn strong consistency hay eventual consistency, cần xác định kết quả nghiệp vụ phải bảo vệ. Một hệ thống có thể chấp nhận dữ liệu catalog chậm cập nhật vài phút nhưng không thể chấp nhận hai đơn hàng cùng giữ một chỗ ngồi cuối cùng.

**Business invariant** là điều kiện nghiệp vụ phải luôn được giữ đúng, bất kể hệ thống phân tán, retry hoặc xử lý bất đồng bộ. Ví dụ:

- Một mã giao dịch không được ghi nhận thanh toán thành công hai lần.
- Tổng số lượng hàng đã giữ không được vượt quá số lượng có thể bán theo quy tắc tồn kho.
- Một đơn hàng không được chuyển sang trạng thái đã thanh toán nếu chưa có xác nhận hợp lệ.
- Một người dùng không được đọc dữ liệu của tenant khác.
- Một số dư không được giảm xuống dưới giới hạn cho phép nếu nghiệp vụ cấm điều đó.
- Một sự kiện đã được chấp nhận bền vững không được âm thầm biến mất.

Các invariant có thể áp dụng ở nhiều cấp: một bản ghi, một aggregate, một giao dịch database, một dịch vụ hoặc một quy trình đi qua nhiều dịch vụ. Cần chỉ rõ ranh giới nơi invariant được bảo đảm. Nếu kiểm tra tồn kho và ghi đơn nằm trong hai dịch vụ độc lập, một transaction cục bộ ở database đơn hàng không tự bảo đảm invariant giữa hai hệ thống.

### Phân biệt dữ liệu và quyết định dựa trên dữ liệu

Cùng một trường dữ liệu có thể được dùng cho các quyết định có mức rủi ro khác nhau. Ví dụ, tồn kho có thể được hiển thị trên trang catalog để người dùng tham khảo, nhưng việc xác nhận giữ hàng cần kiểm tra trạng thái có thẩm quyền và thực hiện thao tác reservation có kiểm soát.

| Dữ liệu / chức năng | Có thể chấp nhận trễ? | Lý do |
|---|---|---|
| Ảnh đại diện và mô tả sản phẩm | Thường có | Bản cũ ngắn hạn ít ảnh hưởng đến giao dịch |
| Danh sách sản phẩm tìm kiếm | Có giới hạn | Search index có thể cập nhật sau, nhưng cần giới hạn tuổi dữ liệu |
| Giá hiển thị | Có điều kiện | Có thể hiển thị giá gần nhất, nhưng phải xác minh lại trước khi chốt giao dịch |
| Số lượng tồn kho hiển thị | Có điều kiện | Có thể mang tính tham khảo; không được coi là xác nhận giữ hàng |
| Trạng thái thanh toán | Rất hạn chế | Dữ liệu cũ có thể gây giao dịch lặp hoặc thông báo sai |
| Quyền truy cập và trạng thái thu hồi quyền | Rất hạn chế | Dữ liệu cũ có thể cho phép truy cập trái phép |
| Số dư hoặc hạn mức | Theo invariant | Đọc cũ có thể dẫn đến chi vượt hoặc ghi đè sai |
| Báo cáo phân tích | Thường có | Có thể trễ theo cửa sổ cập nhật đã công bố |

Không nên gán một mức staleness chung cho toàn bộ database hoặc dịch vụ. Yêu cầu cần gắn với trường dữ liệu, thao tác và quyết định nghiệp vụ sử dụng dữ liệu đó.

## 2. Phân biệt các mô hình nhất quán

Mô hình nhất quán mô tả cách các thao tác đọc và ghi quan sát trạng thái trong hệ thống phân tán. Mỗi mô hình có đánh đổi về độ trễ, khả năng sẵn sàng, thông lượng, độ phức tạp và khả năng chịu lỗi.

### Strong consistency và linearizability

Strong consistency thường được dùng như cách gọi chung cho bảo đảm đọc thấy kết quả ghi theo hợp đồng nhất quán mạnh. Một khái niệm chính xác hơn là **linearizability**: mỗi thao tác có thể được xem như xảy ra tại một thời điểm tức thời nằm giữa lúc bắt đầu và kết thúc, đồng thời tôn trọng thứ tự thời gian thực giữa các thao tác không chồng lấn.

Nếu client A ghi số dư mới và nhận xác nhận thành công, một client khác đọc sau đó phải thấy giá trị mới theo hợp đồng linearizable. Bảo đảm này hữu ích cho dữ liệu cần quyết định tức thời, nhưng thường đòi hỏi phối hợp giữa các replica và có thể làm tăng latency hoặc giảm khả năng phục vụ khi mạng bị chia cắt.

### Serializability của transaction

**Serializability** là thuộc tính của các giao dịch đồng thời: kết quả tương đương với một thứ tự thực thi tuần tự nào đó. Nó bảo vệ tính đúng đắn của các transaction nhưng không tự động có nghĩa mọi lần đọc ở mọi replica đều thấy ngay commit mới nhất theo thời gian thực.

**Strict serializability** kết hợp serializability với thứ tự thời gian thực. Khi mô tả yêu cầu, cần nói rõ đang cần tính chất nào: tính đúng đắn giữa các transaction, thứ tự thời gian thực của thao tác hay khả năng đọc mới nhất sau commit.

### Eventual consistency

Với **eventual consistency**, nếu không có cập nhật mới và quá trình truyền dữ liệu tiếp tục hoạt động, các replica cuối cùng sẽ hội tụ về cùng trạng thái. Mô hình này cho phép replica phục vụ đọc trong khi cập nhật được truyền bất đồng bộ, nhưng không bảo đảm thời điểm hội tụ cố định nếu không có thêm giới hạn.

Eventual consistency phù hợp với dữ liệu có thể trễ như search index, feed, thống kê hoặc bản sao phục vụ phân tích. Nó cần có cơ chế xử lý xung đột, đo replication lag và đối soát nếu dữ liệu có thể được cập nhật từ nhiều nơi.

### Bounded staleness

**Bounded staleness** bổ sung giới hạn có thể đo được cho dữ liệu cũ. Hệ thống có thể cho phép đọc dữ liệu trễ tối đa một khoảng thời gian hoặc một số phiên bản nhất định, theo hợp đồng đã định nghĩa.

Ví dụ, trang danh mục có thể cho phép dữ liệu trễ tối đa 60 giây. Nếu replica vượt ngưỡng, hệ thống có thể chuyển sang nguồn chính, hiển thị dữ liệu stale có cảnh báo hoặc từ chối một thao tác cần dữ liệu mới. Cách xử lý phụ thuộc vào chức năng và tác động nghiệp vụ.

### Causal consistency

**Causal consistency** bảo đảm các thao tác có quan hệ nhân quả được quan sát theo cùng thứ tự. Nếu thao tác B phụ thuộc vào kết quả của A, một client không nên thấy B mà chưa thấy A trong mô hình đã cam kết. Các thao tác không có quan hệ nhân quả có thể được quan sát theo thứ tự khác nhau.

Mô hình này hữu ích cho các luồng cộng tác, bình luận, cập nhật hồ sơ hoặc sự kiện có quan hệ phụ thuộc, khi không cần đồng bộ toàn cục cho mọi thao tác.

### Session guarantees

Một số hệ thống cung cấp các bảo đảm theo phiên người dùng:

- **Read-your-writes:** sau khi người dùng ghi thành công, các lần đọc tiếp theo trong phiên của họ thấy ít nhất bản ghi đó.
- **Monotonic reads:** một phiên không quay ngược về phiên bản cũ hơn sau khi đã thấy phiên bản mới.
- **Monotonic writes:** các lần ghi của cùng phiên được áp dụng theo thứ tự đã cam kết.
- **Writes-follow-reads:** thao tác ghi sau một lần đọc giữ quan hệ phụ thuộc với phiên bản đã đọc.

Các bảo đảm theo phiên cải thiện trải nghiệm khi đọc từ replica hoặc cache, nhưng không đồng nghĩa mọi người dùng đều thấy cùng một trạng thái tức thời. Cần hiểu hệ thống có thực sự hỗ trợ bảo đảm đó hay ứng dụng phải tự giữ session token, version hoặc routing về nguồn phù hợp.

### So sánh các mô hình

| Mô hình | Bảo đảm chính | Đánh đổi / giới hạn | Trường hợp thường gặp |
|---|---|---|---|
| Linearizable / strong | Đọc sau commit theo thứ tự thời gian thực thấy kết quả mới nhất | Có thể tăng latency và cần phối hợp replica | Số dư, quyền, reservation, trạng thái giao dịch quan trọng |
| Serializable | Transaction đồng thời tương đương một thứ tự tuần tự | Không tự bảo đảm đọc mới nhất ở mọi replica | Cập nhật nhiều bản ghi có invariant |
| Eventual | Replica hội tụ khi cập nhật dừng và truyền thành công | Có thể đọc dữ liệu cũ; không có bound nếu không bổ sung | Feed, search index, analytics |
| Bounded staleness | Dữ liệu cũ nằm trong giới hạn thời gian hoặc phiên bản đã định | Cần đo lag và hành vi khi vượt ngưỡng | Catalog, dashboard vận hành, dữ liệu tham khảo |
| Causal | Thao tác có quan hệ nhân quả được quan sát theo thứ tự | Không nhất thiết có thứ tự toàn cục | Cộng tác, luồng sự kiện liên quan |
| Session guarantees | Bảo đảm nhất định trong một phiên client | Không nhất thiết đồng nhất giữa các phiên | Hồ sơ người dùng, giao diện sau cập nhật |

Tên mô hình và mức bảo đảm cụ thể có thể khác giữa database hoặc nền tảng. Không nên suy ra semantics chỉ từ việc nhà cung cấp gọi một chế độ là strong, session hoặc eventual. Cần đọc hợp đồng của sản phẩm và kiểm thử bằng thao tác thực tế.

## 3. Xác định mức chấp nhận dữ liệu trễ

Staleness tolerance cần được xác định theo hậu quả khi sử dụng dữ liệu cũ, không chỉ theo khả năng kỹ thuật của cache hoặc replica.

Với mỗi loại dữ liệu, hãy trả lời:

1. Dữ liệu được tạo hoặc cập nhật ở đâu?
2. Nơi nào là source of truth?
3. Ai hoặc hệ thống nào đọc dữ liệu?
4. Quyết định nào được đưa ra từ dữ liệu đó?
5. Dữ liệu cũ tối đa bao lâu vẫn có thể dùng an toàn?
6. Có thể phát hiện dữ liệu stale bằng timestamp hoặc version không?
7. Khi vượt ngưỡng, hệ thống chuyển sang hành vi nào?
8. Ai xác nhận giới hạn và ai chịu trách nhiệm khi vượt ngưỡng?

### Staleness theo thời gian

Một chính sách có thể đặt tuổi dữ liệu tối đa:

| Loại dữ liệu | Giới hạn minh họa | Hành vi khi vượt giới hạn |
|---|---:|---|
| Nội dung catalog | 5 phút | Làm mới nền hoặc hiển thị dữ liệu cũ có nhãn |
| Search index | 2 phút | Hiển thị kết quả gần nhất; xác minh lại trước thao tác quan trọng |
| Dashboard phân tích | 15 phút | Hiển thị thời điểm cập nhật gần nhất |
| Trạng thái đơn hàng | 5 giây hoặc theo hợp đồng | Đọc từ nguồn có thẩm quyền hoặc thông báo đang cập nhật |
| Tồn kho tham khảo | 10 giây | Không dùng để xác nhận reservation |
| Trạng thái thanh toán | Theo luồng giao dịch; không dùng stale để quyết định ghi nhận | Truy vấn provider hoặc đối soát trạng thái chưa xác định |
| Quyền truy cập | Theo chính sách thu hồi và rủi ro | Kiểm tra nguồn có thẩm quyền hoặc từ chối khi không thể xác minh |

Các con số chỉ minh họa. Giới hạn thực tế cần được owner nghiệp vụ, service owner và đội vận hành thống nhất. Một giá trị 5 giây không tự động an toàn cho mọi đơn hàng; một giá trị 5 phút không tự động quá dài cho mọi catalog.

### Staleness theo phiên bản

Thời gian không phải cách đo duy nhất. Một hệ thống có thể yêu cầu replica đọc không tụt quá 3 phiên bản so với nguồn chính. Điều này hữu ích khi tốc độ ghi thay đổi mạnh và tuổi dữ liệu theo giây không phản ánh chính xác mức tụt hậu.

Có thể dùng:

- Commit sequence hoặc log sequence number.
- Version number của aggregate.
- Event offset của message stream.
- Timestamp của bản cập nhật gần nhất.
- Watermark của pipeline dữ liệu.

Cần xác định cách so sánh version, xử lý clock skew và ý nghĩa của timestamp. Timestamp từ các máy khác nhau có thể lệch đồng hồ; sequence hoặc version do nguồn có thẩm quyền cấp thường phù hợp hơn để xác định thứ tự.

### Staleness theo tác động nghiệp vụ

Có dữ liệu cũ nhưng không gây hậu quả nếu chỉ dùng để hiển thị; cũng có dữ liệu chỉ cũ vài trăm mili giây nhưng có thể làm quyết định sai. Vì vậy, chính sách cần mô tả cả ngưỡng kỹ thuật lẫn điều kiện sử dụng.

Ví dụ: số lượng tồn kho có thể hiển thị gần đúng, nhưng thao tác giữ hàng phải thực hiện atomic reservation hoặc kiểm tra lại tại nguồn có thẩm quyền. Độ trễ của màn hình và tính đúng đắn của giao dịch là hai yêu cầu khác nhau.

## 4. Phân loại dữ liệu theo yêu cầu nhất quán

Một service profile nên lập danh mục dữ liệu theo mức độ quan trọng và loại thao tác. Có thể bắt đầu bằng các nhóm sau:

### Dữ liệu tham khảo và nội dung

Catalog, mô tả, ảnh, danh mục phân loại hoặc dữ liệu nội dung thường có thể chấp nhận trễ nếu có timestamp hoặc cơ chế làm mới. Cần chú ý các trường có ảnh hưởng đến quyết định giao dịch như giá, tình trạng bán, điều kiện pháp lý hoặc cảnh báo an toàn.

### Dữ liệu giao dịch

Đơn hàng, thanh toán, reservation, sổ cái và số dư thường cần invariant mạnh. Các thao tác ghi cần idempotency, transaction boundary, kiểm tra version và cơ chế xử lý kết quả chưa xác định. Replica hoặc cache có thể phục vụ đọc tham khảo nhưng không nên là căn cứ duy nhất cho quyết định ghi.

### Dữ liệu quyền và bảo mật

Danh tính, quyền truy cập, trạng thái thu hồi token, membership và policy cần giới hạn staleness chặt chẽ. Dữ liệu quyền cũ có thể cho phép truy cập sau khi quyền đã bị thu hồi. Cần xác định thời gian propagation tối đa, cách cache quyền, cơ chế revoke và hành vi khi không thể xác minh.

### Dữ liệu phân tích và báo cáo

Dashboard, aggregate, search index và warehouse thường được cập nhật bất đồng bộ. Có thể chấp nhận trễ theo SLA freshness, nhưng cần hiển thị thời điểm dữ liệu được cập nhật và cảnh báo khi pipeline vượt ngưỡng. Báo cáo tài chính hoặc báo cáo tuân thủ có thể có yêu cầu kiểm soát, đối soát và đóng kỳ chặt hơn dashboard thông thường.

### Ma trận dữ liệu tham khảo

| Nhóm | Invariant / yêu cầu | Mô hình có thể phù hợp | Staleness cần quản lý |
|---|---|---|---|
| Catalog | Nội dung và giá hiển thị phải có nguồn, thời điểm cập nhật | Bounded staleness | TTL theo loại trường |
| Search index | Kết quả tìm kiếm cuối cùng phải dẫn đến bản ghi hợp lệ | Eventual hoặc bounded | Index lag và thời gian reindex |
| Inventory | Không oversell theo quy tắc reservation | Strong transaction ở ranh giới giữ hàng | Read display có thể stale; commit reservation phải authoritative |
| Payment | Không ghi nhận trùng hoặc sai trạng thái | Strong transaction cục bộ + đối soát tích hợp | Trạng thái unknown không được suy diễn |
| User profile | Người dùng thấy thay đổi của chính mình | Read-your-writes / bounded | Session guarantee hoặc version |
| Authorization | Thu hồi quyền có hiệu lực trong giới hạn chính sách | Strong hoặc bounded rất chặt | Revoke propagation |
| Analytics | Kết quả báo cáo có thể trễ nhưng phải minh bạch | Eventual / bounded | Freshness SLO |
| Audit log | Sự kiện cần đầy đủ, thứ tự và khả năng truy vết | Durable append / ordered stream | Delivery lag và retention |

Một bảng tham khảo không thay thế phân tích chi tiết. Với mỗi nhóm, cần ghi nguồn có thẩm quyền, owner, consumer, hành vi khi stale và cách khôi phục.

## 5. Hiểu replication lag, freshness và staleness

Các khái niệm này có liên quan nhưng không giống nhau.

- **Replication lag** đo mức độ replica tụt sau nguồn chính, thường bằng thời gian hoặc vị trí log chưa áp dụng.
- **Data freshness** mô tả dữ liệu mới đến đâu so với thời điểm hoặc phiên bản mà nghiệp vụ cần.
- **Staleness** là mức dữ liệu đang đọc cũ hơn trạng thái có thẩm quyền hoặc trạng thái được yêu cầu.
- **Propagation delay** là thời gian thay đổi lan từ nơi phát sinh đến các consumer hoặc bản sao liên quan.

Một replica có replication lag thấp vẫn có thể trả dữ liệu stale nếu nguồn chính đã thay đổi ngay sau lần đồng bộ cuối. Một pipeline analytics có lag 10 phút có thể vẫn đáp ứng yêu cầu báo cáo hàng giờ. Cần xác định metric đúng với câu hỏi nghiệp vụ.

### Đo lag theo thời gian

Có thể đo khoảng cách giữa thời điểm commit ở nguồn và thời điểm consumer áp dụng:

\[
\text{Propagation lag} = t_{\text{applied}} - t_{\text{committed}}
\]

Cách đo này cần đồng hồ đồng bộ và định nghĩa timestamp nhất quán. Nếu clock skew đáng kể, phép trừ timestamp giữa hai máy có thể tạo kết quả âm hoặc sai. Khi có thể, nên dùng log position, event offset hoặc sequence number để đo mức tụt hậu.

### Đo freshness bằng watermark

Với pipeline xử lý sự kiện, watermark thể hiện mốc dữ liệu mà hệ thống đã xử lý đầy đủ theo quy tắc nhất định. Ví dụ, dashboard có thể cho biết dữ liệu đã cập nhật đến 10:15, trong khi thời gian hiện tại là 10:20. Khi đó người dùng hiểu báo cáo đang trễ khoảng 5 phút.

Watermark không đồng nghĩa mọi sự kiện trước mốc đó đều đã đúng hoặc không có sự kiện đến muộn. Cần định nghĩa late-arriving data, xử lý correction và thời điểm dữ liệu được coi là hoàn tất.

### Không dùng average để che giấu tail lag

Nếu 99% sự kiện được áp dụng trong 2 giây nhưng 1% mất 20 phút, average có thể che khuất ảnh hưởng tới nhóm dữ liệu bị chậm. Nên theo dõi p50, p95, p99, max có ngữ cảnh và số lượng phần tử vượt ngưỡng. Với dữ liệu quan trọng, cần cảnh báo theo từng tenant, partition hoặc loại sự kiện nếu độ trễ không phân bố đều.

## 6. Thiết kế ranh giới nhất quán trong kiến trúc

Không nhất thiết mọi thành phần phải dùng cùng một mô hình nhất quán. Một kiến trúc có thể dùng transaction mạnh ở ranh giới giao dịch, event-driven eventual consistency cho cập nhật downstream và cache bounded staleness cho đọc.

### Source of truth

Mỗi dữ liệu quan trọng cần xác định nguồn có thẩm quyền. Ví dụ:

- Transaction database là nguồn chính của trạng thái đơn hàng.
- Payment provider là nguồn xác nhận trạng thái giao dịch bên ngoài, trong khi database nội bộ lưu bản ghi và lịch sử đối soát.
- Inventory service sở hữu reservation và available quantity theo quy tắc nghiệp vụ.
- Identity provider hoặc authorization service quản lý danh tính và quyền.

Không nên để nhiều hệ thống cùng được xem là nguồn chính cho một thuộc tính mà không có quy tắc phân xử. Nếu nhiều hệ thống có thể ghi cùng một dữ liệu, cần xác định ownership, version, conflict policy và cách đồng bộ.

### Transaction boundary

Transaction database thường chỉ bảo đảm atomicity trong phạm vi một transaction và một hệ thống dữ liệu. Khi một luồng đi qua nhiều dịch vụ, không nên giả định một transaction ACID tự động bao phủ tất cả.

Các mẫu thường gặp:

- **Transactional outbox:** ghi trạng thái nghiệp vụ và sự kiện cần phát trong cùng transaction cục bộ; worker phát sự kiện sau.
- **Inbox / idempotent consumer:** lưu dấu sự kiện đã xử lý để tránh tác dụng phụ lặp khi broker giao lại.
- **Saga:** chia quy trình dài thành các transaction cục bộ có bước bù trừ khi một bước thất bại.
- **Reconciliation:** đối chiếu trạng thái giữa các hệ thống khi kết quả không xác định hoặc có sai lệch.
- **Version check / optimistic concurrency:** chỉ cập nhật khi version hiện tại khớp với version đã đọc.

Các mẫu này giúp quản lý tính nhất quán ở ranh giới phân tán nhưng không tự tạo ra một transaction toàn cục. Cần xác định trạng thái trung gian, timeout, retry, compensation và quy trình xử lý trường hợp không thể bù trừ.

### Read-your-writes

Nếu người dùng vừa cập nhật hồ sơ rồi chuyển sang trang khác, việc đọc từ replica chưa nhận bản ghi mới có thể khiến giao diện hiển thị lại dữ liệu cũ. Có thể giải quyết bằng:

- Đọc từ primary trong một khoảng thời gian sau ghi.
- Dùng session token hoặc version để chờ replica đạt ít nhất phiên bản đã ghi.
- Trả lại dữ liệu từ kết quả write cho phiên hiện tại.
- Cache invalidation hoặc cập nhật cache sau commit có kiểm soát.

Mỗi cách có đánh đổi về tải, độ trễ và độ phức tạp. Không nên giả định invalidate cache luôn tức thời nếu có nhiều node hoặc consumer bất đồng bộ.

### Monotonic reads

Một client có thể được định tuyến giữa nhiều replica. Nếu lần đọc đầu thấy version 12 nhưng lần đọc sau bị chuyển đến replica mới chỉ có version 10, người dùng có thể thấy trạng thái lùi về trước. Session affinity, version token hoặc routing theo mức replica đã bắt kịp có thể giúp duy trì monotonic reads.

Cần cân nhắc khi failover hoặc thay đổi topology vì session guarantee có thể không giữ nguyên nếu client chuyển vùng hoặc mất metadata phiên.

## 7. Xử lý xung đột và cập nhật đồng thời

Khi nhiều writer cùng cập nhật một dữ liệu, hệ thống cần quy tắc xác định kết quả. Không có một chiến lược conflict resolution phù hợp cho mọi loại dữ liệu.

### Last-write-wins

Last-write-wins chọn cập nhật được coi là mới nhất theo timestamp hoặc version. Cách này đơn giản nhưng có thể làm mất một cập nhật hợp lệ nếu đồng hồ lệch hoặc hai thao tác độc lập không nên ghi đè nhau.

Không nên dùng last-write-wins cho số dư, thanh toán hoặc dữ liệu cần bảo toàn từng thay đổi nếu không có ledger hoặc invariant bổ sung.

### Versioning và optimistic concurrency

Mỗi bản ghi có version. Client đọc version N và chỉ được ghi nếu version hiện tại vẫn là N. Nếu một client khác đã cập nhật, thao tác bị từ chối hoặc yêu cầu đọc lại và hợp nhất.

Mẫu logic:

~~~text
read record and version N
compute intended change
update record only if current version is still N
if update count is zero:
    reload current state
    resolve conflict or ask caller to retry
~~~

Cơ chế này ngăn lost update trong ranh giới hỗ trợ conditional update. Ứng dụng vẫn cần xác định cách xử lý xung đột nghiệp vụ và tránh retry mù quáng.

### Merge theo nghiệp vụ

Một số dữ liệu có thể hợp nhất thay vì chọn một phiên bản. Ví dụ, hai người dùng thêm hai mục khác nhau vào danh sách có thể được merge. Nhưng hai thay đổi cùng sửa địa chỉ giao hàng hoặc số lượng giữ hàng có thể cần quy tắc nghiệp vụ rõ ràng.

Conflict resolution cần xét:

- Các thay đổi có độc lập không?
- Có thể cộng dồn, hợp nhất hoặc cần chọn một giá trị không?
- Có thứ tự ưu tiên theo nguồn hoặc người dùng không?
- Có thể đảo ngược thay đổi đã áp dụng không?
- Có cần thông báo cho người dùng hoặc yêu cầu xác nhận không?

### CRDT và dữ liệu có thể hợp nhất

Conflict-free Replicated Data Types (CRDTs) là các cấu trúc dữ liệu được thiết kế để cập nhật ở nhiều replica và hội tụ theo quy tắc toán học khi cập nhật được trao đổi. Chúng phù hợp với một số loại dữ liệu như bộ đếm, tập hợp hoặc trạng thái cộng tác. CRDT không phải giải pháp chung cho mọi giao dịch; thiết kế cần chọn đúng cấu trúc và hiểu semantics của phép merge.

Ví dụ, một bộ đếm phân tán có thể hợp nhất các increment mà không mất cập nhật. Nhưng một invariant như “không bán quá số vé còn lại” thường cần reservation hoặc coordination để ngăn nhiều replica cùng xác nhận vượt giới hạn.

## 8. Đối soát dữ liệu và phục hồi sai lệch

Eventual consistency đòi hỏi tổ chức có cách phát hiện và xử lý trường hợp dữ liệu không hội tụ đúng hạn hoặc các hệ thống giữ trạng thái khác nhau.

**Reconciliation** là quy trình so sánh dữ liệu hoặc trạng thái giữa các nguồn để phát hiện và xử lý sai lệch. Nó có thể chạy định kỳ, theo sự kiện hoặc được kích hoạt sau incident.

### Những gì cần đối soát

- Số lượng bản ghi hoặc sự kiện đã tạo và đã xử lý.
- Tổng giá trị giao dịch giữa hệ thống nội bộ và provider.
- Trạng thái đơn hàng, thanh toán, hoàn tiền và reservation.
- Event ID bị thiếu, lặp hoặc đến sai thứ tự.
- Version hoặc watermark giữa nguồn và consumer.
- Dữ liệu bị dead-letter hoặc vượt thời hạn xử lý.
- Các thay đổi đã commit nhưng chưa được phát ra downstream.

### Thiết kế reconciliation an toàn

Một quy trình đối soát cần:

1. Chọn nguồn có thẩm quyền cho từng thuộc tính.
2. Xác định khóa đối chiếu ổn định như transaction ID hoặc event ID.
3. Chọn cửa sổ dữ liệu và xử lý late-arriving records.
4. Phân loại sai lệch: thiếu, trùng, sai trạng thái, sai số tiền hoặc sai thứ tự.
5. Tự động sửa chỉ với trường hợp có quy tắc rõ và thao tác idempotent.
6. Chuyển trường hợp mơ hồ cho người có thẩm quyền.
7. Ghi audit cho thay đổi được thực hiện.
8. Xác minh sau sửa và lưu kết quả.

Không nên tự động ghi đè một hệ thống bằng hệ thống khác nếu chưa xác định nguồn chính. Ví dụ, khi payment provider và database nội bộ không thống nhất, cần truy vấn giao dịch theo mã tham chiếu và áp dụng quy trình đối soát đã phê duyệt.

### Bảo đảm sự kiện không mất

Transactional outbox giúp ghi trạng thái và sự kiện trong cùng transaction. Nếu ứng dụng commit đơn nhưng không phát message vì broker lỗi, worker có thể đọc outbox và phát lại sau. Consumer cần idempotency hoặc inbox để xử lý giao hàng ít nhất một lần mà không tạo tác dụng phụ lặp.

Không nên tuyên bố hệ thống exactly-once end-to-end chỉ vì broker có tính năng exactly-once trong một phạm vi nhất định. Cần xác định ranh giới bảo đảm: producer, broker, consumer, database và tác dụng phụ bên ngoài. Nhiều hệ thống thực tế dựa trên at-least-once delivery kết hợp idempotent processing.

## 9. Đặt SLI/SLO cho tính nhất quán và độ mới dữ liệu

Nếu dữ liệu trễ ảnh hưởng đến người dùng hoặc quy trình, freshness và consistency cần được đo như một phần chất lượng dịch vụ.

Các SLI có thể gồm:

- **Replication lag:** thời gian hoặc số phiên bản replica tụt sau nguồn.
- **Event propagation lag:** thời gian từ commit đến khi consumer áp dụng.
- **Data freshness:** tuổi dữ liệu mới nhất trong kết quả được cung cấp.
- **Queue age:** tuổi của sự kiện chưa xử lý lâu nhất hoặc percentile.
- **Read-your-writes success:** tỷ lệ phiên đọc thấy phiên bản đã ghi.
- **Reconciliation mismatch rate:** tỷ lệ bản ghi hoặc giao dịch sai lệch.
- **Duplicate processing rate:** tỷ lệ sự kiện hoặc tác dụng phụ bị xử lý lặp ngoài mong đợi.
- **Stale-read rate:** tỷ lệ lần đọc vượt ngưỡng freshness đã cam kết.

### Ví dụ SLO freshness

Một dashboard vận hành có thể đặt SLO: 99% dữ liệu hiển thị được cập nhật trong vòng 5 phút. Một luồng đồng bộ hồ sơ có thể yêu cầu 99,9% thay đổi được nhìn thấy trong 10 giây. Các giá trị này chỉ là ví dụ; owner cần xác định dựa trên quyết định mà dữ liệu hỗ trợ.

SLO freshness cần làm rõ:

- Mốc bắt đầu tính là thời điểm commit, event creation hay thời điểm nguồn phát dữ liệu?
- Mốc kết thúc là lúc consumer nhận, xử lý hay dữ liệu có thể được đọc?
- Dữ liệu nào nằm trong tập đo?
- Sự kiện bị loại hoặc dead-letter được tính thế nào?
- Late-arriving event và correction được xử lý ra sao?
- Có phân biệt dữ liệu mới nhưng sai với dữ liệu cũ nhưng hợp lệ không?

Một pipeline có thể có propagation lag thấp nhưng vẫn cung cấp dữ liệu sai do bug transform. Freshness không thay thế data quality và correctness checks.

### Cảnh báo theo ngưỡng và xu hướng

Cần cảnh báo trước khi staleness vượt giới hạn nghiệp vụ. Ví dụ:

- p95 replication lag tiến gần freshness SLO.
- Oldest event age tăng liên tục.
- Consumer lag tăng dù producer rate ổn định.
- Tỷ lệ reconciliation mismatch vượt baseline.
- Read-your-writes failure tăng sau khi thay đổi routing.
- Số lượng event dead-letter tăng.
- Watermark không tiến triển trong một khoảng thời gian.

Cảnh báo cần gắn owner, mức độ sự cố và runbook. Một cảnh báo “replication lag cao” cần chỉ rõ replica, partition, tenant hoặc luồng nghiệp vụ nào bị ảnh hưởng và thao tác nào cần dừng hoặc chuyển nguồn đọc.

## 10. Quy trình xác định yêu cầu nhất quán

Có thể thực hiện theo các bước:

1. **Chọn luồng nghiệp vụ.** Xác định người dùng, kết quả cần bảo vệ và các quyết định dựa trên dữ liệu.
2. **Lập danh mục dữ liệu.** Ghi thuộc tính, source of truth, writer, reader, consumer và mức nhạy cảm.
3. **Xác định invariant.** Mô tả điều gì không được sai, mất, lặp hoặc đảo thứ tự.
4. **Chọn mô hình nhất quán.** Xác định cần linearizable, transactional serializability, causal, session guarantee, bounded staleness hay eventual.
5. **Đặt staleness budget.** Xác định giới hạn theo thời gian, version hoặc watermark và lý do nghiệp vụ.
6. **Thiết kế hành vi khi vượt ngưỡng.** Chọn đọc từ nguồn chính, chờ replica, hiển thị trạng thái cập nhật, từ chối thao tác hoặc dùng chế độ suy giảm.
7. **Thiết kế xử lý xung đột và phục hồi.** Xác định versioning, idempotency, outbox/inbox, saga và reconciliation.
8. **Định nghĩa SLI/SLO và alert.** Đo lag, freshness, stale reads, mismatch và queue age.
9. **Kiểm thử và ghi bằng chứng.** Mô phỏng lag, partition, duplicate, out-of-order và recovery.
10. **Đưa vào service profile và ORR.** Ghi owner, rủi ro còn lại, runbook và quyết định chấp nhận.

~~~mermaid
flowchart TD
    A["Xác định luồng nghiệp vụ"] --> B["Lập danh mục dữ liệu và source of truth"]
    B --> C["Ghi business invariants"]
    C --> D["Chọn consistency model"]
    D --> E["Đặt staleness budget"]
    E --> F["Thiết kế hành vi khi vượt ngưỡng"]
    F --> G["Thiết kế conflict resolution và reconciliation"]
    G --> H["Định nghĩa SLI/SLO và alert"]
    H --> I["Kiểm thử lag, lỗi và phục hồi"]
    I --> J["Ghi bằng chứng vào ORR"]
~~~

### Mẫu data consistency profile

~~~yaml
data_contract:
  name: order-status
  owner: commerce-orders
  source_of_truth: order-database
  readers:
    - customer-order-api
    - support-dashboard
    - analytics-pipeline

  invariants:
    - "Một order_id chỉ có một trạng thái chuyển tiếp hợp lệ tại mỗi version"
    - "Không đánh dấu paid nếu chưa có xác nhận thanh toán"

  consistency:
    write_model: transactional
    customer_read: read-your-writes
    support_read: bounded-staleness
    analytics_read: eventual

  staleness:
    customer_read_max_age_seconds: 2
    support_dashboard_max_age_seconds: 30
    analytics_max_age_seconds: 900

  on_staleness_breach:
    customer_read: "read-authoritative-source-or-return-updating"
    support_dashboard: "show-last-updated-and-alert"
    analytics: "mark-data-delayed-and-alert-owner"

  recovery:
    idempotency_key: order_event_id
    reconciliation: enabled
    runbook: "link-to-approved-runbook"
~~~

Mẫu này chỉ minh họa cách mô tả hợp đồng dữ liệu, không phải schema chuẩn hoặc cấu hình production. Các giá trị staleness, mô hình đọc và hành vi khi vượt ngưỡng phải được xác nhận với owner nghiệp vụ và kiểm chứng trong môi trường thực tế.

## 11. Kiểm thử tính nhất quán và mức chấp nhận dữ liệu trễ

Kiểm thử cần xác minh cả hành vi bình thường, độ trễ, lỗi mạng, xử lý đồng thời và phục hồi.

| Kịch bản | Điều cần xác minh |
|---|---|
| Read immediately after write | Client có thấy bản ghi mới theo hợp đồng read-your-writes không? |
| Replica lag tăng | Hệ thống có đo lag, cảnh báo và chọn hành vi khi vượt staleness budget không? |
| Network partition | Hệ thống có giữ invariant và biểu hiện đúng giới hạn consistency không? |
| Concurrent update | Có ngăn lost update hoặc xử lý conflict theo quy tắc không? |
| Duplicate event | Consumer có idempotent và tránh tác dụng phụ lặp không? |
| Out-of-order event | Hệ thống có phát hiện version cũ hoặc giữ thứ tự cần thiết không? |
| Consumer outage | Outbox/queue có giữ sự kiện bền vững và cảnh báo backlog không? |
| Cache stale | Dữ liệu stale có bị dùng sai cho thao tác quan trọng không? |
| Failover | Sau khi chuyển replica hoặc vùng, session guarantee và version có được duy trì không? |
| Reconciliation | Sai lệch có được phát hiện, sửa đúng nguồn và audit không? |
| Recovery burst | Khi consumer phục hồi, backlog có được xử lý mà không gây quá tải hoặc duplicate không? |

### Kiểm thử theo invariant

Mỗi invariant cần một hoặc nhiều test có thể chứng minh nó không bị phá vỡ trong các kịch bản đã chọn. Ví dụ, với invariant không oversell:

- Nhiều client đồng thời đặt mặt hàng cuối cùng.
- Một request timeout sau khi reservation đã commit.
- Consumer nhận lại cùng event nhiều lần.
- Replica đọc chậm nhưng người dùng vẫn gửi thao tác ghi mới.
- Một vùng bị mất trong lúc reservation đang diễn ra.

Tiêu chí đạt không chỉ là API trả lỗi hoặc trả thành công. Cần xác minh trạng thái cuối cùng, số lượng reservation, ledger, event và hành vi đối soát.

### Kiểm thử staleness budget

Có thể tạo một cập nhật có version hoặc timestamp đã biết, sau đó đo thời gian đến khi các reader khác nhìn thấy nó. Thử nghiệm nên bao gồm tải bình thường, tải cao, consumer chậm và mạng gián đoạn. Ghi p50/p95/p99, số lần vượt ngưỡng và thời gian phục hồi.

Nếu hệ thống chỉ đo lag ở broker nhưng người dùng đọc qua cache và search index, cần đo đến điểm cuối mà người dùng thực sự quan sát. Tổng propagation path có thể dài hơn từng thành phần riêng lẻ.

## 12. Ví dụ tổng hợp: đơn hàng, thanh toán và dashboard hỗ trợ

Một nền tảng thương mại điện tử có các thành phần:

- Order service sở hữu trạng thái đơn hàng.
- Payment service lưu trạng thái xử lý thanh toán nội bộ và tích hợp provider.
- Inventory service quản lý reservation.
- Event broker truyền cập nhật đến dashboard hỗ trợ và analytics.
- Read replica và cache phục vụ các truy vấn đọc.

### Xác định invariant

- Đơn chỉ được đánh dấu paid khi có xác nhận thanh toán hợp lệ.
- Một payment reference không tạo nhiều lần ghi nhận thanh toán.
- Reservation không vượt quá số lượng được phép giữ.
- Sự kiện cập nhật trạng thái đã commit phải được phát hoặc có thể phát lại.
- Dashboard không được trình bày trạng thái cũ như kết quả cuối cùng nếu dữ liệu đang chờ cập nhật.

### Chọn mức nhất quán theo luồng

| Luồng | Yêu cầu | Mô hình / kỹ thuật |
|---|---|---|
| Ghi nhận thanh toán | Không ghi nhận trùng và giữ đúng trạng thái | Transaction cục bộ, idempotency và đối soát provider |
| Giữ hàng | Không oversell | Atomic reservation hoặc conditional update tại nguồn có thẩm quyền |
| Khách vừa đặt đơn xem trạng thái | Thấy ít nhất trạng thái đã xác nhận trong phiên | Read-your-writes hoặc đọc từ nguồn authoritative |
| Nhân viên hỗ trợ xem đơn | Có thể chấp nhận trễ ngắn nếu hiển thị thời điểm cập nhật | Bounded staleness |
| Dashboard phân tích | Có thể trễ theo cửa sổ báo cáo | Eventual consistency với freshness SLO |

### Xử lý khi dashboard chậm cập nhật

Nếu broker hoặc consumer gặp sự cố, Order service vẫn ghi trạng thái đơn và outbox trong transaction. Dashboard có thể hiển thị trạng thái cập nhật gần nhất cùng timestamp, đồng thời phát cảnh báo khi oldest event age vượt ngưỡng. Khi consumer phục hồi, sự kiện được phát lại theo thứ tự và xử lý idempotent. Reconciliation kiểm tra các đơn đã commit nhưng dashboard chưa phản ánh.

Nếu khách hàng cần xem ngay kết quả đặt hàng, API khách hàng không nên phụ thuộc vào dashboard analytics. Nó cần đọc từ nguồn có thẩm quyền hoặc bảo đảm read-your-writes theo hợp đồng.

### Quyết định ORR

ORR cần xem bằng chứng rằng:

- Source of truth và owner của từng thuộc tính đã rõ.
- Invariant được bảo vệ tại ranh giới ghi.
- Read-your-writes hoặc bounded staleness được kiểm thử.
- Freshness SLO có metric và alert.
- Outbox, retry và consumer idempotency được kiểm tra.
- Reconciliation có runbook, owner và audit.
- Khi dữ liệu vượt staleness budget, ứng dụng không đưa ra quyết định sai.
- Rủi ro còn lại có người phê duyệt theo thẩm quyền.

## 13. Những sai lầm thường gặp

**Chọn consistency model trước khi hiểu nghiệp vụ.** Một database hỗ trợ strong consistency không tự bảo đảm toàn bộ quy trình nhiều dịch vụ giữ invariant. Cần xác định ranh giới giao dịch và dữ liệu có thẩm quyền.

**Dùng một staleness budget cho mọi dữ liệu.** Catalog, số dư, quyền truy cập và báo cáo có hậu quả khác nhau. Cần đặt giới hạn theo từng trường và quyết định.

**Coi eventual consistency luôn tự hội tụ nhanh.** Eventual consistency không tự bảo đảm một giới hạn thời gian. Cần đo propagation lag, queue age và định nghĩa hành vi khi vượt ngưỡng.

**Nhầm replication lag với freshness đầu cuối.** Replica có thể bắt kịp nhưng cache hoặc search index vẫn stale. Cần đo tại điểm reader sử dụng.

**Dùng timestamp giữa các máy mà không xét clock skew.** Thứ tự hoặc tuổi dữ liệu có thể bị tính sai. Nên dùng version, sequence hoặc đồng hồ đồng bộ có giới hạn rõ.

**Giả định transaction database bao phủ nhiều dịch vụ.** Transaction cục bộ không tự bảo đảm atomicity end-to-end. Cần outbox, saga, idempotency và reconciliation.

**Dùng last-write-wins cho dữ liệu giao dịch.** Một cập nhật hợp lệ có thể bị ghi đè. Cần versioning hoặc quy tắc merge theo nghiệp vụ.

**Gọi xử lý bất đồng bộ là exactly-once.** Broker delivery guarantee không tự bảo đảm mọi tác dụng phụ bên ngoài chỉ xảy ra một lần. Cần xác định phạm vi và dùng idempotency.

**Không hiển thị thời điểm cập nhật.** Người dùng không biết dữ liệu đang cũ. Dashboard và API nên cung cấp freshness metadata khi phù hợp.

**Không kiểm thử khi consumer phục hồi.** Backlog replay có thể gây duplicate hoặc quá tải. Cần thử cả quá trình drain và reconciliation.

**Không có owner cho sai lệch.** Khi mismatch xuất hiện, không rõ đội nào điều tra hoặc ai có quyền sửa. Data owner, service owner và runbook cần được xác định.

## Kết luận

Yêu cầu nhất quán cần bắt đầu từ invariant và quyết định nghiệp vụ mà dữ liệu hỗ trợ. Dữ liệu tham khảo hoặc phân tích có thể chấp nhận eventual hoặc bounded staleness; giao dịch, số dư, quyền và reservation cần bảo đảm mạnh tại ranh giới quan trọng. Cùng một dữ liệu có thể dùng mô hình đọc khác nhau cho khách hàng, nhân viên hỗ trợ và analytics, miễn là hợp đồng và giới hạn được ghi rõ.

Mức chấp nhận dữ liệu trễ phải đo được theo thời gian, version hoặc watermark, có hành vi khi vượt ngưỡng và có owner chịu trách nhiệm. Telemetry, SLI/SLO, kiểm thử lag, idempotency và reconciliation cung cấp bằng chứng để ORR xác nhận hệ thống giữ đúng quy tắc nghiệp vụ khi dữ liệu chưa đồng bộ. Khi các yêu cầu này được xác định và kiểm chứng, đội vận hành có thể bàn giao dịch vụ với hiểu biết rõ ràng về tính nhất quán, rủi ro dữ liệu và cách phục hồi.

