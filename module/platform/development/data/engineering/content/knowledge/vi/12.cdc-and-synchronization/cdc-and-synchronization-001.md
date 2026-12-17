# Phân biệt CDC dựa trên log, truy vấn và trigger

Một pipeline cần biết đơn hàng nào đã được thêm, sửa hoặc xóa ở nguồn. Nó có thể đọc nhật ký thay đổi, định kỳ truy vấn bảng hoặc dùng trigger ghi nhận thao tác. Ba cách có thể cùng giúp đồng bộ trạng thái, nhưng không mặc nhiên quan sát được cùng một tập thay đổi hoặc tạo cùng tải lên hệ thống vận hành.

**Change Data Capture — CDC** là thu thập thay đổi dữ liệu để các hệ khác có thể xử lý chúng. Trong Data Engineering, CDC thường cung cấp đầu vào cho kho dữ liệu, lakehouse, bảng trạng thái hoặc sổ sự kiện. Spark, các mô hình dbt, bộ điều phối, kiểm tra chất lượng, lineage và DataOps nằm ở những đoạn tiếp theo hoặc hỗ trợ vận hành; lựa chọn công cụ đó không thay thế việc xác định nguồn thay đổi, ngữ nghĩa và ranh giới phục hồi.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Giải thích CDC dựa trên log, truy vấn và trigger lấy thông tin từ đâu.
- Phân biệt đồng bộ trạng thái cuối với giữ mọi thay đổi trung gian.
- Nhận diện cách mỗi phương pháp xử lý insert, update, delete và rollback.
- Đánh giá tác động lên nguồn, quyền, độ trễ và lưu giữ lịch sử.
- Xác định điều kiện nối snapshot ban đầu với luồng thay đổi.
- Thiết kế kiểm chứng về thứ tự, bản gửi lại và phục hồi trước khi cam kết đồng bộ.

## 2. Bắt đầu từ nhu cầu: cần trạng thái hay lịch sử?

Có hai yêu cầu khác nhau:

1. **Đồng bộ trạng thái:** đích phản ánh trạng thái nguồn tại một mốc đã xác định, trong độ trễ cho phép.
2. **Giữ lịch sử thay đổi:** biết những lần thêm/sửa/xóa đã xảy ra trong phạm vi được yêu cầu, kể cả một trạng thái tồn tại rất ngắn giữa hai lần đọc.

Một truy vấn định kỳ có thể đủ cho yêu cầu thứ nhất mà không đủ cho yêu cầu thứ hai. Nếu một đơn đổi amount 100 → 120 → 140 giữa hai lần polling, đọc bảng hiện tại có thể chỉ thấy 140. Không thể khôi phục giá trị 120 từ trạng thái cuối nếu không còn nguồn lịch sử khác.

Ngược lại, có đầy đủ sự kiện thay đổi chưa tự bảo đảm bảng hiện tại đúng: consumer có thể xử lý sai thứ tự, bỏ thao tác xóa hoặc áp một số gia hai lần. Cần thiết kế cả nguồn capture và phép áp dụng ở đích.

### 2.1. CDC không luôn là sự kiện nghiệp vụ

Một bản cập nhật dòng có thể là sửa chính tả, đồng bộ kỹ thuật hoặc một phần của giao dịch lớn hơn. Nó không tự nói “đơn đã được giao” chỉ vì một cột đổi.

CDC phản ánh giao diện thay đổi dữ liệu mà nguồn cung cấp. Muốn xây sự kiện miền hoặc chỉ số nghiệp vụ, cần hiểu quy tắc nguồn và phép biến đổi phù hợp. Không mặc định một lần UPDATE tương đương đúng một sự kiện nghiệp vụ hoàn chỉnh.

## 3. Hợp đồng thay đổi cần có những gì?

