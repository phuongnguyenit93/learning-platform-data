# Chọn dữ liệu cho truy vấn, phân trang và sắp xếp

Một bộ test truy vấn cần xác định tập dữ liệu nguồn, điều kiện lọc, thứ tự sắp xếp, quy tắc chia trang và trạng thái dữ liệu tại thời điểm truy vấn. Test phải ghi rõ ID nào được trả về, ID nào bị loại và thứ tự của các bản ghi. Chỉ kiểm tra số lượng phần tử là chưa đủ để phát hiện bản ghi bị thiếu, trùng hoặc sai thứ tự.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, bài học này chuyển yêu cầu truy vấn thành test case có đầu vào, expected result và khả năng truy vết. Các ví dụ cần được điều chỉnh theo query contract, quyền truy cập và consistency model của hệ thống.

## 1. Mô hình xử lý truy vấn

Một truy vấn danh sách thường:
1. Xác định phạm vi dữ liệu được phép truy cập.
2. Áp dụng điều kiện lọc.
3. Kết hợp hoặc tổng hợp dữ liệu.
4. Sắp xếp tập kết quả.
5. Chia trang.
6. Trả dữ liệu và metadata.

Filter phải được áp dụng trước khi chọn page. Nếu lấy một số dòng trước rồi mới lọc, trang có thể thiếu bản ghi dù tập đủ điều kiện còn nhiều dữ liệu.

## 2. Query contract

| Thành phần | Câu hỏi cần xác định |
|---|---|
| Scope | Tenant, owner hoặc quyền nào giới hạn dữ liệu? |
| Filter | Hỗ trợ trường và toán tử nào? |
| Combination | Nhiều điều kiện dùng AND hay OR? |
| Sort | Trường, chiều và thứ tự mặc định? |
| Tie-breaker | Khi sort key trùng, dùng khóa phụ nào? |
| Pagination | Offset/page hay cursor? |
| Page size | Default, minimum và maximum? |
| Count | Total được tính trước hay sau filter? |
| Consistency | Snapshot hay dữ liệu mới nhất ở mỗi request? |
| Null | Null được lọc và sắp xếp thế nào? |

Không nên tạo expected result khi các quy tắc ảnh hưởng trực tiếp đến tập kết quả còn mơ hồ.

## 3. Fixture có chủ đích

Tập dữ liệu nên có nhiều hơn một trang, giá trị sort trùng, bản ghi sát biên, null nếu được hỗ trợ, bản ghi đủ và không đủ điều kiện, dữ liệu tenant khác và quan hệ một-nhiều.

| ID | Tenant | Status | CreatedAt | Total |
|---|---|---|---|---:|
| O-01 | T-A | PAID | 2026-05-01 | 500 |
| O-02 | T-A | PENDING | 2026-05-02 | 300 |
| O-03 | T-A | PAID | 2026-05-02 | 700 |
| O-04 | T-A | PAID | 2026-05-03 | 500 |
| O-05 | T-A | CANCELLED | 2026-05-04 | 900 |
| O-06 | T-A | PAID | 2026-05-04 | 200 |
| O-07 | T-A | PAID | 2026-05-04 | 500 |
| O-08 | T-B | PAID | 2026-05-05 | 1000 |
| O-09 | T-A | PAID | 2026-05-06 | 0 |
| O-10 | T-A | PAID | 2026-05-07 | 500 |

Ghi expected result bằng ID cụ thể theo thứ tự. ID ổn định giúp phát hiện thiếu, trùng và sai vị trí.

## 4. Kiểm thử filter

### 4.1. Ma trận điều kiện kết hợp

Với hai điều kiện A và B, tối thiểu nên có dữ liệu cho bốn tổ hợp:

| A | B | AND | OR |
|---|---|---|---|
| Đúng | Đúng | Giữ | Giữ |
| Đúng | Sai | Loại | Giữ |
| Sai | Đúng | Loại | Giữ |
| Sai | Sai | Loại | Loại |

Ma trận này giúp phát hiện việc dùng nhầm AND thành OR hoặc bỏ sót một điều kiện. Với nhiều điều kiện, có thể dùng decision table hoặc pairwise để chọn tổ hợp có giá trị thay vì tạo mọi tổ hợp một cách máy móc.

