# Quản lý dữ liệu cách ly, ngoại lệ được chấp thuận và thời hạn xử lý

Phát hiện dữ liệu lỗi mới là bước đầu của quản lý chất lượng. Pipeline còn cần giữ lại bằng chứng, ngăn dữ liệu chưa đủ điều kiện đi vào sản phẩm dữ liệu, giao người xử lý và xác định khi nào được đưa dữ liệu trở lại.

Trong thực tế, một số lỗi chưa thể sửa ngay nhưng một bên sử dụng vẫn cần dữ liệu. Việc chấp nhận tạm thời phải có phạm vi và thời hạn rõ ràng. Nếu chỉ đổi kiểm tra từ lỗi sang cảnh báo, hoặc bỏ những dòng lỗi rồi công bố phần còn lại như dữ liệu đầy đủ, nhóm sẽ mất khả năng kiểm soát tác động.

Bài học trình bày cách quản lý ba đối tượng liên quan nhưng khác nhau:

- **Dữ liệu cách ly:** bản ghi, tệp, phân vùng hoặc phiên bản dữ liệu chưa được phép đi theo luồng sử dụng thông thường.
- **Ngoại lệ được chấp thuận:** quyết định cho phép một cách sử dụng xác định dù còn một vi phạm đã biết.
- **Thời hạn xử lý:** mốc phản hồi, khắc phục, kiểm tra và khôi phục dữ liệu, cùng cơ chế theo dõi quá hạn.

Các ví dụ là tình huống giáo dục tự tạo. Phần SQL minh họa theo PostgreSQL 16, chưa được thực thi. Mục tiêu là thiết kế quy trình có thể áp dụng cho kho dữ liệu, lakehouse và pipeline theo lô hoặc thời gian thực.

Sau bài học, bạn có thể thiết kế nơi lưu dữ liệu cách ly, xác định điều kiện chấp thuận và hết hạn ngoại lệ, theo dõi thời hạn mà không che mất tồn đọng, và tổ chức tái xử lý có kiểm tra và dấu vết.

## 1. Phân biệt kết quả kiểm tra, cách sử dụng và tiến độ sửa

Một bản ghi có thể đồng thời mang các thông tin sau:

~~~text
Kết quả quy tắc: vẫn FAIL
Quyền sử dụng: được dùng tạm trong dashboard vận hành A
Trạng thái khắc phục: đang chờ sửa nguồn
Ngoại lệ: E-17 còn hiệu lực
Hạn khắc phục: đã quá
~~~

Không có mâu thuẫn trong tổ hợp đó. Quyết định chấp nhận một rủi ro sử dụng không biến giá trị sai thành đúng và không tự chứng minh lỗi đã được sửa.

Nên quản lý ít nhất ba trục độc lập:

| Trục | Ví dụ trạng thái | Điều nó trả lời |
|---|---|---|
| Kết quả chất lượng | PASS, FAIL, NOT_EVALUATED, ERROR | Các quy tắc đã được kiểm tra và có kết quả gì? |
| Quyền đưa vào sản phẩm dữ liệu | HELD, RELEASED_STANDARD, RELEASED_WITH_EXCEPTION | Phiên bản này được phép dùng ở đâu? |
| Tiến độ xử lý | NEW, ACKNOWLEDGED, INVESTIGATING, READY_TO_REPROCESS, VERIFIED_CLOSED | Nhóm đã xử lý đến bước nào? |

Tên trạng thái có thể khác, nhưng cần tránh gộp tất cả thành một cột status chỉ có open/closed. Một ngoại lệ đã được duyệt có thể làm thay đổi quyền sử dụng, còn hồ sơ khắc phục vẫn mở.

### 1.1. Cách ly không đồng nghĩa với xóa dữ liệu

Cách ly là ngăn dữ liệu chưa đủ điều kiện tham gia một luồng sử dụng xác định, đồng thời giữ dữ liệu hoặc vị trí nguồn đủ để điều tra và xử lý lại.

Có thể thực hiện bằng:

- Bảng hoặc vùng lưu trữ riêng.
- Cờ trạng thái và các view phục vụ có điều kiện lọc bắt buộc.
- Giữ toàn bộ lô hoặc phiên bản ở trạng thái chưa công bố.
- Nhánh xử lý riêng cho bản ghi không thể phân tích kiểu.

Nếu dùng cờ trong cùng bảng, người dùng có quyền đọc bảng gốc vẫn có thể bỏ qua bộ lọc. Vì thế quyền truy cập và các đường đọc được hỗ trợ phải phù hợp với thiết kế; đặt tên cột is_quarantined không tự tạo ra sự ngăn cách.