| Thành phần | Câu hỏi cần làm rõ |
|---|---|
| Định danh | Bảng/đối tượng nào, khóa và namespace nào? |
| Thao tác | Thêm, sửa, xóa, thay khóa, thay schema được biểu diễn ra sao? |
| Payload | Có ảnh trước, ảnh sau, khóa hay chỉ những trường đổi? |
| Thứ tự | Vị trí nào so được trong phạm vi nào? Có ranh giới giao dịch không? |
| Commit | Thay đổi chưa commit hoặc rollback được xử lý thế nào? |
| Thời gian | Timestamp là thời điểm nghiệp vụ, ghi nguồn, commit hay nhận? |
| Tiến độ | Mốc đã đọc/đã lưu bền/đã áp đích được phân biệt ra sao? |
| Lịch sử | Giữ được bao lâu, có phát lại không, khi vượt hạn thì làm gì? |
| Dữ liệu đầu | Snapshot ban đầu có được nối an toàn với thay đổi không? |
| Vận hành | Quyền, tải nguồn, lỗi, schema và người chịu trách nhiệm? |

Tên phương pháp không tự trả lời các câu hỏi trên. Hai connector cùng đọc log có thể khác cấu hình ảnh trước/sau hoặc hỗ trợ DDL. Hai pipeline polling cùng dùng updated_at có thể khác bảo đảm về commit muộn.

## 4. CDC dựa trên log

### 4.1. Cơ chế khái quát

Cơ sở dữ liệu có nhật ký phục vụ những trách nhiệm nội bộ như phục hồi hoặc sao chép. Một giao diện capture được hỗ trợ có thể đọc/giải mã thay đổi từ các cơ chế đó rồi phát ra bản ghi phù hợp cho consumer.

```mermaid
flowchart LR
    A[Giao dịch nguồn] --> B[Nhật ký hoặc giao diện thay đổi được hỗ trợ]
    B --> C[Connector đọc/giải mã]
    C --> D[Đầu vào thay đổi có tiến độ]
    D --> E[Raw, xử lý và bảng đích]
```

Không nhất thiết đọc trực tiếp các tệp log vật lý bằng mã tự viết. Giao diện có thể cung cấp biểu diễn logic, cơ chế subscription hoặc những cấu trúc do hệ quản trị quản lý. Phải dùng đường được nguồn và môi trường hỗ trợ.

### 4.2. Có thể quan sát được gì?

Trong phạm vi cấu hình và hỗ trợ đúng, log-based CDC có thể cung cấp insert, update và delete, cùng vị trí nguồn hoặc metadata giao dịch. Nó có thể giữ những trạng thái trung gian đã commit mà query trạng thái hiện tại bỏ lỡ.

Không được mặc định mọi bản ghi luôn có toàn bộ ảnh trước/sau. Nguồn có thể yêu cầu cấu hình riêng để có khóa xóa hoặc ảnh cũ; một số loại cột, bảng hoặc thao tác có giới hạn. Thay đổi schema, truncate, bulk load hoặc sửa khóa cũng cần được kiểm tra riêng.

### 4.3. Commit, rollback và thứ tự

Consumer thông thường cần những thay đổi đã commit theo giao diện và không áp dữ liệu bị rollback như trạng thái chính thức. Cách connector đệm giao dịch, phát dấu commit hoặc làm lộ ranh giới phụ thuộc hệ thống.

Một giao dịch nguồn thay nhiều bảng có thể được phát thành nhiều record và được consumer ghi nhiều lần. Bảo đảm giao dịch ở nguồn không tự kéo tới mọi bảng đích. Nếu sản phẩm cần công bố nguyên khối liên bảng, phải thiết kế và kiểm chứng ranh giới đó.

Thứ tự vị trí nguồn có thể có phạm vi cụ thể. Khi chia partition hoặc chạy song song, thứ tự giao nhận toàn cục có thể thay. Cần giữ thứ tự đủ cho từng khóa và giao dịch theo yêu cầu, không tự so offset của hai partition như cùng một trục.

### 4.4. Tác động và giới hạn

Log-based CDC thường tránh việc định kỳ quét toàn bộ bảng để tìm thay đổi, nhưng không có nghĩa không tạo tải. Cần tính giải mã, I/O log, mạng, giao dịch lớn và phần lịch sử giữ lại cho consumer chậm.

Một consumer bị trễ có thể khiến lịch sử cần giữ tăng theo cơ chế nguồn, hoặc vượt thời hạn rồi không còn đọc lại được. Cần giám sát cả độ trễ và dung lượng/giới hạn nguồn liên quan.