### 4.2. Kiểm tra biên ngày và thời gian

Nếu filter nhận khoảng thời gian, hãy xác định timezone, độ chính xác và biên bao gồm. Với khoảng nửa mở từ đầu ngày đến đầu ngày kế tiếp, bản ghi đúng tại thời điểm bắt đầu được giữ, còn bản ghi đúng tại thời điểm kết thúc bị loại. Tạo dữ liệu ngay trước, đúng tại và ngay sau mỗi biên.

Không dùng chuỗi ngày hiển thị để thay cho instant khi so sánh. Hai timestamp có offset khác nhau có thể biểu diễn cùng một thời điểm. Test cần bao gồm giờ mùa hè nếu miền triển khai có daylight saving time, hoặc xác nhận timezone cố định nếu hệ thống không áp dụng.

Kiểm tra filter bằng nhau, khoảng, nhiều điều kiện, null, giá trị rỗng và tìm kiếm văn bản.

Với khoảng tổng tiền từ 300 đến dưới 700:
- 299 bị loại.
- 300 được giữ.
- 699 được giữ.
- 700 bị loại.

Nếu nhiều điều kiện kết hợp AND, tạo các bản ghi chỉ sai một điều kiện để phân biệt lỗi. Với OR, tạo bản ghi chỉ thỏa từng điều kiện riêng.

Không gộp null, missing và empty string nếu schema phân biệt chúng. Tìm kiếm tiếng Việt cần xác định có phân biệt dấu, hoa/thường và chuẩn hóa Unicode hay không.

## 5. Kiểm thử sort

### 5.1. Sort nhiều khóa và chiều hỗn hợp

Một thứ tự có thể kết hợp chiều khác nhau, ví dụ priority DESC, createdAt ASC, id ASC. Khi đó, comparator phải xét khóa từ trái sang phải: chỉ khi khóa trước bằng nhau mới so sánh khóa tiếp theo. Test cần tạo bản ghi có cùng priority nhưng khác thời gian, rồi bản ghi cùng priority và thời gian nhưng khác ID.

### 5.2. Kiểu dữ liệu ảnh hưởng đến comparator

Không sắp xếp số dưới dạng chuỗi nếu contract yêu cầu thứ tự số. Chuỗi "100" có thể đứng trước "20" theo thứ tự từ điển. Với tiền tệ, dùng kiểu decimal hoặc số nguyên theo đơn vị nhỏ nhất thay vì số dấu phẩy động không kiểm soát. Với ngày giờ, so sánh theo instant và precision lưu trữ.

### 5.3. Sort ổn định không thay thế tie-breaker

Stable sort giữ thứ tự đầu vào giữa các phần tử bằng nhau trong một lần sắp xếp, nhưng database không bảo đảm thứ tự đầu vào nếu query không có ORDER BY đầy đủ. Muốn pagination xác định, cần sort tuple kết thúc bằng khóa duy nhất hoặc một tổ hợp khóa duy nhất.

Kiểm tra ASC, DESC, nhiều khóa, null và collation. Khi sort key không duy nhất, thứ tự giữa các bản ghi cùng giá trị không được bảo đảm nếu không có tie-breaker.

Ví dụ SQL:

~~~sql
SELECT id, created_at, total
FROM orders
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, id DESC
LIMIT :limit OFFSET :offset;
~~~

Khóa ID tạo thứ tự xác định khi timestamp trùng. Fixture phải có ít nhất hai bản ghi trùng khóa chính để kiểm tra tie-breaker.

Null có thể đứng đầu hoặc cuối tùy database và cấu hình. Hợp đồng cần nêu rõ; test có bản ghi null ở cả ASC và DESC.

Sort field nhận từ client phải được ánh xạ qua allow-list. Không nối trực tiếp tên cột hoặc direction vào SQL.

## 6. Offset pagination

Offset pagination chọn một lát của tập đã sắp xếp. Nếu page index bắt đầu từ 0:

\[
offset = page \times size
\]

Với 7 bản ghi và size 3:
- Page 0 có 3 bản ghi.
- Page 1 có 3 bản ghi.
- Page 2 có 1 bản ghi.
- Page 3 rỗng hoặc lỗi theo contract.

### 6.1. Trường hợp số lượng chia hết cho page size