Tài liệu Databricks minh họa mẫu gắn cờ dữ liệu và tách đường đọc cho bản ghi hợp lệ, không hợp lệ. Đây là một cách tổ chức luồng, không phải toàn bộ quy trình giao việc, phê duyệt và xử lý quá hạn. [Mẫu quarantine của Databricks](https://docs.databricks.com/aws/en/ldp/expectation-patterns#quarantine-invalid-records).

### 1.2. Ngoại lệ được chấp thuận không đồng nghĩa với tắt quy tắc

Một ngoại lệ quản lý tốt có nội dung cụ thể, chẳng hạn:

> Hai sự kiện đã xác định trong lô B15 được sử dụng trong dashboard vận hành A dù chưa ánh xạ trạng thái legacy. Quyết định có hiệu lực từ một thời điểm đến trước thời điểm hết hạn; các quy tắc khác vẫn phải đạt.

Nếu sửa quy tắc thành “bỏ qua mọi trạng thái legacy” cho toàn bộ dữ liệu, phạm vi đã mở rộng ngoài quyết định. Nếu tắt kiểm tra, nhóm còn mất khả năng biết lỗi có tăng thêm không.

Giữ nguyên bằng chứng FAIL, gắn ngoại lệ áp dụng và tách số liệu được chấp thuận khỏi số liệu đạt quy tắc thông thường.

### 1.3. Hạn khắc phục khác hạn ngoại lệ

Có ít nhất bốn loại thời điểm:

| Thời điểm | Ý nghĩa |
|---|---|
| Hạn xác nhận tiếp nhận | Người chịu trách nhiệm phải nhận xử lý và xác nhận phạm vi |
| Hạn khắc phục | Phải hoàn thành kết quả sửa theo định nghĩa đã thỏa thuận |
| Ngày xem xét lại ngoại lệ | Phải đánh giá điều kiện chấp thuận còn phù hợp hay không |
| Thời điểm hết hiệu lực ngoại lệ | Sau thời điểm đó không còn được dựa vào quyết định để sử dụng dữ liệu |

Một ngoại lệ hết hạn sau ba ngày không mặc nhiên cho phép kéo hạn sửa từ một ngày thành ba ngày. Nếu cần đổi hạn khắc phục, đó là một quyết định riêng, có lý do và dấu vết.

## 2. Chọn đơn vị cách ly theo tác động

Không phải lỗi nào cũng có thể tách một dòng rồi tiếp tục.

| Loại vấn đề | Đơn vị có thể cần giữ lại | Lý do |
|---|---|---|
| Một bản ghi thiếu trường không ảnh hưởng bản ghi khác | Bản ghi | Có thể xác định độc lập điều kiện không đạt |
| Một đơn có nhiều dòng hàng cần cân đối | Toàn bộ đơn hoặc nhóm dòng liên quan | Công bố một phần có thể làm sai tổng đơn |
| Trùng khóa | Nhóm khóa trùng và các kết quả bị nhân dòng | Chưa biết bản nào là đúng để giữ |
| Tệp không đọc được hoặc schema không nhận diện | Tệp/lô | Không biết đầy đủ số dòng bên trong |
| Thiếu nguồn hoặc phân vùng bắt buộc | Lô/phân vùng hoặc sản phẩm dữ liệu | Dòng đã nhận có thể đúng nhưng tập chưa đầy đủ |
| Sai đơn vị hoặc công thức áp dụng toàn lô | Phiên bản lô và các bảng phụ thuộc | Loại vài dòng không giải quyết sai lệch chung |
| Bất thường phân bố chưa rõ nguyên nhân | Phạm vi đang bị nghi ngờ | Cần phân tích trước khi quyết định cấp dòng |

Nếu sản phẩm dữ liệu cho phép công bố một phần, phải mô tả phần thiếu, phạm vi được dùng và cách bổ sung sau. Nếu báo cáo yêu cầu đối soát đủ toàn bộ lô, việc 90% dòng đạt không có nghĩa được công bố 90% đó thành báo cáo hoàn chỉnh.

Đối với dữ liệu chưa đọc được, giữ vị trí đối tượng gốc, phiên bản tệp và thông tin lỗi. Không tạo một bản ghi giả thay thế rồi tính nó như một dòng đã phân tích thành công.

## 3. Thiết kế dữ liệu và hồ sơ quản lý

Nên tách dữ liệu cần xử lý, kết quả quy tắc, hồ sơ công việc và quyết định ngoại lệ. Chúng có grain khác nhau.

### 3.1. Dữ liệu gốc và phiên bản ứng viên

Dữ liệu gốc cần có định danh đủ ổn định để tìm lại:

~~~text
source_system
source_object_version hoặc file_version
source_partition và offset nếu là sự kiện
source_event_id hoặc record_locator
ingestion_batch_id
ingested_at
original_payload_reference
~~~

Khóa nghiệp vụ như order_id chưa chắc đủ: một đơn có nhiều sự kiện cập nhật và có thể được nhận lại. Cần phân biệt định danh bản ghi nguồn với khóa thực thể đích.

Bản sửa hoặc bản làm giàu nên là phiên bản ứng viên mới có liên kết với bản gốc và căn cứ sửa. Không ghi đè giá trị gốc rồi chỉ lưu nội dung sau sửa; nếu không, khó giải thích vì sao một quy tắc từng thất bại.

### 3.2. Kết quả và vi phạm quy tắc

Một bản ghi có thể vi phạm nhiều quy tắc. Bảng kết quả nên có grain như:

~~~text
một lần đánh giá
× một định danh bản ghi hoặc phạm vi
× một quy tắc và phiên bản quy tắc
~~~

Thông tin hữu ích:

- rule_id, rule_version và rule_suite_version.
- Kết quả PASS, FAIL, NOT_EVALUATED hoặc ERROR.
- Giá trị quan sát, giá trị kỳ vọng khi có thể xác định.
- Lý do không đánh giá hoặc lỗi thực thi.
- Phiên bản dữ liệu và phiên bản danh mục tham chiếu.
- Mã lần chạy, thời điểm kiểm tra và vị trí bằng chứng.

Không dùng số dòng trong bảng vi phạm làm số bản ghi lỗi nếu một bản ghi có nhiều lỗi. Cần COUNT DISTINCT theo định danh bản ghi hoặc một phép hợp tập tương đương.

### 3.3. Hồ sơ khắc phục

Hồ sơ công việc có thể quản lý một bản ghi, một nhóm khóa hoặc cả sự cố nguồn. Tối thiểu cần:

| Nhóm thông tin | Các trường ví dụ |
|---|---|
| Định danh | case_id, incident_id, tập dữ liệu, phạm vi bị ảnh hưởng |
| Thời gian | first_detected_at, acknowledged_at, due_at, resolved_at |
| Trách nhiệm | owner, nhóm nguồn, đầu mối sử dụng dữ liệu |
| Tác động | sản phẩm phụ thuộc, mức ưu tiên, khả năng công bố một phần |
| Tiến độ | trạng thái, hành động tiếp theo, blocked_reason, next_review_at |
| Sửa và kiểm chứng | phiên bản ứng viên, mã lần kiểm tra lại, mã công bố |
| Đóng hồ sơ | căn cứ đóng, người xác nhận, thời điểm và kết quả downstream |

Một sự cố nguồn có thể liên kết hàng nghìn bản ghi cách ly. Giữ quan hệ này để xử lý nguyên nhân chung, đồng thời vẫn truy được trạng thái từng bản ghi.

### 3.4. Sổ quyết định ngoại lệ

Một quyết định cần ít nhất:

~~~text
exception_id
lý do và tác động đã biết
dataset, dataset_version, batch hoặc partition
danh sách bản ghi hoặc điều kiện phạm vi có phiên bản
rule_id và rule_version được chấp thuận
consumer và purpose được phép
người đề nghị, người chấp thuận, vai trò có thẩm quyền
approved_at
valid_from
expires_at
giới hạn số lượng, giá trị hoặc điều kiện kèm theo
ngày xem xét lại
kế hoạch khắc phục và owner
revoked_at nếu bị thu hồi
liên kết bằng chứng và lịch sử thay đổi
~~~

Hồ sơ chấp thuận không nên là một câu “đồng ý xử lý sau” trong log tác vụ. Hệ thống cần áp dụng được phạm vi và thời gian đó khi quyết định công bố.

## 4. Một tình huống xuyên suốt

Các mốc sau đều theo **UTC**. Đây là dữ liệu học tập tự tạo; không có dữ liệu thực hành bên ngoài cần đọc thêm.

### 4.1. Phát hiện và định tuyến ban đầu

Lô B15 của ngày 2024-01-15 có 100 bản ghi sự kiện riêng biệt, đủ 100 định danh theo bản kiểm soát nguồn. Không có trùng sự kiện. Một sự kiện tương ứng một đơn trong tình huống đơn giản này.

Lần kiểm tra kết thúc lúc **2024-01-15 09:00 UTC**:

- 90 bản ghi đạt toàn bộ quy tắc bắt buộc.
- 10 bản ghi không đạt, được định danh Q01 đến Q10.
- Cả 10 bản ghi và bằng chứng được giữ lại; các bản gốc không bị sửa.

| Bản ghi | Quy tắc không đạt | Hướng điều tra ban đầu |
|---|---|---|
| Q01, Q02 | customer_reference | Danh mục khách hàng có thể đến muộn |
| Q03, Q04 | customer_required | Nguồn thiếu mã khách |
| Q05, Q06 | quantity_positive | Số lượng không dương |
| Q07, Q08 | status_allowed | Trạng thái legacy chưa được ánh xạ |
| Q09 | amount_arithmetic | Thành tiền khác công thức hợp đồng |
| Q10 | amount_required và currency_required | Thiếu số tiền và đồng tiền |

Có 10 bản ghi lỗi nhưng **11 vi phạm quy tắc**, vì Q10 vi phạm hai quy tắc. Các kết quả khác đã được đánh giá đầy đủ trong lần chạy này. Với Q10, phép đối chiếu công thức tiền chưa được đánh giá do thiếu toán hạng; không coi kết quả đó là PASS.

Giả sử dashboard vận hành A được phép công bố phần đạt cùng thông tin độ phủ; báo cáo tài chính yêu cầu toàn bộ dữ liệu đạt hợp đồng và chưa được phép dùng ngoại lệ này. Đây là chính sách của tình huống, không phải mặc định của mọi hệ thống.

Ngay sau phát hiện:

~~~text
Đầu vào đã nhận:                100
Đạt quy tắc thông thường:        90
Được dùng nhờ ngoại lệ:           0
Đang giữ khỏi dashboard A:       10
Hồ sơ khắc phục còn mở:          10
~~~

Dashboard A nếu công bố 90 bản ghi phải ghi rõ chỉ bao phủ 90/100 bản ghi nguồn. Báo cáo tài chính chưa đủ điều kiện công bố theo chính sách đã nêu. Không thể báo lô “đạt 100%” bằng cách lấy 90 dòng còn lại làm mẫu số mới.

### 4.2. Các mốc thời hạn

Chính sách minh họa dùng **giờ thực trôi qua**, không dùng giờ làm việc:

| Mốc | Quy định cho 10 hồ sơ |
|---|---|
| Phát hiện đầu tiên | 2024-01-15 09:00 UTC |
| Xác nhận tiếp nhận | Trong 1 giờ, hạn 2024-01-15 10:00 UTC |
| Hoàn tất khắc phục | Trong 24 giờ, hạn 2024-01-16 09:00 UTC |
| Định nghĩa hoàn tất | Đã sửa hoặc xử lý đúng căn cứ, kiểm tra lại đạt, công bố và xác minh tác động trong phạm vi cam kết |

Cả 10 hồ sơ được owner xác nhận lúc 09:30 UTC ngày 15. Như vậy thời gian xác nhận là 30 phút và đều đúng hạn phản hồi.

Hạn khắc phục không dừng khi chờ nguồn hoặc xin ngoại lệ trong chính sách này. Nếu một tổ chức chọn cho phép tạm dừng, phải định nghĩa điều kiện và lưu đầy đủ khoảng dừng; không tự loại thời gian chờ khỏi báo cáo.

### 4.3. Một ngoại lệ được chấp thuận

Lúc **2024-01-15 12:00 UTC**, vai trò có thẩm quyền chấp thuận E-17:

| Thuộc tính | Giá trị |
|---|---|
| Dữ liệu | Lô B15, phiên bản ứng viên v1 |
| Bản ghi | Chỉ Q07 và Q08 |
| Quy tắc | Chỉ status_allowed, phiên bản 1 |
| Đối tượng sử dụng | Dashboard vận hành A |
| Mục đích | Theo dõi vận hành nội bộ theo cách diễn giải legacy đã được mô tả |
| Thời gian | Từ 2024-01-15 12:00 đến trước 2024-01-17 00:00 UTC |
| Giới hạn | Tối đa 2 bản ghi trong phạm vi đã liệt kê |
| Điều kiện | Các kiểm tra bắt buộc khác vẫn đủ kết quả và đạt |
| Theo dõi | Gắn cờ ngoại lệ, hiển thị phần được dùng có điều kiện |
| Khắc phục | Vẫn phải hoàn tất trước 2024-01-16 09:00 UTC |

Sau khi quyết định được áp dụng đúng phạm vi, dashboard A có thể dùng 90 bản ghi đạt và 2 bản ghi có ngoại lệ. Tám bản ghi khác tiếp tục bị giữ.

~~~text
Đạt quy tắc thông thường:        90
Dùng nhờ ngoại lệ E-17:           2
Đang giữ khỏi dashboard A:        8
Hồ sơ khắc phục còn mở:          10
~~~

Q07 và Q08 vẫn có kết quả FAIL đối với status_allowed. Chưa hồ sơ nào được đóng chỉ nhờ E-17. Báo cáo tài chính không được dùng E-17 làm căn cứ, vì consumer và purpose không thuộc phạm vi chấp thuận.

### 4.4. Kiểm tra tại 2024-01-16 10:00 UTC

Đến thời điểm này:

| Bản ghi | Kết quả xử lý |
|---|---|
| Q01, Q02 | Đã xác nhận danh mục mới đúng thời điểm nghiệp vụ; kiểm tra lại đạt và công bố lúc ngày 15, 15:00 UTC |
| Q03, Q04 | Có bản sửa từ nguồn; kiểm tra lại đạt, công bố và xác minh lúc ngày 16, 08:00 UTC |
| Q05, Q06 | Chưa có căn cứ sửa số lượng; tiếp tục giữ |
| Q07, Q08 | E-17 còn hiệu lực; chưa ánh xạ xong trạng thái |
| Q09 | Lần kiểm tra lại vẫn không đạt công thức; tiếp tục giữ |
| Q10 | Bản ứng viên sửa đã kiểm tra đạt lúc ngày 16, 08:50 UTC nhưng chưa công bố và xác minh |

Theo định nghĩa hoàn tất của tình huống, Q10 chưa được đóng. Sửa xong trong một bảng tạm không chứng minh sản phẩm dữ liệu đã được khôi phục.

Phân loại hiện tại cho dashboard A:

~~~text
Đạt và đã được công bố theo quy tắc thường:    94
Được công bố với ngoại lệ đang hiệu lực:        2
Chưa được công bố:                             4
Tổng bản ghi nguồn:                           100

Hồ sơ khắc phục đã đóng:                       4
Hồ sơ khắc phục còn mở:                        6
Trong số còn mở, đã quá hạn khắc phục:         6
~~~

Q05, Q06, Q07, Q08, Q09 và Q10 đều quá hạn một giờ. E-17 không làm Q07 và Q08 trở thành đúng hạn. Bốn hồ sơ đã hoàn tất đều đóng trước hạn; tỷ lệ hoàn tất đúng hạn của nhóm 10 hồ sơ đến hạn là **4/10 = 40%**.

Các bản gốc của 10 bản ghi từng bị cách ly vẫn có thể còn trong vùng bằng chứng. Số đối tượng vật lý được lưu không phải số bản ghi hiện còn bị giữ khỏi dashboard A; cần đặt tên chỉ số rõ ràng.

### 4.5. Khi E-17 hết hiệu lực

Giả sử không có thay đổi xử lý thêm trước **2024-01-17 00:00 UTC**:

- Q07 và Q08 không còn đủ điều kiện dùng nhờ E-17.
- Phiên bản phục vụ mới của dashboard A phải loại hai bản ghi đó khỏi đường dùng có điều kiện, hoặc dừng theo chính sách sản phẩm.
- Các phiên bản phục vụ cũ có hai bản ghi cần được đánh dấu và xử lý theo khả năng truy cập, lưu cache và cam kết sử dụng của sản phẩm.
- Hồ sơ vi phạm, lịch sử chấp thuận và các lần sử dụng trước đây vẫn được giữ theo chính sách lưu trữ.

Phân loại mới là 94 bản ghi theo quy tắc thường và 6 bản ghi chưa được phép công bố cho dashboard A. Không tự gia hạn E-17 vì nhóm chưa sửa xong.

Một quyết định mới nếu có phải có thẩm quyền, phạm vi và mốc hiệu lực riêng. Nó không được xóa lịch sử đã quá hạn hoặc làm các lần sử dụng ngoài khoảng hiệu lực biến thành hợp lệ.

## 5. Kiểm tra điều kiện áp dụng ngoại lệ

### 5.1. Phải khớp cả phạm vi, thời gian và cách dùng

Một ngoại lệ chỉ áp dụng nếu đồng thời thỏa các điều kiện liên quan:

1. Quyết định đã được chấp thuận bởi vai trò được phân quyền.
2. Chưa bị thu hồi và đang trong khoảng hiệu lực.
3. Đúng tập dữ liệu, phiên bản hoặc phạm vi lô.
4. Đúng bản ghi hoặc điều kiện lựa chọn có thể tái hiện.
5. Đúng quy tắc và phiên bản quy tắc.
6. Đúng consumer và mục đích sử dụng.
7. Không vượt giới hạn số lượng, giá trị hoặc điều kiện khác.
8. Các kiểm tra bắt buộc còn lại đã có kết quả phù hợp.

Ví dụ, E-17 không bao phủ Q09. Nó cũng không bao phủ một bản ghi Q11 mới có cùng trạng thái legacy. Nếu Q07 phát sinh thêm lỗi thiếu số tiền, E-17 không làm lỗi đó được chấp thuận.

Với một bản ghi có nhiều lỗi, phải xác định **từng vi phạm còn tồn tại** có được bao phủ hay không. Chỉ một lỗi có ngoại lệ không đủ để cho bản ghi đi qua.

### 5.2. Khoảng thời gian nên có biên rõ ràng

Có thể dùng khoảng nửa mở:

~~~text
valid_from <= thời điểm áp dụng < expires_at
~~~

Tại đúng expires_at, quyết định không còn hiệu lực. Định nghĩa này giúp tránh mơ hồ “hết hạn trong ngày” và tránh một thời điểm cùng thuộc hai khoảng liền nhau.

Cần phân biệt thời gian phát sinh dữ liệu với thời gian sử dụng hoặc công bố. Một bản ghi có event_time trước ngày hết hạn không có nghĩa mọi lần công bố sau đó đều được phép. Chính sách phải nói ngoại lệ kiểm soát mốc nào; trong ví dụ, nó kiểm soát quyền dùng trong sản phẩm phục vụ.

Không chỉ kiểm tra expires_at lúc nạp dữ liệu rồi bỏ qua các lần đọc sau. Với bảng phục vụ vật lý, cache hoặc file xuất, cần cơ chế thu hồi, làm mới hoặc ngừng phục vụ khi hết hạn theo cam kết sản phẩm.

### 5.3. Không suy ngoại lệ từ mức độ cảnh báo của công cụ

Một data test trả WARN chỉ biểu diễn cấu hình và kết quả của phép kiểm tra. Nó không cung cấp đầy đủ bằng chứng có người chấp thuận một phạm vi sử dụng.

dbt cho phép cấu hình severity, error_if và warn_if để quyết định kết quả test theo số lỗi; cấu hình cảnh báo cũng có thể bị nâng thành lỗi theo tùy chọn chạy. Các cấu hình đó cần được hiểu trong phiên bản và cách điều phối của dự án. [Cấu hình severity của dbt](https://docs.getdbt.com/reference/resource-configs/severity).

Đừng đổi severity thành warn như một cách thay sổ ngoại lệ. Nếu có chấp thuận, giữ mã quyết định, phạm vi và thời hạn; nếu chỉ đang quan sát một quy tắc mới, mô tả rõ đó là giai đoạn theo dõi chứ chưa phải quy tắc đã bị vi phạm rồi được miễn.

### 5.4. Ngoại lệ không phù hợp với mọi vấn đề

Một tổ chức cần xác định quy tắc nào được phép chấp thuận có điều kiện và vai trò nào quyết định. Kỹ sư không tự cho phép sử dụng nếu không có thẩm quyền trong quy trình.

Nếu lỗi làm dữ liệu không thể diễn giải hoặc không xác định được phạm vi tác động, việc giới hạn ngoại lệ trở nên khó chứng minh. Có thể cần giữ toàn bộ lô hoặc dừng sản phẩm đến khi có đủ bằng chứng, thay vì chấp nhận theo một tỷ lệ lỗi tổng quát.

## 6. Quản lý thời hạn và tồn đọng

### 6.1. Thỏa thuận cách tính trước khi đo

Một thời hạn cần nói rõ:

- Đồng hồ bắt đầu từ phát hiện, tiếp nhận hay xác nhận tác động.
- Tính theo thời gian thực hay lịch làm việc, với múi giờ và lịch nào.
- Điều kiện được tạm dừng, nếu có; ai được ghi nhận khoảng dừng.
- Hoàn tất nghĩa là có bản sửa, kiểm tra lại đạt hay sản phẩm đã phục hồi.
- Trường hợp mở lại dùng mốc nào và giữ lịch sử ra sao.
- Cách xử lý hồ sơ đổi owner hoặc đổi mức ưu tiên.

Trong tình huống của bài, đồng hồ bắt đầu từ lần phát hiện đầu tiên. Retry và chạy lại kiểm tra không đặt lại mốc này. Đổi owner cũng không làm mất thời gian đã trôi qua.

Nếu theo lịch làm việc, cần lịch có phiên bản cho ngày nghỉ và ca làm; không đơn giản lấy now trừ detected_at rồi gọi đó là giờ làm việc.

### 6.2. Các phép đo cơ bản

Với thời gian thực và không có khoảng dừng:

~~~text
Tuổi hồ sơ đang mở = thời điểm quan sát - first_detected_at

Thời gian xác nhận = acknowledged_at - first_detected_at

Thời gian khắc phục hồ sơ đã đóng
= resolved_at - first_detected_at

Độ quá hạn của hồ sơ đang mở
= max(0, thời điểm quan sát - due_at)
~~~

Hồ sơ đóng được coi là đúng hạn nếu resolved_at <= due_at. Hồ sơ đang mở được coi là quá hạn khi thời điểm quan sát > due_at trong chính sách này. Các hệ thống có thể chọn quy ước biên khác, nhưng phải nhất quán trong logic và báo cáo.

Ngày xem xét lại ngoại lệ không làm thay đổi các công thức. Nếu một hạn được điều chỉnh hợp lệ, lưu cả hạn gốc, hạn mới, lý do và người chấp thuận; có thể cần báo cáo theo cả hai để thấy tác động của việc gia hạn.

### 6.3. SQL tính kết quả theo nhóm hồ sơ đã đến hạn

Đoạn SQL sau chỉ dựng 10 hồ sơ của tình huống trong CTE, không sửa dữ liệu. Thời điểm quan sát được cố định để kết quả có thể tự đối chiếu.

~~~sql
WITH params AS (
    SELECT TIMESTAMPTZ '2024-01-16 10:00:00+00'
        AS observed_at
),
case_data(record_id, resolved_at) AS (
    VALUES
        ('Q01', TIMESTAMPTZ '2024-01-15 15:00:00+00'),
        ('Q02', TIMESTAMPTZ '2024-01-15 15:00:00+00'),
        ('Q03', TIMESTAMPTZ '2024-01-16 08:00:00+00'),
        ('Q04', TIMESTAMPTZ '2024-01-16 08:00:00+00'),
        ('Q05', NULL::timestamptz),
        ('Q06', NULL::timestamptz),
        ('Q07', NULL::timestamptz),
        ('Q08', NULL::timestamptz),
        ('Q09', NULL::timestamptz),
        ('Q10', NULL::timestamptz)
),
cases AS (
    SELECT
        record_id,
        TIMESTAMPTZ '2024-01-15 09:00:00+00'
            AS first_detected_at,
        TIMESTAMPTZ '2024-01-15 09:30:00+00'
            AS acknowledged_at,
        TIMESTAMPTZ '2024-01-15 10:00:00+00'
            AS acknowledgement_due_at,
        TIMESTAMPTZ '2024-01-16 09:00:00+00'
            AS due_at,
        resolved_at
    FROM case_data
)
SELECT
    COUNT(*) AS due_cases,
    COUNT(*) FILTER (
        WHERE acknowledged_at <= acknowledgement_due_at
    ) AS acknowledged_on_time,
    COUNT(*) FILTER (
        WHERE resolved_at IS NOT NULL
          AND resolved_at <= due_at
    ) AS resolved_on_time,
    COUNT(*) FILTER (
        WHERE resolved_at IS NOT NULL
          AND resolved_at > due_at
          AND resolved_at <= p.observed_at
    ) AS resolved_late,
    COUNT(*) FILTER (
        WHERE resolved_at IS NULL
           OR resolved_at > p.observed_at
    ) AS open_overdue,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE resolved_at IS NOT NULL
              AND resolved_at <= due_at
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS on_time_resolution_pct
FROM cases
CROSS JOIN params AS p
WHERE due_at < p.observed_at;
~~~

Kết quả dự kiến:

| Chỉ số | Kết quả |
|---|---:|
| due_cases | 10 |
| acknowledged_on_time | 10 |
| resolved_on_time | 4 |
| resolved_late | 0 |
| open_overdue | 6 |
| on_time_resolution_pct | 40,00% |

Trong truy vấn, mẫu số là toàn bộ hồ sơ của nhóm đã đến hạn tại thời điểm quan sát. Nếu chỉ lấy bốn hồ sơ đã đóng làm mẫu số, sẽ nhận 4/4 = 100% và bỏ qua sáu hồ sơ quá hạn đang mở.

Dữ liệu CTE bảo đảm các mốc theo tình huống. Một hệ thống thực cần kiểm tra tính hợp lệ của timestamp và lịch sử thay đổi; không chỉ dựa vào phép đếm nếu acknowledged_at có thể được nhập sai hoặc sửa lại không có dấu vết.

Với báo cáo lịch sử tại một thời điểm trước hiện tại, cần tái dựng trạng thái và hạn có hiệu lực lúc đó. Chỉ nhìn cột current_status hôm nay có thể làm mất thông tin hồ sơ từng quá hạn hoặc từng được mở lại.

### 6.4. Theo dõi tuổi tồn đọng, không chỉ trung bình

Nên đọc cùng nhau:

| Chỉ số | Mục đích |
|---|---|
| Số hồ sơ mở và số bản ghi bị ảnh hưởng | Phân biệt lượng công việc với lượng dữ liệu |
| Tuổi lớn nhất và các nhóm tuổi | Nhìn thấy hồ sơ lâu ngày bị bỏ quên |
| Số quá hạn theo owner, nguồn và mức ưu tiên | Định vị nơi cần xử lý |
| Tốc độ phát sinh và tốc độ đóng | Biết tồn đọng đang tăng hay giảm |
| Số ngoại lệ còn hiệu lực và sắp hết hạn | Chủ động sửa hoặc ngừng dùng đúng lúc |
| Số hồ sơ mở lại | Phát hiện sửa chưa dứt điểm hoặc kiểm chứng thiếu |
| Tỷ lệ đúng hạn theo nhóm đã đến hạn | Đánh giá cam kết xử lý |

Trung bình thời gian của các hồ sơ đã đóng không thể hiện tuổi của những hồ sơ chưa bao giờ đóng. Cũng không nên gộp tất cả mức ưu tiên thành một số để che tình trạng chậm ở dữ liệu trọng yếu.

Tách lịch sử “đã từng quá hạn” khỏi trạng thái hiện tại. Một hồ sơ đóng muộn không còn nằm trong backlog mở, nhưng vẫn là một lần không đạt hạn đã cam kết.

### 6.5. Nhắc việc, chuyển cấp và điều chỉnh hợp lệ

Một lịch theo dõi có thể gồm:

1. Khi phát hiện: giao owner và thông tin phạm vi.
2. Trước hạn: nhắc việc nếu chưa có hành động hoặc bằng chứng đủ.
3. Tại hoặc sau hạn theo quy ước: ghi quá hạn và chuyển cấp tới đầu mối được quy định.
4. Trước khi ngoại lệ hết hiệu lực: yêu cầu xác nhận kế hoạch sửa, ngừng dùng hoặc quyết định mới.
5. Sau hết hạn: kiểm tra việc ngừng quyền sử dụng đã được áp dụng thực tế.

Đây là thiết kế quy trình, không phải các mốc giờ chung cho mọi nhóm. Tần suất nhắc nên phù hợp tác động và lượng công việc.

Tắt thông báo lặp không có nghĩa tạm dừng đồng hồ. Ghi blocked_reason = waiting_for_source cũng không tự chuyển hồ sơ sang đúng hạn.

Nếu cần đổi hạn, người có thẩm quyền phải đánh giá tác động và ghi quyết định cụ thể. Không sửa due_at để dashboard hết màu đỏ mà bỏ lịch sử cũ.

## 7. Khắc phục và tái xử lý có kiểm chứng

### 7.1. Vòng đời tối thiểu

~~~mermaid
flowchart TD
    A["Phát hiện và lưu bằng chứng"] --> B["Giữ khỏi luồng sử dụng thông thường"]
    B --> C["Giao owner và hạn"]
    C --> D["Điều tra nguyên nhân"]
    D --> E["Tạo phiên bản ứng viên hoặc thay đổi có căn cứ"]
    E --> F["Kiểm tra lại bộ quy tắc liên quan"]
    F -->|Chưa đạt| D
    F -->|Đạt| G["Công bố đúng phiên bản"]
    G --> H["Đối soát và xác minh sản phẩm phụ thuộc"]
    H --> I["Đóng hồ sơ với bằng chứng"]
    C --> J["Xem xét ngoại lệ có phạm vi"]
    J --> K["Cho phép dùng có điều kiện nếu được chấp thuận"]
    K --> D
~~~

Nhánh ngoại lệ không đi thẳng tới đóng hồ sơ. Nó thay đổi quyền sử dụng trong thời gian cần thiết; hoạt động sửa vẫn tiếp tục.

### 7.2. Sửa đúng trường hoặc đúng quy tắc

Có nhiều cách làm một kiểm tra chuyển từ FAIL sang PASS, nhưng không phải cách nào cũng đúng:

- Cập nhật dữ liệu từ nguồn có căn cứ.
- Sửa phép biến đổi gây sai.
- Dùng đúng phiên bản danh mục tham chiếu theo thời điểm nghiệp vụ.
- Sửa quy tắc nếu quy tắc cũ diễn đạt sai hợp đồng, với phiên bản mới và phê duyệt thích hợp.

Không tự điền số lượng 1, số tiền 0 hoặc một mã khách chung chỉ để vượt kiểm tra. Nếu không biết giá trị đúng, cần giữ trạng thái chưa đủ dữ liệu.

Với Q01 và Q02, danh mục mới phải được xác nhận có hiệu lực phù hợp với thời điểm của đơn. Chỉ tìm thấy mã khách trong danh mục hiện tại chưa chắc đủ cho một mô hình yêu cầu tham chiếu theo thời điểm phát sinh.

Nếu quy tắc sai, giữ lịch sử kết quả theo quy tắc cũ cùng lý do thay đổi. Việc cập nhật hợp đồng không xóa bằng chứng dữ liệu đã được sử dụng thế nào trước đó.

### 7.3. Kiểm tra lại đúng tập và đúng phiên bản

Một bản sửa cần được kiểm tra trên:

- Quy tắc từng thất bại.
- Các trường hoặc quy tắc có thể bị ảnh hưởng bởi sửa đổi.
- Tính duy nhất và tham chiếu khi đưa trở lại đích.
- Độ đầy đủ và đối soát ở phạm vi lô hoặc sản phẩm khi có liên quan.
- Điều kiện công bố và các ngoại lệ còn áp dụng.

Ví dụ Q10 được bổ sung số tiền và currency không chỉ cần hết NULL; số tiền còn phải hợp lệ, đúng công thức và đúng đơn vị. Sửa mã khách có thể làm phát sinh vấn đề tham chiếu mới.

Lưu evaluation_id của lần kiểm tra lại và data_version của bản ứng viên. Nếu payload được sửa sau lần kiểm tra đó, kết quả không còn chứng minh phiên bản mới đủ điều kiện; phải đánh giá lại theo phạm vi thay đổi.

### 7.4. Chạy lại phải tránh tạo thêm dữ liệu

Tái xử lý thường gặp trường hợp tác vụ đã ghi đích nhưng mất phản hồi. Khi retry, hệ thống không thể suy ra “lần trước thất bại hoàn toàn” chỉ từ trạng thái của tác vụ.

Cần thiết kế thao tác lặp lại không tạo thêm tác động ngoài mong muốn:

1. Dùng định danh nguồn và khóa đích phù hợp với grain.
2. Ghi mã tái xử lý, phiên bản ứng viên và tập đích.
3. Kiểm tra trạng thái đã công bố thay vì chỉ trạng thái worker.
4. Dùng cơ chế ghi có ràng buộc hoặc giao thức công bố phù hợp.
5. Đối soát số lượng, khóa và giá trị sau ghi.
6. Chỉ đóng hồ sơ khi kết quả đích đã được xác minh.

Trong PostgreSQL 16, ON CONFLICT có thể giải quyết xung đột trên ràng buộc duy nhất và cung cấp kết quả insert/update nguyên tử cho từng thao tác tương ứng. Điều này không tự tạo ra tính lặp lại an toàn nếu khóa sai, phép cập nhật cộng dồn hoặc phiên bản cũ có thể ghi đè phiên bản mới. [PostgreSQL 16 — INSERT](https://www.postgresql.org/docs/16/sql-insert.html).

Ví dụ, cập nhật amount = amount + incoming_amount không phù hợp cho retry một snapshot đơn hàng, vì lần chạy lại có thể cộng tiền thêm lần nữa. Cách ghi cần thể hiện đúng ý nghĩa snapshot hay sự kiện, cùng quy tắc thứ tự phiên bản.

Với dữ liệu cách ly thiếu khóa nghiệp vụ, sử dụng định danh tiếp nhận ổn định để theo dõi, rồi xác định khóa đích khi có căn cứ. Không dùng UUID mới cho mỗi lần retry làm bằng chứng đây là một bản ghi mới của nguồn.

### 7.5. Tính nguyên tử và nhiều hệ lưu trữ

Nếu payload, kết quả kiểm tra, quyết định và bảng đích ở những hệ khác nhau, thường không có một giao dịch duy nhất bao phủ toàn bộ.

Cần một giao thức có thể phục hồi, chẳng hạn:

~~~text
1. Ghi ứng viên có phiên bản.
2. Lưu kết quả kiểm tra của đúng phiên bản.
3. Ghi quyết định công bố và mã thao tác ổn định.
4. Thực hiện ghi đích theo cơ chế chống tác động lặp.
5. Xác minh đích và ghi nhận hoàn tất.
6. Công việc phục hồi tìm các thao tác chưa hoàn tất để tiếp tục
   hoặc đánh giá lại, không suy diễn thành công.
~~~

Nếu bước ghi đích hoàn tất nhưng cập nhật hồ sơ chưa xong, lần phục hồi phải phát hiện trạng thái đích và hoàn thiện bằng chứng, không chèn lại tùy ý. Nếu ứng viên chưa công bố, không đóng hồ sơ chỉ vì bước kiểm tra đã thành công.

Việc chọn khóa, kiểm soát đồng thời, thứ tự phiên bản và cơ chế công bố phụ thuộc hệ lưu trữ. Một lệnh MERGE hoặc một cột published = true đơn lẻ không chứng minh toàn bộ quy trình đã an toàn với retry.

## 8. Logic quyết định quyền công bố

### 8.1. Xét đầy đủ các vi phạm còn tồn tại

Có thể diễn đạt logic theo giả mã sau. Nó mô tả cách phân loại, không thay thế hệ thống phân quyền và thực thi công bố.

~~~text
classify(candidate_version, consumer, purpose, as_of):

    assessment = load_assessment_of(candidate_version)

    if assessment không tồn tại:
        return HELD_WITH_UNKNOWN_ASSESSMENT

    if assessment chưa đánh giá đủ các kiểm tra bắt buộc
       hoặc có lỗi thực thi
       hoặc có kiểm tra bắt buộc chưa thể đánh giá:
        return HELD_PENDING_VALIDATION

    failures = các vi phạm còn tồn tại của assessment

    if failures rỗng:
        return ELIGIBLE_FOR_STANDARD_RELEASE

    for mỗi failure trong failures:
        decisions = tìm quyết định chấp thuận thỏa đồng thời:
            đúng dataset và phiên bản/phạm vi dữ liệu
            đúng bản ghi hoặc nhóm
            đúng rule_id và rule_version
            đúng consumer và purpose
            đúng vai trò và trạng thái phê duyệt
            valid_from <= as_of < expires_at
            chưa bị thu hồi tại as_of
            các giới hạn và điều kiện khác còn thỏa

        if không có quyết định bao phủ failure:
            return HELD_WITH_UNCOVERED_FAILURE

    return ELIGIBLE_FOR_RELEASE_WITH_EXCEPTION
~~~

Kết quả ELIGIBLE chỉ nói đủ điều kiện cho bước công bố theo chính sách đó. Cần thực hiện và xác minh bước ghi đích trước khi ghi RELEASED.

Hệ thống còn cần kiểm tra điều kiện ở cấp lô hoặc sản phẩm. Một bản ghi đủ điều kiện riêng lẻ không cho phép công bố một báo cáo yêu cầu đủ toàn lô nếu bản ghi khác còn thiếu.

### 8.2. Phạm vi được chấp thuận phải bất biến hoặc có phiên bản

Danh sách bản ghi cụ thể dễ kiểm tra và tái hiện. Nếu dùng điều kiện như “mọi bản ghi nguồn S có trạng thái legacy”, điều kiện đó có thể chọn thêm dữ liệu trong tương lai.

Để tránh mở rộng ngầm:

- Gắn phạm vi với batch, partition hoặc snapshot đã chốt.
- Lưu phiên bản điều kiện lựa chọn.
- Lưu tập định danh đã được đánh giá khi cần.
- Kiểm tra giới hạn số lượng hoặc mức ảnh hưởng theo toàn phạm vi.
- Đánh giá lại khi payload, rule hoặc consumer thay đổi.

Một ngoại lệ có giới hạn 2 bản ghi không được kiểm tra bằng cách cho mỗi tác vụ độc lập thấy “tôi chỉ có 1 bản ghi”. Nếu nhiều tác vụ cùng dùng giới hạn, hệ thống phải quản lý mức sử dụng tổng và kiểm soát đồng thời.

### 8.3. Khi nhiều ngoại lệ chồng lấn

Có thể có nhiều quyết định bao phủ cùng một vi phạm hoặc nhiều vi phạm của một bản ghi. Cần xác định:

- Quyết định nào đang làm căn cứ cho lần công bố.
- Có yêu cầu phải thỏa đồng thời các điều kiện bổ sung hay không.
- Việc thu hồi một quyết định ảnh hưởng những dữ liệu phục vụ nào.
- Các giới hạn sử dụng được tính thế nào khi phạm vi giao nhau.

Không cộng số bản ghi của từng ngoại lệ để tính số bản ghi được dùng nếu chúng chồng lấn. Phải lấy tập định danh thực sự được công bố có điều kiện.

### 8.4. Hết hạn là một thay đổi phải được thực thi

Chỉ cập nhật trạng thái trong bảng quản lý là chưa đủ nếu sản phẩm vẫn đọc bản sao vật lý chứa dữ liệu được chấp thuận.

Các cách thực thi có thể gồm:

- View phục vụ xét quyền sử dụng còn hiệu lực.
- Công việc làm mới bảng phục vụ khi quyết định hết hạn hoặc bị thu hồi.
- Gắn phiên bản công bố với thời hạn và từ chối dùng phiên bản không còn được hỗ trợ.
- Quản lý cache, file xuất hoặc sản phẩm phụ thuộc theo cơ chế thu hồi đã định.

Cần theo dõi kết quả thu hồi như một công việc có bằng chứng. Nếu không thực hiện được vì lỗi hệ thống, ghi ERROR và xử lý theo tác động; không coi quyết định đã hết hạn trong sổ là bằng chứng dữ liệu đã ngừng được dùng.

Khi người dùng được phép dùng snapshot lịch sử cho mục đích kiểm toán hoặc tái hiện, đó phải là quyền truy cập riêng với ý nghĩa rõ ràng. Nó không tự cho phép tiếp tục dùng snapshot hết ngoại lệ như dữ liệu vận hành hiện tại.

## 9. Quan sát chất lượng mà không che mất dữ liệu cách ly

### 9.1. Giữ mẫu số và phân loại rõ ràng

Đối với một lô đã chốt và một consumer cụ thể, có thể báo:

~~~text
Số bản ghi nguồn đã nhận
= số công bố theo quy tắc thường
+ số công bố có ngoại lệ
+ số chưa công bố
~~~

Ba tập phải rời nhau và thuộc cùng thời điểm, phạm vi. Nếu có dữ liệu chưa nhận được theo manifest, phải báo thêm phần đó; công thức trên chỉ đối soát tập đã nhận, không chứng minh đủ nguồn.

Tại mốc 2024-01-16 10:00 UTC trong bài:

~~~text
100 = 94 + 2 + 4
~~~

Nhưng chỉ số công việc là:

~~~text
10 hồ sơ phát sinh = 4 hồ sơ đóng + 6 hồ sơ mở
~~~

Hai công thức có grain khác nhau. Nếu một hồ sơ quản lý cả nhóm bản ghi, không thể kỳ vọng số hồ sơ bằng số bản ghi.

### 9.2. Các chỉ số nên giữ riêng

| Chỉ số | Định nghĩa cần làm rõ |
|---|---|
| Tỷ lệ đạt thông thường | Bản ghi đạt bộ quy tắc thông thường trên tập đầu vào xác định |
| Độ phủ phục vụ | Bản ghi đã công bố cho consumer trên tập nguồn kỳ vọng |
| Tỷ lệ dùng có ngoại lệ | Bản ghi đang phục vụ nhờ quyết định còn hiệu lực |
| Bản ghi còn bị giữ | Không được công bố cho consumer tại thời điểm quan sát |
| Tồn đọng khắc phục | Hồ sơ còn mở, kể cả dữ liệu đang dùng nhờ ngoại lệ |
| Tỷ lệ đúng hạn | Hồ sơ hoàn tất đúng hạn trên nhóm hồ sơ đã đến hạn |
| Số ngoại lệ hết hạn chưa xử lý quyền dùng | Đo khả năng thực thi thu hồi |
| Số lần tái xử lý không đạt | Phát hiện sửa chưa đủ hoặc quy trình kiểm tra chưa phù hợp |

Không cộng tỷ lệ của các quy tắc để suy ra tỷ lệ bản ghi lỗi. Cũng không cộng số dòng cách ly của nhiều lần retry nếu đó là cùng bản ghi và cùng vi phạm đang theo dõi.

Giữ số lần xuất hiện qua các lần chạy để quan sát tần suất, nhưng đặt tên khác với số bản ghi phân biệt hoặc số hồ sơ đang mở.

### 9.3. Phân biệt lịch sử phát hiện với trạng thái hiện tại

Sau khi bốn bản ghi được sửa, số bản ghi từng lỗi ban đầu vẫn là 10. Số còn có vấn đề chưa đóng là 6. Số còn bị giữ khỏi dashboard A tại mốc đó là 4. Cả ba con số đều đúng nếu được đặt tên đúng.

Nếu ghi đè bảng vi phạm sau mỗi lần chạy, lịch sử 10 bản ghi ban đầu có thể biến mất. Cần lưu bằng chứng theo lần đánh giá hoặc có cơ chế lịch sử thích hợp.

dbt store_failures có thể lưu các dòng test thất bại, nhưng kết quả lần chạy sau thay thế các failure trước của cùng test và còn chịu cấu hình limit. Vì vậy không coi bảng đó là sổ lịch sử khắc phục đầy đủ; cần lưu phiên bản, lần chạy và hồ sơ theo thiết kế riêng. [dbt — store_failures](https://docs.getdbt.com/reference/resource-configs/store_failures).

### 9.4. Hiển thị đủ thông tin cho người dùng sản phẩm dữ liệu

Nếu công bố một phần hoặc có ngoại lệ, thông tin phục vụ nên cho biết:

- Phạm vi và phiên bản dữ liệu.
- Số nguồn kỳ vọng, số đã công bố và phần còn thiếu khi có căn cứ.
- Số bản ghi dùng có ngoại lệ cùng giới hạn diễn giải.
- Thời điểm cập nhật và hạn dùng nếu liên quan.
- Đầu mối hoặc liên kết hồ sơ chất lượng cần thiết.

Không cần đưa chi tiết hạ tầng vào mọi màn hình. Tuy nhiên người sử dụng cần biết tổng của dashboard đang tính trên 96/100 bản ghi hay toàn bộ lô, vì điều đó ảnh hưởng trực tiếp cách quyết định.

## 10. Tổ chức quyền, lưu trữ và tích hợp công cụ

### 10.1. Vai trò và trách nhiệm

Một phân công điển hình:

| Vai trò | Trách nhiệm |
|---|---|
| Pipeline owner | Ghi nhận lỗi, giữ dữ liệu, truy vết và tái xử lý |
| Chủ nguồn | Xác nhận dữ kiện và cung cấp bản sửa có căn cứ |
| Data owner hoặc vai trò được phân quyền | Chấp thuận cách sử dụng có điều kiện theo tác động |
| Chủ sản phẩm sử dụng | Xác nhận giới hạn sử dụng và tác động của dữ liệu thiếu |
| Người kiểm chứng | Xác nhận kết quả sửa, công bố và khôi phục trong phạm vi cam kết |

Một nhóm nhỏ có thể kiêm nhiệm nhiều vai trò, nhưng quyết định phải thể hiện vai trò và thẩm quyền. Quyền đọc dữ liệu cách ly không mặc nhiên là quyền sửa, công bố hoặc chấp thuận ngoại lệ.

Ghi lịch sử thay đổi trạng thái, hạn, owner, quyết định và dữ liệu ứng viên. Một bảng hiện trạng thuận tiện để vận hành; lịch sử sự kiện giúp giải thích và tái hiện.

### 10.2. Lưu trữ không phải giữ vô thời hạn

Vùng cách ly có thể chứa payload nhạy cảm hoặc giá trị chưa được chuẩn hóa. Áp dụng quyền truy cập, che dữ liệu và bảo vệ phù hợp với loại dữ liệu thực tế. Log hoặc thông báo chung thường chỉ cần khóa định vị và mã lỗi.

Chính sách lưu trữ cần nói rõ:

- Payload gốc được giữ bao lâu và ở đâu.
- Metadata, quyết định và bằng chứng được giữ bao lâu.
- Trường hợp có yêu cầu giữ bổ sung.
- Ai thực hiện và xác minh việc dọn dữ liệu.
- Sau khi payload không còn, còn có thể tái hiện hay chỉ giải thích quyết định.

Hết thời hạn ngoại lệ không có nghĩa phải xóa payload ngay. Ngược lại, đóng hồ sơ không có nghĩa tự động giữ mọi dữ liệu vĩnh viễn. Đây là các vòng đời riêng cần được phối hợp.

Không tự xóa dữ liệu cách ly còn cần cho công việc đang mở chỉ vì một tác vụ dọn tệp không biết tới hồ sơ quản lý. Nếu không còn khả năng tái xử lý, trạng thái đó phải được ghi nhận và có quyết định về tác động.

### 10.3. Bản ghi không đọc được và luồng sự kiện

Dead-letter queue hoặc vùng lỗi phân tích giúp giữ thông điệp không xử lý được, nhưng tự nó chưa cung cấp owner, hạn, phê duyệt hoặc điều kiện đóng.

Trong luồng thời gian thực:

- Giữ định danh nguồn như partition, offset và phiên bản schema khi có.
- Tránh để một thông điệp lỗi được retry vô hạn mà không có kế hoạch xử lý.
- Xác định điểm xác nhận tiếp nhận và cách bảo đảm payload đã được lưu trước khi bỏ qua nó ở luồng chính.
- Khi phát lại, xác định tác động tới cửa sổ thời gian cũ, bảng tổng hợp và bản ghi đã tồn tại.
- Theo dõi dữ liệu muộn hoặc bản sửa có làm thay đổi số liệu đã công bố không.

Một hệ thống đã chuyển offset qua thông điệp lỗi không có nghĩa vấn đề chất lượng đã được xử lý. Nó chỉ cho biết luồng đã tiếp tục theo cơ chế kỹ thuật đó.

### 10.4. Gắn với bộ điều phối, kho dữ liệu và lakehouse

Bộ điều phối có thể triển khai các bước: đánh giá, định tuyến, tạo hồ sơ, kiểm tra điều kiện công bố, tái xử lý và xác minh. Khi một nhánh không đạt, quyết định tiếp tục phần khác phải theo phạm vi tác động, không chỉ theo việc tác vụ có thể chạy được hay không.

Kho dữ liệu hoặc lakehouse lưu các phiên bản dữ liệu, bảng kết quả và metadata. Dùng lineage để liên kết bản ghi cách ly với nguồn, tác vụ biến đổi và sản phẩm bị ảnh hưởng.

Databricks phân biệt hành động giữ bản ghi không hợp lệ, bỏ khỏi đích hoặc làm thất bại cập nhật; mẫu cách ly cần luồng riêng để giữ dữ liệu và điều khiển đường sử dụng. Không suy từ hành động drop rằng đã có bản sao cách ly đầy đủ. [Hành động trên bản ghi không hợp lệ trong Databricks](https://docs.databricks.com/aws/en/ldp/expectations#action-on-invalid-record).

Công cụ DataOps hoặc hệ quản lý công việc có thể giữ hồ sơ và nhắc hạn, nhưng cần liên kết bằng định danh ổn định. Tạo một ticket không đủ nếu không biết nó đang quản lý bản ghi, lô và phiên bản nào.

### 10.5. Những tình huống cần kiểm chứng trước khi vận hành

Khi xây hệ thống, cần chứng minh được hành vi ở các tình huống như:

- Một bản ghi có hai lỗi nhưng chỉ một lỗi được chấp thuận.
- Ngoại lệ đúng bản ghi nhưng sai consumer.
- Hết hiệu lực đúng biên thời gian hoặc bị thu hồi sớm.
- Xuất hiện thêm bản ghi ngoài danh sách đã chấp thuận.
- Kết quả kiểm tra thiếu, ERROR hoặc không khớp phiên bản ứng viên.
- Tái xử lý mất phản hồi sau khi đã ghi đích.
- Hai tác vụ cùng cố công bố một bản ghi hoặc dùng chung một giới hạn ngoại lệ.
- Bản sửa đạt nhưng bước công bố hoặc xác minh downstream thất bại.

Đây là các điều kiện làm lộ khác biệt giữa “có trạng thái trong bảng” và “quy trình thực thi đúng”. Lưu kết quả kiểm chứng phù hợp với triển khai thay vì chỉ nhìn đường chạy thành công.

## 11. Bài tập tự kiểm tra

Dùng tình huống ở mục 4. Các thay đổi bổ sung trong từng câu là **độc lập**; không cộng dồn sang câu khác.

### Câu 1 — Đếm dữ liệu và đếm công việc

Tính tại ba mốc:

1. Ngay sau lần kiểm tra 2024-01-15 09:00 UTC.
2. Sau khi E-17 được áp dụng lúc 12:00 UTC ngày 15, trước khi có bản sửa.
3. Tại 2024-01-16 10:00 UTC.

Ở mỗi mốc, nêu:

- Số bản ghi được công bố theo quy tắc thường.
- Số bản ghi được công bố nhờ ngoại lệ cho dashboard A.
- Số bản ghi còn bị giữ khỏi dashboard A.
- Số hồ sơ khắc phục còn mở.

Vì sao ban đầu có 11 vi phạm nhưng chỉ 10 bản ghi lỗi?

### Câu 2 — Ngoại lệ có áp dụng không?

Xét riêng từng trường hợp, giữ E-17 như đã mô tả:

| Trường hợp | Có thể dựa vào E-17 để công bố không? |
|---|---|
| Q07, v1, dashboard A, đúng mục đích, lúc ngày 15 11:59 UTC | ? |
| Q07, v1, dashboard A, đúng mục đích, lúc ngày 15 12:00 UTC | ? |
| Q08, v1, báo cáo tài chính, lúc ngày 16 10:00 UTC | ? |
| Q11 mới có cùng trạng thái legacy, dashboard A, lúc ngày 16 10:00 UTC | ? |
| Q07, v1, xuất hiện thêm lỗi amount_required chưa có chấp thuận, trước hết hạn | ? |
| Q08, v1, dashboard A, đúng mục đích, tại ngày 17 00:00 UTC | ? |
| Q07 được sửa thành v2 và kiểm tra lại đạt toàn bộ quy tắc | ? |

Phân biệt câu hỏi “E-17 có áp dụng không” với “bản ghi có thể được công bố theo căn cứ khác không”.

### Câu 3 — Tính thời hạn

Tại 2024-01-16 10:00 UTC:

1. Có bao nhiêu hồ sơ đã xác nhận đúng hạn?
2. Có bao nhiêu hồ sơ hoàn tất đúng hạn?
3. Có bao nhiêu hồ sơ đang mở và quá hạn, quá bao lâu?
4. Tỷ lệ hoàn tất đúng hạn của nhóm đã đến hạn là bao nhiêu?
5. Vì sao lấy số hồ sơ đã đóng làm mẫu số tạo kết luận sai lệch?

### Câu 4 — Hoàn tất muộn một bản ghi

Một phương án độc lập bổ sung rằng Q10 được công bố và xác minh xong lúc **2024-01-16 10:15 UTC**. Không có thay đổi nào khác. Quan sát lúc **10:30 UTC** cùng ngày:

1. Bao nhiêu bản ghi đã công bố theo quy tắc thường, có ngoại lệ và còn bị giữ?
2. Bao nhiêu hồ sơ đã đóng, đóng muộn và đang mở?
3. Tỷ lệ hoàn tất đúng hạn của nhóm 10 hồ sơ đã đến hạn có tăng không?
4. Q10 hoàn tất sau bao lâu kể từ phát hiện, và quá hạn bao lâu?

### Câu 5 — Retry sau khi mất phản hồi

Một công việc tái xử lý đã kiểm tra bản ứng viên đạt. Nó ghi thành công vào bảng đích nhưng mất kết nối trước khi cập nhật hồ sơ cách ly.

Lần retry không biết thao tác trước đã ghi hay chưa.

Hãy nêu:

1. Vì sao chèn lại với một UUID mới có thể gây lỗi?
2. Thông tin nào giúp xác định tác động đã xảy ra?
3. Cách tiếp tục khi xác nhận đúng phiên bản đã có ở đích.
4. Điều kiện nào cần thỏa trước khi đóng hồ sơ?

### Câu 6 — Viết một quyết định chấp thuận có thể thực thi

Nguồn S chưa bổ sung trường phân loại cho một tập dữ liệu nhỏ. Nhóm vận hành đề nghị dùng dữ liệu trong dashboard nội bộ một thời gian, còn báo cáo tài chính chưa được phép dùng.

Viết một mẫu quyết định có đủ:

- Phạm vi dữ liệu và vi phạm được chấp thuận.
- Consumer và mục đích.
- Khoảng hiệu lực và điều kiện thu hồi.
- Giới hạn, owner và kế hoạch sửa.
- Hạn khắc phục tách khỏi hạn ngoại lệ.
- Cách thể hiện phần dữ liệu dùng có điều kiện và cách ngừng phục vụ khi hết hạn.

Không tự giả định mọi bản ghi nguồn S trong tương lai đều thuộc phạm vi.

## 12. Gợi ý tự đối chiếu

### Câu 1

| Mốc | Công bố theo quy tắc thường | Công bố nhờ E-17 | Còn bị giữ | Hồ sơ còn mở |
|---|---:|---:|---:|---:|
| Sau phát hiện | 90 | 0 | 10 | 10 |
| Sau áp dụng E-17 | 90 | 2 | 8 | 10 |
| Ngày 16 10:00 UTC | 94 | 2 | 4 | 6 |

Các con số công bố được xét theo chính sách của dashboard A, không suy rộng sang báo cáo tài chính.

Q10 có hai vi phạm nên tổng số vi phạm là 11. Không được cộng từng quy tắc rồi coi đó là số bản ghi khác nhau. Q07 và Q08 đang dùng có ngoại lệ vẫn còn hồ sơ sửa mở.

### Câu 2

| Trường hợp | Kết luận |
|---|---|
| Q07 trước 12:00 ngày 15 | Không, chưa tới thời điểm có hiệu lực và chưa có quyết định tại mốc đó |
| Q07 đúng 12:00 ngày 15 | Có thể áp dụng nếu các điều kiện còn lại đều thỏa |
| Q08 cho báo cáo tài chính | Không, sai consumer và mục đích |
| Q11 mới cùng lỗi | Không, không nằm trong danh sách và giới hạn đã chấp thuận |
| Q07 thêm lỗi amount_required | Không đủ để công bố; E-17 chỉ bao phủ status_allowed |
| Q08 đúng 00:00 ngày 17 | Không, đã tới biên hết hiệu lực |
| Q07 v2 đạt toàn bộ quy tắc | Không cần dùng E-17; có thể đi theo quy trình công bố thông thường nếu điều kiện cấp lô/sản phẩm cũng thỏa |

Kết luận đủ điều kiện không tự chứng minh bước công bố đã hoàn tất. Cần giữ bằng chứng về phiên bản thực sự được đưa vào phục vụ.

### Câu 3

Cả 10 hồ sơ xác nhận lúc 09:30 ngày 15, sau phát hiện 30 phút và trước hạn 10:00, nên 10 hồ sơ xác nhận đúng hạn.

Bốn hồ sơ Q01–Q04 đã hoàn tất trước 09:00 ngày 16. Sáu hồ sơ còn mở đều quá hạn một giờ tại 10:00 ngày 16.

~~~text
Tỷ lệ hoàn tất đúng hạn = 4 / 10 = 40%
~~~

Mẫu số chỉ gồm hồ sơ đã đóng sẽ là 4, cho 4/4 = 100%, bỏ qua sáu hồ sơ chưa hoàn tất. E-17 không loại Q07 và Q08 khỏi mẫu số của nhóm đến hạn.

### Câu 4

Tại 10:30:

~~~text
Công bố theo quy tắc thường: 95
Công bố nhờ E-17:             2
Còn bị giữ:                   3
Tổng:                      100

Hồ sơ đã đóng:               5
Trong đó đóng đúng hạn:      4
Trong đó đóng muộn:          1
Hồ sơ đang mở:               5
~~~

Tỷ lệ hoàn tất đúng hạn vẫn là 4/10 = 40%. Việc đóng muộn giảm backlog nhưng không biến lần quá hạn thành đúng hạn.

Q10 hoàn tất sau 25 giờ 15 phút kể từ ngày 15 09:00 UTC, muộn 1 giờ 15 phút so với hạn ngày 16 09:00 UTC.

### Câu 5

UUID mới của lần retry có thể làm cùng một bản ghi nguồn được xem là một bản ghi mới, tạo trùng hoặc tăng tổng. Cần định danh nguồn ổn định, khóa đích theo grain, phiên bản ứng viên, mã thao tác và bằng chứng ghi đích.

Nếu xác nhận đúng phiên bản đã có ở đích và các đối soát cần thiết đạt, lần retry có thể hoàn thiện bước xác minh và ghi nhận trạng thái còn thiếu. Không cần tạo thêm bản ghi chỉ vì worker không nhận được phản hồi cũ.

Trước khi đóng, cần bảo đảm kết quả kiểm tra thuộc đúng payload đã công bố, đích không bị tác động lặp, các bảng hoặc sản phẩm liên quan đã được xác minh trong phạm vi cam kết, và hồ sơ có bằng chứng đầy đủ.

Nếu chỉ tìm thấy cùng khóa nhưng khác phiên bản hoặc khác nội dung, không được coi là thành công; cần xử lý theo quy tắc xung đột và thứ tự phiên bản.

### Câu 6

Một mẫu hợp lý sẽ xác định lô hoặc snapshot cụ thể, tập định danh hoặc điều kiện chọn có phiên bản, cùng rule_id và rule_version của trường thiếu.

Consumer phải là dashboard được nêu tên với mục đích vận hành; báo cáo tài chính không nằm trong phạm vi. Khoảng hiệu lực dùng timestamp và múi giờ rõ ràng; có người chấp thuận đúng vai trò, ngày xem xét lại và điều kiện thu hồi sớm nếu tác động tăng.

Giới hạn có thể theo số bản ghi trong tập đã chốt, đồng thời yêu cầu các quy tắc bắt buộc khác đạt. Owner vẫn có hạn sửa và kế hoạch kiểm chứng riêng. Việc chấp thuận không đặt kết quả quy tắc thành PASS.

Mẫu cũng cần chỉ ra cách gắn cờ và hiển thị phần dùng có điều kiện, cách làm mới view/bảng phục vụ khi hết hiệu lực và cách xử lý phiên bản cũ hoặc cache. Nếu chỉ có một ngày hết hạn trong ticket nhưng không có cơ chế ngừng dùng, quyết định chưa được triển khai đầy đủ.

## 13. Tài liệu tham khảo

- [Databricks — Quarantine invalid records](https://docs.databricks.com/aws/en/ldp/expectation-patterns#quarantine-invalid-records): mẫu tách đường xử lý dữ liệu hợp lệ và không hợp lệ.
- [Databricks — Actions on invalid records](https://docs.databricks.com/aws/en/ldp/expectations#action-on-invalid-record): hành động giữ, bỏ khỏi đích hoặc làm thất bại cập nhật.
- [dbt — severity, error_if, warn_if](https://docs.getdbt.com/reference/resource-configs/severity): cấu hình kết quả kiểm tra.
- [dbt — store_failures](https://docs.getdbt.com/reference/resource-configs/store_failures): lưu kết quả thất bại và giới hạn đối với lịch sử.
- [PostgreSQL 16 — INSERT](https://www.postgresql.org/docs/16/sql-insert.html): ON CONFLICT và hành vi ghi dữ liệu.