Quyền đọc log có thể rộng hoặc cần cấu hình ở cấp cơ sở dữ liệu. Kiểm tra phạm vi bảng/cột và các dữ liệu không cần thiết; không coi quyền kỹ thuật là quyền sử dụng mọi nội dung được quan sát.

## 5. CDC dựa trên truy vấn

### 5.1. Polling trạng thái hiện tại

Client định kỳ query bảng để tìm dòng mới hoặc đổi. Những cơ chế thường gặp gồm:

- Quét toàn bộ một phạm vi rồi so với snapshot trước.
- Đọc các dòng có mốc cập nhật trong khoảng.
- Dùng phiên bản hoặc giao diện tracking được nguồn cung cấp.
- Đọc một bảng thay đổi do nguồn quản lý riêng.

Cần phân biệt query bảng hiện tại với query một sổ thay đổi. Nếu một bảng audit có mọi phiên bản và được đọc bằng SQL, lịch sử có được là nhờ cơ chế tạo audit, không phải chỉ vì client dùng câu SELECT.

### 5.2. Mốc ID chỉ bắt một loại thay đổi

Đọc ID lớn hơn lần trước có thể hữu ích cho một nguồn chỉ thêm với những điều kiện nhất định. Nó không tự tìm được update hoặc delete của ID cũ.

ID tăng cũng không mặc định bằng thứ tự commit. Một giao dịch có thể được cấp ID trước nhưng commit sau. Nếu client chốt mốc chỉ dựa vào giá trị lớn nhất mà chưa hiểu giao dịch nguồn, có thể bỏ dữ liệu commit muộn.

### 5.3. updated_at cần nhiều điều kiện

Ví dụ SQL khái niệm:

```sql
SELECT order_id, amount, status, updated_at
FROM orders
WHERE updated_at > :last_seen_at
ORDER BY updated_at, order_id;
```

Các tham số chỉ minh họa, không phải cú pháp chung cho mọi client. Cách này có thể bỏ sót nếu:

- Nhiều dòng cùng timestamp nhưng checkpoint tiến sau một phần.
- Một đường cập nhật không đổi updated_at.
- Giao dịch commit muộn với timestamp nhỏ hơn mốc đã chốt.
- Timestamp chỉ có độ chính xác hạn chế hoặc đồng hồ không đáng tin.
- Dòng bị xóa hẳn và không còn trong bảng để query.

Khóa phụ, vùng đọc chồng hoặc cửa sổ thời gian có thể xử lý một số tình huống trong phạm vi giả định rõ. Chúng không tự bảo đảm mọi thay đổi sẽ được bắt nếu nguồn có thể trễ không giới hạn hoặc không giữ thông tin cần thiết.

### 5.4. Xóa và snapshot đầy đủ

Soft delete có thể cung cấp cờ/mốc để query; hard delete thường không để lại dòng hiện tại. Đọc toàn phần rồi so tập khóa có thể phát hiện khóa biến mất **nếu** hai snapshot đầy đủ, phạm vi đúng và cách xử lý thay đổi nhất quán.

Một snapshot thiếu tệp/trang không được diễn giải thành xóa hàng loạt. Phải có điều kiện hoàn tất và cùng bộ lọc. Xóa rồi thêm lại cùng khóa giữa hai lần đọc còn có thể không thể hiện như hai thao tác từ dữ liệu cuối.

### 5.5. Lợi ích và chi phí

Query-based capture có thể dễ tiếp cận hơn khi không có quyền log và nguồn có giao diện đọc phù hợp. Nó có thể đủ cho snapshot định kỳ hoặc trạng thái cuối với độ trễ chấp nhận được.

Chi phí nằm ở các query, chỉ mục, sort, I/O, kết nối và snapshot. Chạy query nhỏ nhiều lần vẫn có thể gây nhiều scan nếu bộ lọc không dùng được cấu trúc truy cập phù hợp. Cần đo tác động lên ứng dụng nguồn và quản lý ngân sách dùng chung.