Với N = 6 và size = 3, cần có đúng hai trang đủ phần tử; trang 2 là trang vượt phạm vi. Với N = 0, page đầu cũng rỗng. Hai trường hợp này giúp phát hiện lỗi tính totalPages bằng phép làm tròn sai hoặc tạo thêm trang rỗng khi tổng chia hết.

### 6.2. Offset lớn và tràn số

Thử offset rất lớn, page index lớn và phép nhân page × size vượt giới hạn kiểu số. API cần từ chối hoặc xử lý an toàn theo contract, không được tràn số làm offset âm, truy vấn sai hoặc gây tải không giới hạn. Cũng cần kiểm tra page size tối đa để bảo vệ bộ nhớ và database.

Kiểm tra:
- Page đầu, giữa, cuối và vượt phạm vi.
- Size mặc định, 1, maximum, vượt maximum, 0 và âm.
- Không trang nào vượt page size.
- Không trùng và không thiếu ID trên snapshot ổn định.
- Total count là số bản ghi sau filter và scope, trước pagination nếu contract quy định như vậy.

## 7. Cursor và keyset pagination

Cursor pagination dùng sort tuple của bản ghi cuối trang trước để lấy trang tiếp theo. Với CreatedAt DESC và ID DESC:

~~~sql
SELECT id, created_at
FROM orders
WHERE tenant_id = :tenant_id
  AND (
    created_at < :last_created_at
    OR (created_at = :last_created_at AND id < :last_id)
  )
ORDER BY created_at DESC, id DESC
LIMIT :page_size;
~~~

Cursor phải chứa đủ sort key và gắn với filter/sort context theo contract. Kiểm tra cursor hợp lệ, bị sửa, hết hạn, dùng với filter khác và trang cuối. Với nhiều khóa, điều kiện tiếp tục phải tuân theo chiều sort của từng khóa.

Cursor giảm ảnh hưởng của insert ở đầu danh sách nhưng không tự bảo đảm snapshot nếu sort key thay đổi hoặc bản ghi bị xóa.

### 7.1. Cursor với chiều sort hỗn hợp

Với priority DESC và createdAt ASC, điều kiện sau cursor không thể dùng cùng một phép so sánh cho cả hai khóa. Nếu cursor có priority = P và createdAt = T, bản ghi tiếp theo có thể là priority nhỏ hơn P; khi priority bằng P thì createdAt lớn hơn T. Nếu còn khóa ID, tiếp tục so sánh ID theo chiều được quy định. Test nên đặt dữ liệu ở từng nhánh so sánh để phát hiện cursor bỏ sót.

### 7.2. Bảo vệ và ràng buộc cursor

Cursor có thể chứa thông tin nội bộ. API nên xem cursor là token opaque và xác thực tính toàn vẹn nếu client có thể gửi lại token. Test cursor bị sửa, token rỗng, token quá dài, token của người dùng khác và token được dùng với filter hoặc sort khác. Không để cursor vượt tenant scope hoặc tiết lộ khóa nội bộ nhạy cảm.

## 8. Dữ liệu thay đổi giữa các trang

Offset pagination có thể lặp hoặc bỏ sót bản ghi khi dữ liệu được thêm hoặc xóa trước offset. Test cần xác định contract:
- Mỗi request phản ánh dữ liệu mới nhất.
- Các trang dùng snapshot nhất quán.
- Cursor dùng watermark hoặc snapshot token.

Mô phỏng insert, delete và cập nhật sort key sau khi lấy trang đầu. So sánh kết quả với consistency model đã công bố; không kết luận defect nếu hành vi thay đổi đã được contract cho phép.

### 8.1. Snapshot và isolation

Nếu API cam kết mọi trang thuộc cùng một snapshot, test cần xác định cách snapshot được giữ: transaction dài, snapshot token, watermark hoặc phiên bản dữ liệu. Trong một test tích hợp, lấy trang đầu, thực hiện insert/update ở transaction khác, rồi lấy trang tiếp theo và so sánh với snapshot ban đầu.

Nếu mỗi request đọc dữ liệu mới, hãy ghi rõ giới hạn của cam kết. Không giả định READ COMMITTED, REPEATABLE READ hay SNAPSHOT có cùng hành vi ở mọi database; test phải theo engine và isolation level đang dùng. Với transaction dài, cần cân nhắc thời hạn snapshot và tài nguyên bị giữ.

### 8.2. Count và page trong cùng một thời điểm

Nếu total count và danh sách được truy vấn bằng hai câu SQL riêng, dữ liệu có thể thay đổi giữa hai câu. Test cần xác minh chúng có dùng cùng snapshot hay contract cho phép total gần đúng. Nếu count là eventual hoặc approximate, metadata cần mô tả đúng mức đảm bảo thay vì được test như một giá trị tuyệt đối.

## 9. Join và aggregate

Join một-nhiều có thể nhân bản resource. Nếu API trả danh sách order, đơn vị phân trang là order, không phải order item. Tạo fixture có order với một và nhiều item, rồi xác minh:
- ID order không bị lặp.
- Page size tính theo order.
- Total count đếm order duy nhất.
- Group/aggregate được sắp xếp và phân trang sau khi tính theo đúng semantics.

Phân biệt filter trước aggregate với điều kiện lọc trên kết quả aggregate. Test có dữ liệu khiến hai cách cho kết quả khác nhau.

### 9.1. Phân trang resource sau khi chọn ID

Một cách triển khai thường dùng là chọn ID resource theo filter, sort và page trước, sau đó tải các quan hệ cần hiển thị. Test cần xác minh bước tải quan hệ không làm thay đổi thứ tự ID đã chọn, không làm mất resource có quan hệ rỗng và không trả trùng resource. Nếu dữ liệu quan hệ thay đổi giữa hai bước, cần xác định snapshot semantics.

## 10. Search và nhiều tham số

Search có thể kết hợp với filter, sort và pagination. Test xác minh search và filter được áp dụng trước sort và pagination, page metadata phản ánh đúng tập đã lọc, và search rỗng được xử lý theo contract.

Dữ liệu tiếng Việt nên có hoa/thường, có dấu/không dấu, khoảng trắng và Unicode tổ hợp nếu ứng dụng có chuẩn hóa.

## 11. Validation tham số và bảo mật

| Tham số | Giá trị cần thử |
|---|---|
| page/offset | 0, 1, âm, rất lớn, chuỗi |
| size/limit | 1, default, max, max+1, 0, âm |
| sort field | Hợp lệ, không hỗ trợ, ký tự lạ |
| direction | asc, desc, giá trị lạ |
| filter enum | Giá trị hợp lệ và không tồn tại |
| date range | start=end, start>end, timezone khác |
| cursor | Hợp lệ, sai định dạng, hết hạn, bị sửa |

Tenant scope phải lấy từ identity đã xác thực, không tin tenantId do client tự gửi. Total count và aggregate cũng phải tôn trọng phạm vi quyền vì chúng có thể tiết lộ dữ liệu.

### 11.1. Tham số sort và filter động

Giá trị filter nên được truyền bằng parameter binding. Tên cột, tên bảng và chiều sort là identifier hoặc cấu trúc SQL nên phải map qua allow-list. Test payload lạ cần xác minh request bị từ chối hoặc được xử lý như giá trị không hợp lệ; không chỉ kiểm tra status mà còn xác minh query không truy cập dữ liệu ngoài phạm vi và response không lộ SQL nội bộ.

### 11.2. Phân biệt dữ liệu không tồn tại và không được phép xem

Một số API dùng cùng response cho ID không tồn tại và ID ngoài quyền để tránh dò tìm resource. Fixture cần có cả hai loại ID, rồi so sánh status, error code và nội dung được phép công khai theo chính sách. Total count, facet và cursor cũng phải không tiết lộ sự tồn tại của dữ liệu bị ẩn.

## 12. Expected result và oracle

Dùng fixture, quy tắc lọc, comparator và pagination để tính expected độc lập với implementation.

Tách:
- Expected set: các ID phải có.
- Expected order: thứ tự ID.
- Expected metadata: total, page, size, pageCount, hasNext và hasPrevious.
- Invariants: không ID trùng, không thiếu trong snapshot, không vượt page size.
- Evidence: response, snapshot dữ liệu, cursor và query log.

Không copy response thực tế rồi dùng chính nó làm expected.