## 6. CDC dựa trên trigger

### 6.1. Cơ chế khái quát

Trigger gắn với thao tác nguồn có thể ghi một dòng vào bảng audit/change để consumer đọc sau. Ví dụ mỗi lần thay đổi đơn, trigger ghi khóa, loại thao tác, payload và metadata phù hợp.

```mermaid
flowchart LR
    A[INSERT/UPDATE/DELETE nguồn] --> B[Trigger được cấu hình]
    B --> C[Bảng thay đổi/audit]
    C --> D[Consumer đọc và giữ tiến độ]
    D --> E[Raw và bảng đích]
```

Đây là mô hình tổng quát. Trigger có thể chạy ở các thời điểm/cấp khác nhau theo hệ quản trị; cần kiểm tra có những đường ghi nào không kích hoạt nó hoặc bị cấu hình bỏ qua không.

### 6.2. Giữ audit cùng giao dịch

Nếu bản audit được ghi trong cùng giao dịch với thay đổi nguồn và toàn bộ giao dịch rollback, bản audit tương ứng cũng phải rollback theo semantics đã chọn. Điều đó giúp không phát sự kiện chính thức cho một thay đổi đã bị hủy.

Không gọi trực tiếp một hệ thống ngoài trong trigger rồi giả định tác động đó sẽ rollback cùng cơ sở dữ liệu. Nếu nguồn rollback sau khi thông báo đã gửi, consumer có thể nhận một thay đổi không tồn tại. Cần cơ chế giao nhận hoặc outbox phù hợp nếu muốn phát ra ngoài.

Một outbox do ứng dụng ghi sự kiện miền cũng không hoàn toàn đồng nghĩa trigger CDC. Nó có hợp đồng nội dung và trách nhiệm khác; không dùng hai tên thay nhau mà bỏ qua semantics.

### 6.3. Thông tin có thể giữ

Trigger có thể ghi loại thao tác và ảnh dữ liệu được phép/được hỗ trợ, gồm khóa cũ cho delete hoặc thay khóa. Nhưng chỉ giữ những gì mã trigger thực sự ghi; không mặc định có đầy đủ mọi cột và mọi trường hợp.

Bảng audit có thể cần định danh sự kiện, metadata giao dịch và cơ chế đọc nhất quán. Dùng sequence tạo audit ID chưa tự bảo đảm thứ tự commit toàn cục: một giao dịch lấy số nhỏ có thể commit sau giao dịch có số lớn.

Vì vậy đọc audit bằng `id > last_id` rồi tiến ngay tới MAX vẫn cần được đánh giá về giao dịch chưa commit và phạm vi tiến độ. Trigger giữ sự kiện không tự giải quyết mọi bài toán checkpoint cho consumer.

### 6.4. Tác động trực tiếp lên đường ghi

Trigger làm thêm công việc trong hoặc quanh giao dịch nguồn theo cơ chế triển khai. Ghi thêm audit có thể tăng độ trễ, dung lượng, log và tranh chấp. Lỗi trigger có thể làm giao dịch nghiệp vụ thất bại theo semantics hệ quản trị.

Giữ trigger tối thiểu, không nhét phép biến đổi phân tích nặng vào đường ghi nguồn. Query/audit consumer ở phía sau có ngân sách riêng, không được dọn audit trước khi mọi consumer cần thiết đã đi qua theo chính sách.

Schema đổi có thể làm trigger không còn ghi đúng hoặc gây lỗi. Cần quản lý mã trigger, triển khai và các quyền thay đổi cùng vòng đời nguồn.

## 7. So sánh theo điều kiện thực tế

| Tiêu chí | Dựa trên log | Dựa trên query bảng hiện tại | Dựa trên trigger + audit |
|---|---|---|---|
| Nguồn thông tin | Nhật ký/giao diện thay đổi nguồn | Trạng thái đọc được khi query | Audit được tạo khi thao tác xảy ra |
| Trạng thái trung gian | Có thể giữ trong phạm vi capture đã cấu hình | Có thể mất giữa hai lần đọc | Có thể giữ nếu trigger bao phủ và audit còn đủ |
| Insert | Qua giao diện thay đổi | Theo khóa/mốc hoặc so snapshot | Bản audit từ trigger phù hợp |
| Update | Theo payload và cấu hình ảnh | Thấy trạng thái được đọc, không tự mọi phiên bản | Theo những cột/ảnh trigger ghi |
| Hard delete | Có thể có tín hiệu/khóa theo cấu hình | Cần snapshot so sánh hoặc nguồn xóa khác | Trigger có thể giữ khóa/ảnh xóa |
| Tác động nguồn | Giải mã/log/lưu giữ, không bằng 0 | Query, scan, kết nối, snapshot | Thêm công việc đường ghi và audit |
| Quyền và triển khai | Cần giao diện/quyền/cấu hình phù hợp | Cần quyền query, nhưng có thể vẫn bị giới hạn | Cần quyền triển khai và duy trì trigger |
| Replay | Theo vị trí và thời hạn nguồn/đường lưu | Cần snapshot/lịch sử hoặc khả năng đọc lại tương ứng | Theo audit còn được giữ và tiến độ đúng |
| Thay schema | Phụ thuộc connector/giao thức | Query/parser/mapping phải đổi | Trigger/audit/consumer phải cùng được xem xét |
| Độ trễ | Có thể thấp nhưng phải đo đầu cuối | Có phần chờ polling và thời gian query | Capture sớm nhưng consumer/đích vẫn có độ trễ |

Bảng là mô hình so sánh, không phải bảo đảm cho mọi sản phẩm. Một log connector không hỗ trợ loại bảng cần dùng có thể không khả thi; một query nguồn được thiết kế tốt có thể đủ nhu cầu và dễ vận hành hơn một triển khai log phức tạp.

Không chọn trigger như “không cần đụng nguồn” vì bản thân trigger là một thay đổi nguồn. Cũng không gọi log-based là “không ảnh hưởng ứng dụng” khi việc giữ log và giải mã chưa được đo.

## 8. Ví dụ cùng một chuỗi thay đổi

### 8.1. Trạng thái và giao dịch

Dữ kiện học tập, amount dùng cùng đơn vị giả định. Bảng nguồn ban đầu đã commit:

| Đơn | Amount |
|---|---:|
| O1 | 100 |
| O2 | 200 |

Giữa lần query Q0 và Q1 có bốn thao tác đã commit theo trình tự của ví dụ:

1. U1: O1 từ 100 thành 120.
2. U2: O1 từ 120 thành 140.
3. D1: xóa O2.
4. I1: thêm O3 amount 50.

Không có rollback, giao dịch đồng thời hoặc sửa khóa trong fixture này. Những trường hợp đó phải thử riêng nếu kiến trúc cần hỗ trợ.

### 8.2. Query trạng thái cuối

Q1 đầy đủ và nhất quán thấy O1 amount 140, O3 amount 50. So với Q0 có thể nhận ra O2 biến mất và O1 đổi, nếu snapshot/khóa/phạm vi đều đúng.

Nhưng chỉ từ Q0/Q1 không khôi phục được trạng thái O1 amount 120 và không chứng minh chính xác mọi thao tác giữa hai lần. Nếu chỉ query updated_at, có thể thấy O1/O3 nhưng không có hard delete O2.

### 8.3. Log hoặc audit đầy đủ

Giả sử log capture và trigger audit đều được cấu hình bao phủ cả bốn thao tác, có thứ tự và commit semantics đúng. Chúng có thể cung cấp U1/U2/D1/I1 cho consumer.

Sổ thay đổi có bốn sự kiện mới, nhưng bảng trạng thái cuối có hai đơn và tổng amount `140 + 50 = 190`. Cộng amount 120, 140 và 50 như các giao dịch độc lập không phải tổng trạng thái cuối.

Nếu giao lại U1 sau khi U2 đã được áp, bảng hiện tại không được lùi O1 về 120. Consumer cần định danh và thứ tự phiên bản/nguồn đúng; nguồn có lịch sử chưa tự làm đích xử lý đúng.

### 8.4. Hai yêu cầu dẫn đến lựa chọn khác nhau