### 12.1. Kiểm tra count độc lập

Tính expected count từ fixture sau khi áp dụng scope và filter, trước pagination. Với join một-nhiều, đếm resource duy nhất thay vì số dòng join. Với group query, đếm số group sau aggregate. Ghi rõ count chính xác, gần đúng hay có thể trễ theo consistency model.

### 12.2. Kiểm tra bất biến trên toàn bộ trang

Với snapshot ổn định, ghép ID từ tất cả trang rồi kiểm tra:
- Số ID duy nhất bằng expected count.
- Không có ID ngoài expected set.
- Không thiếu ID trong expected set.
- Mỗi ID xuất hiện đúng một lần.
- Thứ tự ghép khớp comparator đầy đủ.

Đây là kiểm tra end-to-end mạnh, nhưng vẫn nên có test nhỏ riêng cho filter, sort và metadata để khi fail có thể khoanh vùng nguyên nhân.

## 13. Ví dụ truy vấn đơn hàng

Contract minh họa:
- Chỉ trả đơn thuộc tenant hiện tại.
- Lọc status=PAID trước sort.
- Sort CreatedAt DESC, ID DESC.
- Page index bắt đầu từ 0.
- Size là 3.
- Trang vượt phạm vi trả 200 với danh sách rỗng.

Fixture T-A có các đơn PAID: O-01, O-03, O-04, O-06, O-07, O-09, O-10. O-08 thuộc T-B và phải bị loại; O-02 và O-05 không có trạng thái PAID.

Expected ordered set:
[O-10, O-09, O-07, O-06, O-04, O-03, O-01]

| Page | Expected IDs |
|---:|---|
| 0 | O-10, O-09, O-07 |
| 1 | O-06, O-04, O-03 |
| 2 | O-01 |
| 3 | Rỗng |

Metadata: totalElements=7, totalPages=3. Page 0 có hasNext=true; page 2 có hasNext=false.

Bộ fixture này có thể phát hiện filter sau pagination, thiếu tenant scope, sort sai chiều, thiếu tie-breaker, total count sai và lỗi ranh giới trang.

## 14. Bộ test case mẫu

| Test ID | Điều kiện | Expected result |
|---|---|---|
| TC-QRY-01 | Không filter, scope T-A | Chỉ có bản ghi T-A |
| TC-QRY-02 | status=PAID | Đủ ID PAID và không có trạng thái khác |
| TC-QRY-03 | status=PAID và total>=500 | AND đúng |
| TC-QRY-04 | Khoảng ngày [start,end) | Bao gồm start, loại end |
| TC-QRY-05 | Filter không có kết quả | Empty result và metadata đúng |
| TC-SRT-01 | Sort total ASC | Giá trị tăng đúng |
| TC-SRT-02 | Sort total DESC | Giá trị giảm đúng |
| TC-SRT-03 | CreatedAt trùng | Tie-breaker ID đúng |
| TC-SRT-04 | Sort field không hỗ trợ | Lỗi hoặc default theo contract |
| TC-SRT-05 | Sort có null | Null đúng vị trí |
| TC-PAG-01 | Trang đầu | Bắt đầu đúng index |
| TC-PAG-02 | Size bằng 1 | Một ID đúng |
| TC-PAG-03 | Trang cuối một phần | Trả số bản ghi còn lại |
| TC-PAG-04 | Trang vượt phạm vi | Empty hoặc lỗi theo contract |
| TC-PAG-05 | Ghép mọi trang trên snapshot | Không trùng, không thiếu |
| TC-PAG-06 | Insert trước trang tiếp theo | Khớp consistency model |
| TC-CUR-01 | Cursor hợp lệ | Trả bản ghi sau sort tuple cuối |
| TC-CUR-02 | Cursor bị sửa | Bị từ chối an toàn |
| TC-CUR-03 | Cursor dùng với filter khác | Từ chối hoặc bắt đầu lại |
| TC-JOIN-01 | Order có nhiều items | Không nhân bản order |
| TC-SEC-01 | Client gửi tenant khác | Không truy cập tenant khác |
| TC-SEC-02 | Total count có tenant scope | Không đếm dữ liệu ngoài quyền |

## 15. Hiệu năng và giới hạn tài nguyên