Nếu chỉ cần trạng thái mỗi giờ và có snapshot đầy đủ ít tốn nguồn, query có thể là ứng viên. Nếu cần mọi thay đổi đã commit để dựng lịch sử chi tiết, chỉ query trạng thái hiện tại không đủ; cần log, audit hoặc một giao diện lịch sử tương đương được hỗ trợ.

Không có dữ kiện về nền tảng, quyền, khối lượng và ngân sách nên ví dụ chưa chọn một sản phẩm cụ thể.

## 9. Snapshot ban đầu và chuyển sang thay đổi

Khi CDC bắt đầu, đích thường chưa có trạng thái nền. Cần một quy trình nối snapshot với phạm vi thay đổi, sao cho không có khoảng trống và không áp chồng sai.

```text
Xác định giao thức snapshot/change boundary
→ thu snapshot và thay đổi cần thiết theo giao thức
→ giữ metadata/vị trí và điều kiện nhất quán
→ xử lý overlap hoặc chuyển giao đúng quy tắc
→ kiểm tra trạng thái nền và tiếp tục tiến độ
```

Không có một thứ tự thủ công như “lấy offset rồi SELECT toàn bảng” đúng cho mọi hệ quản trị. Nó có thể bỏ hoặc đếm chồng thay đổi khi snapshot không cùng ranh giới log. Dùng giao thức connector/nguồn hỗ trợ và thử các thay đổi xảy ra trong lúc snapshot.

Với trigger, bật audit trước/sau snapshot cũng cần ranh giới tương tự. Với query, một lần full load rồi chuyển updated_at vẫn cần xác định mốc và các giao dịch đang mở.

Nếu snapshot nhiều bảng không có cùng mức nhất quán, ghi rõ giới hạn và cách đối soát/điều hòa. Đừng coi từng bảng đúng riêng là bằng chứng mọi quan hệ liên bảng đã cùng trạng thái.

## 10. Ghi đích và checkpoint

### 10.1. Ba mốc tiến độ

- Đã đọc được từ nguồn.
- Đã lưu bền payload và metadata đủ phục hồi.
- Đã áp/công bố ở đích theo hợp đồng.

Một mốc có thể tiến trước mốc khác nếu có ledger/đường phục hồi rõ. Không tiến mốc “đã xử lý xong” chỉ vì dữ liệu đã vào bộ nhớ.

### 10.2. Gửi lại và thứ tự

Mất ACK sau khi đích commit có thể làm nguồn giao lại. Sổ sự kiện cần định danh ổn định; bảng trạng thái cần khóa thực thể và phiên bản/cursor có nghĩa. Mã attempt mới không phải sự kiện mới.

Bản xóa cần semantics chống dữ liệu cũ làm sống lại. Có thể cần tombstone hoặc thông tin phiên bản cao nhất theo thiết kế. Xóa hẳn dấu phiên bản rồi nhận một update cũ có thể tạo lại dòng ngoài ý muốn.

### 10.3. Không suy exactly once từ một thành phần

Checkpoint engine, log nguồn và commit bảng đích có phạm vi bảo đảm riêng. Gửi thông báo hay ghi nhiều bảng có thể ngoài phạm vi đó. Cần kiểm tra lỗi sau ghi trước xác nhận, đồng thời và cách tra trạng thái commit.

Một lệnh merge thành công chưa chứng minh nguồn được capture đầy đủ, đầu vào không xung đột hoặc mọi hệ downstream đã cùng phiên bản.

## 11. Điều kiện chọn phương pháp

| Câu hỏi | Hệ quả thiết kế |
|---|---|
| Cần mọi trạng thái trung gian hay chỉ trạng thái cuối? | Loại polling bảng hiện tại nếu không đủ lịch sử cần thiết |
| Nguồn cho giao diện/quyền log không? | Xác định khả thi trước khi thiết kế connector |
| Có được thay trigger/schema nguồn không? | Trigger cần phối hợp phát triển/vận hành nguồn |
| Hard delete phải phản ánh không? | Cần tín hiệu xóa hoặc snapshot đầy đủ với đối soát đúng |
| Tải và độ trễ cho phép là gì? | Đo query, đường ghi, giải mã và toàn pipeline |
| Lịch sử có thể đọc lại bao lâu? | Thiết kế cảnh báo và phục hồi trước giới hạn |
| Khối lượng ban đầu và tốc độ thay đổi là bao nhiêu? | Tách kế hoạch snapshot và vận hành thường kỳ |
| Những kiểu/DDL nào cần hỗ trợ? | Thử đúng engine/connector và phiên bản |
| Ai chịu trách nhiệm nguồn, connector và đích? | Có chủ sở hữu và quy trình sự cố rõ |