Truy vấn đúng chức năng vẫn có thể chậm khi dữ liệu lớn hoặc offset sâu. Đánh giá index cho filter/sort, sort nhiều khóa, count query, join, aggregate và page size tối đa.

So sánh page đầu, offset trung bình, offset sâu và cursor gần cuối bằng dữ liệu đại diện. Ghi lại database engine, phiên bản, index, cache state và quy mô fixture. Dùng ngưỡng thời gian đã thống nhất, không đặt ngưỡng tùy ý.

## 16. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ kiểm tra số phần tử | Bỏ sót ID thiếu hoặc trùng | So sánh expected ID và thứ tự |
| Không có sort key trùng | Không kiểm tra tie-breaker | Tạo duplicate sort keys |
| Không có bản ghi ngoài filter | Filter sai vẫn pass | Tạo dữ liệu đủ và không đủ điều kiện |
| Phân trang trước filter | Trang thiếu dữ liệu | Kiểm tra filter trên tập lớn hơn page size |
| Sort không có khóa phụ | Thứ tự không ổn định | Thêm unique tie-breaker |
| Chỉ test trang đầu | Bỏ sót lỗi cuối trang | Kiểm tra tất cả ranh giới |
| Không định nghĩa consistency | Lặp hoặc mất bản ghi khó giải thích | Xác định snapshot semantics |
| Đếm dòng join | Total sai | Đếm resource duy nhất |
| Bỏ qua null/collation | Sort khác môi trường | Công bố semantics |
| Tin tenantId từ client | Rò rỉ dữ liệu | Scope từ identity |
| Nối sort field vào SQL | Nguy cơ injection | Allow-list identifier |
| Fixture dùng chung không reset | Test phụ thuộc thứ tự | Cô lập dữ liệu |
| Bỏ qua metadata | total/page flags sai | Assert toàn bộ metadata |

## 17. Checklist review

**Query contract**
- Filter, toán tử và AND/OR đã rõ?
- Tenant/owner scope đã rõ?
- Null semantics đã rõ?
- Sort field, direction và tie-breaker đã công bố?
- Page index, size, max size và cursor semantics đã rõ?
- Total count và consistency model đã định nghĩa?

**Fixture**
- Có dữ liệu qua nhiều trang?
- Có sort key trùng?
- Có giá trị sát biên và ngoài biên?
- Có null/missing nếu phù hợp?
- Có nhiều tenant và quan hệ một-nhiều?
- Dữ liệu có thể tái lập?

**Filter, sort và pagination**
- Filter trước pagination?
- AND/OR đúng?
- ASC/DESC và tie-breaker đúng?
- Null và collation đúng contract?
- Có trang đầu, giữa, cuối, rỗng và vượt phạm vi?
- Không trùng/thiếu ID trên snapshot?
- Cursor xử lý tie-breaker, tampering và filter mismatch?
- Thay đổi dữ liệu giữa trang khớp consistency model?

**Bảo mật, hiệu năng và truy vết**
- Total count tôn trọng tenant scope?
- Query params được validate và allow-list?
- Page size/offset có giới hạn?
- Performance dùng dữ liệu đại diện?
- Expected set và expected order cụ thể?
- Fixture ID, Requirement ID, contract version và evidence được liên kết?

## 18. Kết luận

Chọn dữ liệu cho truy vấn, phân trang và sắp xếp là một phần quan trọng của test design vì lỗi thường xuất hiện ở ranh giới giữa các tập dữ liệu, các trang và các khóa sắp xếp. Một bộ test có ý nghĩa cần xác định rõ tập nguồn, tập sau lọc, thứ tự đầy đủ, quy tắc tie-breaker, cách chia trang và trạng thái dữ liệu tại thời điểm truy vấn.

Hãy tạo fixture có bản ghi đủ và không đủ điều kiện, giá trị trùng, null, biên, nhiều tenant và quan hệ một-nhiều. Expected result nên ghi rõ ID và thứ tự, đồng thời kiểm tra metadata, không trùng/không thiếu, cursor, count và hành vi khi dữ liệu thay đổi. Khi query contract, fixture, test case và bằng chứng được liên kết, nhóm có thể phát hiện lỗi lọc, sort, pagination, join, bảo mật và hiệu năng một cách có hệ thống.