Nếu log không khả thi và query không giữ đủ lịch sử yêu cầu, đó là khoảng trống cần giải quyết với chủ nguồn hoặc người sở hữu sản phẩm. Không gọi polling là CDC đầy đủ chỉ để tránh nêu giới hạn.

## 12. Kiểm chứng và quan sát

### 12.1. Kịch bản dữ liệu

Thử insert, nhiều update liên tiếp, hard/soft delete, cập nhật khóa, rollback, transaction lớn, nhiều bảng, cùng timestamp, nguồn im lặng, schema đổi và thao tác mà nguồn có giới hạn. Chọn theo những gì kiến trúc thực sự hứa hỗ trợ.

Đối chiếu cả sự kiện và trạng thái theo grain. Count bằng nhau chưa chứng minh đủ: thiếu một khóa và thừa khóa khác có thể bù số lượng.

### 12.2. Kịch bản phục hồi

Thử lỗi trước lưu bền, sau đích commit trước ACK, snapshot bị gián đoạn, log/audit gần hết hạn và khởi động consumer với schema cũ/mới. Kiểm chứng dữ liệu, phiên bản và tổng sau phục hồi, không chỉ tiến trình chạy lại.

### 12.3. Metric đầu cuối

Theo dõi tiến độ nguồn, tuổi thay đổi chưa áp, throughput/byte, lỗi parse, giao lại, xung đột phiên bản, dung lượng giữ log/audit và chênh đối soát. Bổ sung tải ứng dụng nguồn: query latency, CPU/I/O hoặc metric phù hợp.

Nguồn không có thay đổi không tự là lỗi. Có thể cần heartbeat hoặc tín hiệu tiến độ được hỗ trợ để phân biệt im lặng hợp lệ với connector dừng. Timestamp lớn nhất của một dòng không tự chứng minh đã thu đủ mọi thay đổi trước đó.

## 13. Tích hợp với nền tảng và DataOps

Raw nên giữ định danh nguồn, thao tác, vị trí/phiên bản, schema và mốc nhận phù hợp retention. Dữ liệu nhạy cảm trong log/audit hoặc ảnh trước cũng cần quyền; không chỉ bảo vệ bảng phục vụ cuối.

Spark có thể chuẩn hóa và áp thay đổi vào bảng lakehouse/warehouse qua giao thức được hỗ trợ. Mô hình dbt downstream cần nhận biết update/xóa cho kỳ cũ, không chỉ append ngày hiện tại.

Bộ điều phối quản lý snapshot, backfill, kiểm tra và phụ thuộc. Dịch vụ capture dài hạn cần thêm quản lý tiến trình và tiến độ riêng; task “đang chạy” không thay toàn bộ khả năng quan sát.

DataOps giữ cấu hình connector, query hoặc trigger, schema, kiểm tra và runbook có phiên bản. Lineage nối nguồn với bảng và sản phẩm, còn metadata vị trí/snapshot giúp biết phạm vi phải tái xử lý khi có sự cố.

Đổi phương pháp capture cần kế hoạch chuyển giao và đối soát. Không chạy hai đường cùng ghi một bảng rồi cộng mọi thông điệp mà không có cơ chế nhận diện overlap.

## 14. Bài tập phân tích

### 14.1. Đề bài

Dùng chuỗi O1/O2/O3 ở phần 8. Xét các phương án độc lập:

- P: query toàn phần Q0 và Q1, có snapshot đầy đủ cùng phạm vi mỗi lần.
- Q: chỉ query các dòng hiện tại có updated_at mới; mọi update/insert đổi trường này, nhưng hard delete không có cờ.
- L: log capture giữ đủ bốn thao tác đã commit và metadata cần để áp đúng.
- T: trigger audit trong cùng giao dịch giữ đủ bốn thao tác; consumer đọc audit sau commit.

Hãy:

1. Nêu trạng thái và tổng amount cuối cùng.
2. Phương án nào có thể biết O1 từng là 120 từ chính dữ kiện nó capture?
3. Phương án nào có bằng chứng O2 bị xóa, với những điều kiện đã cho?
4. Nếu một thay đổi nguồn rollback, T có được để lại một audit chính thức trong cùng giao dịch không?
5. Nếu L/T gửi lại U1 sau U2, consumer phải giữ điều gì?
6. Vì sao không thể chọn một phương án tối ưu chỉ từ số lượng bốn thao tác?
7. Nêu ba bằng chứng cần có khi nghiệm thu snapshot-to-change handoff.

### 14.2. Phần tự đối chiếu

**Câu 1:** O1 amount 140 và O3 amount 50; O2 không còn trong trạng thái hiện tại. Có 2 đơn, tổng 190. Sổ thay đổi có bốn thao tác mới theo fixture, không phải bốn đơn mới.

**Câu 2:** L/T giữ U1 nên có thể biết 120 trong phạm vi mô tả. P chỉ có hai snapshot, Q chỉ thấy trạng thái ở lần đọc; chúng không tự tạo lại phiên bản 120 đã biến mất giữa hai lần.

**Câu 3:** L/T có D1 theo giả định capture. P có thể xác định O2 biến mất giữa hai snapshot đầy đủ với cùng phạm vi, nhưng không từ đó tái tạo mọi thao tác trung gian. Q không có tín hiệu hard delete nên chưa phản ánh xóa đầy đủ.

**Câu 4:** Audit cùng giao dịch phải rollback theo semantics đã nêu. Nếu trigger đã gọi một hệ ngoài, tác động ngoài đó không tự được rollback; đó là một giao thức khác cần thiết kế.

**Câu 5:** Không ghi lùi O1 về 120. Cần định danh sự kiện và thứ tự nguồn/phiên bản đủ để nhận diện gửi lại hoặc bản cũ. Thứ tự nhận ở consumer không tự là thứ tự nghiệp vụ.

**Câu 6:** Còn quyền, hỗ trợ engine, lịch sử, tốc độ thực, ảnh hưởng nguồn, loại delete/DDL, mục tiêu độ trễ và khả năng vận hành. Bốn thao tác chỉ giúp phân biệt thông tin được giữ, chưa đủ chọn sản phẩm/chi phí.

**Câu 7:** Ranh giới snapshot và vị trí thay đổi có bằng chứng; không thiếu/chồng sai khi insert/update/delete xảy ra trong lúc snapshot; trạng thái/tập khóa và phiên bản sau handoff khớp nguồn tại mốc được xác định. Thử cả gián đoạn và tiếp tục, với đúng giao thức nguồn/connector.

## 15. Câu hỏi tự kiểm tra

- Query một bảng audit có mọi phiên bản khác polling bảng trạng thái hiện tại như thế nào?
- Vì sao sequence audit hoặc ID tăng không tự bằng thứ tự commit?
- Log-based CDC có thể tạo tải hoặc chi phí nguồn ở những phần nào?
- Trigger cùng giao dịch hỗ trợ rollback nhưng tạo những phụ thuộc vận hành nào?
- Khi snapshot thiếu dữ liệu, vì sao suy mọi khóa vắng thành delete là nguy hiểm cho tính đúng?
- Mức bảo đảm nào cần được nêu trước khi dùng cụm từ đồng bộ đầy đủ hoặc exactly once?

Chọn CDC cần dựa trên thông tin thực sự quan sát được và nhu cầu sử dụng. Khi log, query và trigger được so theo lịch sử, xóa, commit, tải nguồn và phục hồi, Data Engineer có thể chọn cách capture phù hợp, nêu giới hạn rõ và giữ đường dữ liệu từ nguồn đến sản phẩm có thể kiểm chứng.