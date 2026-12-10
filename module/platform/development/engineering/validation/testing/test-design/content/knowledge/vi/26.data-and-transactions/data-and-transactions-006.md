# Thiết kế test cho migration và dữ liệu từ phiên bản cũ

Migration dữ liệu chuyển thông tin từ cấu trúc, hệ thống hoặc phiên bản cũ sang mô hình mới. Một migration có thể đổi tên trường, kiểu dữ liệu, quan hệ, cách biểu diễn trạng thái, quy tắc mặc định hoặc cách chia dữ liệu. Vì vậy, kiểm thử migration cần xác minh đồng thời hai điều: dữ liệu đích tuân thủ mô hình mới và ý nghĩa nghiệp vụ của dữ liệu nguồn được bảo toàn theo quy tắc chuyển đổi đã thống nhất.

Một migration chạy xong mà không báo lỗi chưa chắc đã đúng. Bản ghi có thể bị bỏ sót, quan hệ có thể trỏ sai, giá trị có thể bị cắt hoặc làm tròn, trạng thái cũ có thể bị ánh xạ nhầm, và dữ liệu hợp lệ trong mô hình cũ có thể không còn hợp lệ theo mô hình mới. Ngược lại, dữ liệu lỗi đã tồn tại từ lâu có thể cần được giữ nguyên, cách ly hoặc chuyển đổi theo chính sách rõ ràng thay vì âm thầm làm mất.

Bài học này hướng dẫn cách thiết kế test cho migration và dữ liệu từ phiên bản cũ. Trọng tâm là xác định hợp đồng chuyển đổi, xây dựng bộ dữ liệu đại diện, kiểm tra mapping và tính toàn vẹn, đối soát trước và sau migration, đánh giá khả năng chạy lại và khôi phục, kiểm soát cutover, rồi lưu bằng chứng có thể truy vết tới yêu cầu và rủi ro.

## 1. Migration dữ liệu và mục tiêu kiểm thử

Migration dữ liệu là quá trình chuyển dữ liệu từ nguồn cũ sang cấu trúc hoặc hệ thống đích. Nguồn có thể là:

- Phiên bản trước của cùng một ứng dụng.
- Cơ sở dữ liệu có schema cũ.
- Một hệ thống được thay thế.
- File xuất từ hệ thống đối tác.
- Kho dữ liệu hoặc dịch vụ trung gian.
- Nhiều nguồn cần hợp nhất thành một mô hình mới.

Migration có thể chỉ đổi schema trong cùng database, hoặc chuyển dữ liệu qua nhiều hệ thống, định dạng và tầng lưu trữ. Mức độ phức tạp phụ thuộc khối lượng, chất lượng dữ liệu, số lượng quan hệ, thời gian dừng cho phép và cách ứng dụng sử dụng dữ liệu trong quá trình chuyển đổi.

### 1.1. Mục tiêu chính của kiểm thử

Một bộ test migration cần trả lời các câu hỏi:

1. Dữ liệu nguồn nào nằm trong phạm vi chuyển đổi?
2. Mỗi trường nguồn được ánh xạ sang trường đích nào?
3. Giá trị nào được giữ nguyên, chuẩn hóa, tính lại hoặc loại bỏ?
4. Dữ liệu thiếu, null, sai định dạng hoặc trùng lặp được xử lý thế nào?
5. Các quan hệ giữa bản ghi có được bảo toàn không?
6. Số lượng và các chỉ số nghiệp vụ trước, sau có đối soát được không?
7. Migration có thể chạy lại an toàn sau khi gián đoạn không?
8. Có thể khôi phục hoặc tiếp tục nếu một bước thất bại không?
9. Ứng dụng cũ và mới có tương thích trong giai đoạn chuyển tiếp không?
10. Có thể chứng minh bản ghi đã được chuyển, bỏ qua hoặc cách ly vì lý do gì không?

### 1.2. Các loại lỗi thường gặp

| Nhóm lỗi | Ví dụ | Hậu quả |
|---|---|---|
| Mất dữ liệu | Bỏ sót bản ghi ở một trang nguồn | Thiếu hồ sơ hoặc giao dịch |
| Sai mapping | Đổi nhầm mã trạng thái | Quy trình nghiệp vụ chạy sai |
| Mất độ chính xác | Decimal bị chuyển sang số thực | Sai tiền, số dư hoặc tỷ lệ |
| Cắt dữ liệu | Chuỗi dài hơn giới hạn cột đích | Mất thông tin |
| Sai thời gian | Chuyển UTC thành giờ địa phương hai lần | Lệch ngày hoặc thời điểm |
| Sai quan hệ | Foreign key trỏ sang bản ghi khác | Dữ liệu liên kết không nhất quán |
| Sai default | Gán cùng một giá trị cho mọi trường thiếu | Thay đổi ý nghĩa nghiệp vụ |
| Trùng dữ liệu | Chạy lại job tạo bản ghi mới | Nhân đôi hồ sơ hoặc giao dịch |
| Bỏ sót dữ liệu lỗi | Bản ghi bị loại mà không có lý do | Không thể giải trình hoặc xử lý |
| Cutover sai | Ứng dụng mới đọc trước khi dữ liệu sẵn sàng | Người dùng thấy dữ liệu thiếu hoặc cũ |

Migration testing không chỉ kiểm tra script chuyển đổi. Nó kiểm tra toàn bộ luồng từ nguồn, quy tắc, job, dữ liệu đích đến cách ứng dụng đọc và ghi dữ liệu sau khi chuyển.

## 2. Xác định phạm vi và hợp đồng migration

Trước khi tạo test data, cần xác định chính xác migration đang thay đổi điều gì. Không nên suy ra quy tắc chỉ từ tên cột hoặc cấu trúc schema.

Một hợp đồng migration nên mô tả:

- Nguồn dữ liệu và phiên bản nguồn.
- Phiên bản schema đích.
- Danh sách bảng, collection, topic hoặc file nằm trong phạm vi.
- Mapping từng trường.
- Quy tắc chuyển đổi và chuẩn hóa.
- Quy tắc xử lý dữ liệu thiếu, null, sai và trùng.
- Quy tắc tạo ID và giữ khóa tham chiếu.
- Thứ tự chuyển đổi phụ thuộc quan hệ.
- Cách xử lý bản ghi không chuyển được.
- Điều kiện hoàn tất và cách đối soát.
- Kế hoạch chạy lại, rollback hoặc phục hồi.
- Cách xử lý dữ liệu phát sinh trong thời gian migration.

### 2.1. Lập bảng mapping nguồn và đích

Ví dụ hệ thống học viên cũ lưu dữ liệu như sau:

| Trường nguồn | Trường đích | Quy tắc |
|---|---|---|
| learner_code | student_id | Giữ nguyên sau khi kiểm tra duy nhất |
| name | full_name | Chuẩn hóa khoảng trắng theo quy tắc |
| dob_text | birth_date | Phân tích định dạng ngày cũ |
| state_code | status | Ánh xạ qua bảng trạng thái |
| created_time | created_at | Chuyển về UTC |
| phone_no | phone_number | Chuẩn hóa mã quốc gia nếu đủ dữ liệu |
| legacy_note | note | Giữ nguyên hoặc lưu vào trường ghi chú lịch sử |

Bảng mapping cần nêu cả các trường không có đối ứng trực tiếp. Ví dụ, một trường nguồn có thể bị tách thành nhiều trường đích; nhiều trường nguồn có thể được hợp nhất; một trường đích có thể được tính từ nhiều nguồn.

### 2.2. Phân loại từng quy tắc chuyển đổi

Có thể phân nhóm:

- **Copy:** sao chép giá trị không đổi.
- **Rename:** đổi tên trường nhưng giữ ý nghĩa.
- **Type conversion:** đổi kiểu dữ liệu.
- **Normalization:** chuẩn hóa biểu diễn.
- **Derivation:** tính giá trị từ một hoặc nhiều trường nguồn.
- **Lookup mapping:** ánh xạ mã cũ sang mã mới.
- **Aggregation:** gộp nhiều bản ghi thành một.
- **Split:** tách một bản ghi thành nhiều bản ghi.
- **Filtering:** loại khỏi phạm vi theo điều kiện đã xác nhận.
- **Defaulting:** gán giá trị khi nguồn thiếu theo chính sách.
- **Quarantine:** chuyển dữ liệu không thể xử lý sang vùng cách ly để rà soát.

Mỗi loại có oracle và rủi ro riêng. Copy có thể so sánh giá trị nguồn và đích; aggregation cần đối soát tổng; split cần kiểm tra số lượng và quan hệ; quarantine cần kiểm tra lý do và khả năng truy xuất bản ghi gốc.

### 2.3. Xác định quy tắc ngoài phạm vi

Cũng cần ghi rõ điều gì không được thay đổi. Ví dụ:

- ID nghiệp vụ phải được giữ nguyên.
- Lịch sử giao dịch phải còn truy xuất được.
- Không thay đổi quyền sở hữu hồ sơ.
- Không thay đổi thời điểm phát sinh sự kiện.
- Không gửi lại thông báo chỉ vì migration cập nhật bản ghi.
- Không tạo thanh toán hoặc giao dịch mới.

Các bất biến này giúp phát hiện tác động phụ ngoài mục tiêu migration.

## 3. Thiết kế dữ liệu kiểm thử từ dữ liệu cũ

Bộ dữ liệu kiểm thử cần đại diện cho các lớp dữ liệu thực tế, bao gồm cả dữ liệu bình thường và dữ liệu khó xử lý. Chỉ dùng vài bản ghi sạch thường không đủ để phát hiện lỗi migration.

### 3.1. Các lớp dữ liệu nên có

| Lớp dữ liệu | Ví dụ | Mục tiêu |
|---|---|---|
| Bản ghi chuẩn | Đủ trường, đúng định dạng | Xác minh luồng chuyển đổi thông thường |
| Bản ghi thiếu trường | Không có số điện thoại | Kiểm tra absent và default |
| Bản ghi null | Ngày sinh hoặc ghi chú là null | Kiểm tra nullability |
| Bản ghi rỗng | Chuỗi rỗng, danh sách rỗng | Phân biệt empty và absent |
| Giá trị biên | Chuỗi dài nhất, số sát giới hạn | Kiểm tra giới hạn kiểu và cột |
| Giá trị cũ hợp lệ | Mã trạng thái đã ngừng dùng | Kiểm tra tương thích lịch sử |
| Giá trị không hợp lệ | Ngày không thể phân tích | Kiểm tra reject hoặc quarantine |
| Bản ghi trùng | Trùng khóa hoặc trùng nội dung | Kiểm tra deduplication |
| Quan hệ phức tạp | Nhiều con, cha thiếu | Kiểm tra referential integrity |
| Dữ liệu lớn | Nhiều bản ghi hoặc mảng lớn | Kiểm tra batching và hiệu năng |
| Dữ liệu đa ngôn ngữ | Unicode, dấu tiếng Việt | Kiểm tra encoding và collation |
| Dữ liệu thời gian | UTC, offset, giờ mùa hè | Kiểm tra timezone và timestamp |

### 3.2. Tạo fixture nhỏ có thể tính expected result

Bắt đầu bằng một tập dữ liệu nhỏ mà người kiểm thử có thể tự xác định kết quả đích. Ví dụ:

**Bảng nguồn Learner**

| learner_code | name | state_code | dob_text |
|---|---|---|---|
| L-001 | Nguyen An | A | 2005-03-10 |
| L-002 | Tran Binh | I | 2004-11-02 |
| L-003 | Le Chi | X | null |

Quy tắc giả định:

- A ánh xạ thành active.
- I ánh xạ thành inactive.
- X ánh xạ thành archived.
- Ngày sinh dùng định dạng ISO date.
- Tên được trim khoảng trắng đầu và cuối.

Kết quả đích mong đợi:

| student_id | full_name | status | birth_date |
|---|---|---|---|
| L-001 | Nguyen An | active | 2005-03-10 |
| L-002 | Tran Binh | inactive | 2004-11-02 |
| L-003 | Le Chi | archived | null |

Tập nhỏ này là oracle để kiểm tra mapping. Sau khi quy tắc được xác minh, có thể mở rộng sang dữ liệu lớn hơn để kiểm tra batch, hiệu năng và đối soát.

### 3.3. Dữ liệu biên và dữ liệu bất thường

Đừng chỉ tạo dữ liệu ngẫu nhiên. Hãy chủ động chọn:

- Chuỗi có độ dài đúng giới hạn và vượt giới hạn.
- Số âm, số 0, số lớn nhất và nhỏ nhất.
- Ngày ở đầu/cuối tháng, năm nhuận và ngày không hợp lệ.
- Mã trạng thái cũ không còn trong danh sách hiện hành.
- Khoảng trắng, tab, xuống dòng và Unicode kết hợp.
- Giá trị có dấu phân cách hàng nghìn hoặc dấu thập phân khác locale.
- Khóa trùng với khác biệt chữ hoa/thường.
- Quan hệ tham chiếu tới bản ghi bị thiếu.
- Dữ liệu tạo trước và sau thời điểm cutover.

Dữ liệu bất thường phải xuất phát từ đặc điểm nguồn hoặc rủi ro có thật. Không nên đưa các payload không liên quan chỉ để làm bộ fixture lớn hơn.

### 3.4. Bảo vệ dữ liệu và khả năng tái hiện

Dùng dữ liệu tổng hợp hoặc dữ liệu đã khử định danh. Không đưa mật khẩu, token, thông tin cá nhân nhạy cảm hoặc bản sao production không được phép vào bộ test.

Mỗi fixture cần có:

- ID fixture.
- Phiên bản schema nguồn.
- Mô tả lớp dữ liệu.
- Quy tắc được kiểm tra.
- Expected result hoặc cách tính oracle.
- Cách khởi tạo và dọn dữ liệu.
- Checksum hoặc phiên bản file nếu cần kiểm soát thay đổi.

## 4. Kiểm tra mapping và chuyển đổi trường

Mapping là trọng tâm của nhiều lỗi migration. Mỗi trường cần có test chứng minh giá trị đích phản ánh đúng nguồn và quy tắc.

### 4.1. Copy và rename

Với trường chỉ đổi tên, test cần xác minh:

- Giá trị nguồn được giữ nguyên.
- Không bị cắt hoặc chuẩn hóa ngoài ý muốn.
- Bản ghi nguồn tương ứng đúng bản ghi đích.
- Trường cũ không bị nhầm với trường cùng tên ở bảng khác.

Không chỉ so sánh tổng số bản ghi. Hai bảng có thể cùng số lượng nhưng dữ liệu bị ghép sai khóa.

### 4.2. Type conversion

Ví dụ, trường age cũ là chuỗi và trường đích là integer.

| Giá trị nguồn | Kỳ vọng |
|---|---|
| "18" | Chuyển thành 18 |
| "0" | Chuyển thành 0 nếu miền cho phép |
| "-1" | Từ chối hoặc xử lý theo quy tắc tuổi |
| "18.5" | Từ chối hoặc quy đổi theo đặc tả |
| Chuỗi rỗng | Áp dụng quy tắc cho chuỗi rỗng |
| null | Giữ null hoặc áp dụng chính sách |
| "eighteen" | Cách ly hoặc báo lỗi dữ liệu |

Không được tự chọn cách parse nếu có nhiều cách hiểu. Ví dụ, chuỗi "1,234" có thể là một nghìn hai trăm ba mươi tư hoặc số thập phân theo locale khác. Quy tắc định dạng nguồn phải rõ.

### 4.3. Lookup mapping cho mã trạng thái

Mã trạng thái cũ thường được ánh xạ sang enum mới. Cần kiểm tra toàn bộ mã có trong dữ liệu lịch sử, kể cả mã đã ngừng sử dụng.

| Mã cũ | Trạng thái đích | Quy tắc |
|---|---|---|
| A | active | Chuyển trực tiếp |
| I | inactive | Chuyển trực tiếp |
| P | pending | Chuyển trực tiếp |
| X | archived | Giữ ý nghĩa lịch sử |
| U | unknown | Cách ly hoặc dùng trạng thái xác định theo nghiệp vụ |

Không nên ánh xạ mọi mã không nhận diện thành active hoặc một trạng thái mặc định dễ gây hậu quả. Giá trị không biết cần có chính sách được phê duyệt và có thể truy vết.

### 4.4. Chuẩn hóa chuỗi

Nếu migration trim, chuẩn hóa Unicode hoặc đổi chữ hoa/thường, cần kiểm tra:

- Khoảng trắng đầu và cuối.
- Nhiều khoảng trắng liên tiếp.
- Dấu tiếng Việt ở dạng Unicode dựng sẵn và dạng kết hợp.
- Ký tự đặc biệt.
- Chuỗi rỗng sau trim.
- Quy tắc so sánh không phân biệt hoa thường.
- Khả năng phân biệt hai giá trị nghiệp vụ khác nhau sau chuẩn hóa.

Không nên chuẩn hóa dữ liệu định danh nếu có thể làm hai giá trị khác nhau trở thành một. Hãy xác định rõ trường nào được chuẩn hóa và cách xử lý va chạm.

### 4.5. Mapping nhiều nguồn thành một trường

Một trường đích có thể được tạo từ nhiều trường nguồn, ví dụ full_name được ghép từ given_name và family_name.

Test cần bao phủ:

- Cả hai trường có giá trị.
- Một trường null.
- Một trường rỗng.
- Cả hai null.
- Khoảng trắng hoặc dấu phân cách.
- Unicode.
- Giới hạn độ dài đích.
- Trường hợp một nguồn bị lỗi định dạng.

Expected result phải chỉ rõ cách ghép, trim, dấu phân cách và cách xử lý phần thiếu. Không để kết quả phụ thuộc ngầm vào thứ tự cột hoặc locale.

## 5. Bảo toàn dữ liệu và tính toàn vẹn

Migration cần bảo đảm dữ liệu quan trọng không bị mất, nhân đôi hoặc thay đổi sai ý nghĩa.

### 5.1. Kiểm tra số lượng bản ghi

So sánh số lượng nguồn và đích chỉ hữu ích khi quy tắc migration dự kiến giữ một-một.

Nếu có lọc, gộp, tách hoặc cách ly, cần đối soát theo từng nhóm:

\[
N_{source} = N_{migrated} + N_{quarantined} + N_{excluded}
\]

Công thức này chỉ áp dụng khi các nhóm loại trừ nhau và mỗi bản ghi nguồn thuộc đúng một nhóm cuối cùng. Nếu có quan hệ một-nhiều, cần đối soát theo khóa nguồn và quy tắc mapping thay vì cộng số lượng đơn giản.

### 5.2. Kiểm tra duy nhất

Các khóa nghiệp vụ cần duy nhất theo hợp đồng:

- student_id.
- transaction_id.
- external_reference.
- email nếu nghiệp vụ yêu cầu duy nhất.
- Khóa tổng hợp như tenant_id + legacy_code.

Test cần xác minh migration không tạo duplicate do:

- Nguồn có bản ghi trùng.
- Khác biệt chữ hoa/thường.
- Khoảng trắng hoặc chuẩn hóa.
- Job chạy lại.
- Nhiều batch cùng xử lý một bản ghi.
- Retry sau timeout.

Nếu nguồn đã có trùng, cần quy tắc xử lý rõ: giữ một bản ghi, hợp nhất, cách ly hay báo lỗi. Không được tự xóa bản ghi trùng mà không có căn cứ nghiệp vụ.

### 5.3. Referential integrity

Với dữ liệu quan hệ cha-con, cần xác minh:

- Mỗi foreign key đích trỏ tới đúng bản ghi cha.
- Không có bản ghi con mồ côi ngoài chính sách.
- Bản ghi cha được chuyển trước hoặc có cơ chế deferred validation.
- Quan hệ nhiều-nhiều được giữ đúng.
- Xóa hoặc cách ly bản ghi cha có quy tắc xử lý con.
- ID mới được ánh xạ nhất quán trong mọi bảng liên quan.

Ví dụ, nếu một học viên có nhiều đăng ký khóa học, test không chỉ kiểm tra số lượng đăng ký mà còn xác minh mỗi đăng ký thuộc đúng student_id sau khi mapping ID.

### 5.4. Invariant nghiệp vụ

Một số thuộc tính cần giữ sau migration:

- Tổng số dư bằng tổng số dư nguồn trong phạm vi.
- Số lượng giao dịch đã thanh toán không đổi.
- Mỗi đơn có đúng một chủ sở hữu.
- Không có số chỗ âm.
- Tổng chi tiết hóa đơn khớp tổng hóa đơn theo quy tắc làm tròn.
- Trạng thái cuối không đi lùi nếu quy trình cấm.
- Lịch sử và audit trail vẫn liên kết được.

Invariant cần được viết từ yêu cầu và quy tắc tài chính/nghiệp vụ. Không dùng một công thức tổng quát nếu hệ thống có phí, chiết khấu, điều chỉnh hoặc làm tròn.

## 6. Đối soát trước và sau migration

Reconciliation là hoạt động so sánh dữ liệu nguồn và đích để phát hiện thiếu, thừa hoặc sai khác. Đây là một trong những nguồn bằng chứng quan trọng nhất cho migration.

### 6.1. Đối soát theo số lượng

Có thể so sánh:

- Tổng số bản ghi nguồn.
- Số bản ghi chuyển thành công.
- Số bản ghi cách ly.
- Số bản ghi bị loại theo chính sách.
- Số bản ghi lỗi chưa xử lý.
- Số bản ghi đích được tạo.

Phải xác định rõ thời điểm chụp số liệu. Nếu nguồn vẫn nhận ghi trong lúc migration, số lượng có thể thay đổi giữa hai lần đo. Dùng snapshot hoặc watermark nhất quán.

### 6.2. Đối soát theo tổng hợp nghiệp vụ

Ví dụ với giao dịch:

- Tổng số giao dịch theo trạng thái.
- Tổng số tiền theo loại tiền tệ.
- Tổng số dư theo tài khoản.
- Tổng số hóa đơn theo kỳ.
- Số lượng giao dịch theo ngày hoặc tenant.

Không chỉ so sánh tổng toàn hệ thống. Một tổng chung có thể bằng nhau dù tiền bị chuyển nhầm giữa hai tài khoản. Hãy phân nhóm theo khóa nghiệp vụ đủ chi tiết, nhưng cân bằng chi phí và quyền riêng tư.

### 6.3. Đối soát theo khóa và checksum

Có thể so sánh từng bản ghi theo khóa ổn định và một tập trường có ý nghĩa.

Checksum hoặc hash có thể giúp phát hiện thay đổi, nhưng cần lưu ý:

- Chuẩn hóa thứ tự trường trước khi hash.
- Chuẩn hóa encoding.
- Xác định trường động như updated_at có được bỏ qua không.
- Xác định null và absent có khác nhau không.
- Không dùng hash để thay thế kiểm tra ngữ nghĩa.
- Tránh đưa dữ liệu nhạy cảm vào báo cáo hash có thể bị dò đoán nếu miền giá trị nhỏ.

Có thể so sánh hash theo partition hoặc batch để khoanh vùng sai lệch, sau đó drill down tới bản ghi.

### 6.4. Đối soát theo tập ID

Nếu ID được giữ nguyên, so sánh tập khóa nguồn và đích:

- ID nào có ở cả hai.
- ID nào thiếu ở đích.
- ID nào chỉ có ở đích.
- ID nào xuất hiện nhiều lần.
- ID nào bị thay đổi hoặc ánh xạ nhầm.

Nếu ID đích được tạo mới, cần một bảng mapping nguồn-đích có tính duy nhất và có thể truy xuất. Không nên cố suy ra ID mới bằng cách so sánh nội dung không duy nhất.

### 6.5. Ví dụ đối soát

Giả sử nguồn có 10.000 hồ sơ:

- 9.970 hồ sơ chuyển thành công.
- 20 hồ sơ bị cách ly do ngày sinh không thể phân tích.
- 10 hồ sơ bị loại theo chính sách dữ liệu đã hết hạn.

Kết quả cần chứng minh:

\[
10{,}000 = 9{,}970 + 20 + 10
\]

Ngoài tổng số, cần có danh sách ID của 20 hồ sơ cách ly và lý do cụ thể. Nếu chỉ báo “20 lỗi” mà không truy ra được bản ghi, không thể xác minh tính đầy đủ hay xử lý phần còn lại.

## 7. Xử lý dữ liệu thiếu, null và lỗi lịch sử

Dữ liệu cũ có thể không tuân thủ schema hiện hành. Migration cần có chính sách riêng cho từng lớp dữ liệu lỗi.

### 7.1. Phân biệt absent, null và empty trong nguồn

Một hệ thống cũ có thể lưu:

- Cột không tồn tại trong phiên bản cũ.
- Cột tồn tại nhưng NULL.
- Chuỗi rỗng.
- Chuỗi chỉ có khoảng trắng.
- Giá trị sentinel như N/A, UNKNOWN hoặc -1.
- Giá trị default được gán từ nhiều năm trước.

Các giá trị này có thể mang ý nghĩa khác nhau. Không nên tự động chuyển tất cả thành null hoặc chuỗi rỗng.

### 7.2. Chính sách chuyển đổi

Một trường hợp dữ liệu lỗi có thể được:

- Chuyển đổi theo quy tắc phục hồi đã xác nhận.
- Gán default có căn cứ.
- Giữ nguyên trong trường legacy.
- Cách ly để xử lý thủ công.
- Loại khỏi migration theo chính sách.
- Làm migration thất bại nếu dữ liệu đó ảnh hưởng tính toàn vẹn trọng yếu.

Test cần xác minh cả kết quả và dấu vết xử lý. Nếu bản ghi bị cách ly, phải giữ ID nguồn, lý do, thời điểm, phiên bản rule và khả năng thử lại sau khi sửa dữ liệu.

### 7.3. Không âm thầm sửa dữ liệu

Một migration có thể được thiết kế để chuẩn hóa, nhưng mọi biến đổi cần có quy tắc được phê duyệt. Ví dụ, tự chuyển ngày sinh không hợp lệ thành ngày hiện tại có thể tạo dữ liệu sai nghiêm trọng.

Nếu không thể khôi phục giá trị đáng tin cậy, cách ly và báo lỗi thường an toàn hơn việc đoán. Test phải kiểm tra migration không tự bịa dữ liệu để làm cho batch hoàn tất.

## 8. Kiểm thử ngày giờ, timezone và locale

Dữ liệu thời gian thường bị sai khi chuyển hệ thống vì nguồn có thể lưu local time, UTC, offset hoặc chuỗi không có múi giờ.

### 8.1. Xác định ý nghĩa thời gian nguồn

Cần biết:

- Nguồn lưu UTC hay giờ địa phương?
- Có offset trong dữ liệu không?
- Múi giờ được suy ra từ tài khoản hay tổ chức?
- Timestamp có độ chính xác đến giây, mili giây hay micro giây?
- Ngày nghiệp vụ có phụ thuộc timezone không?
- Giá trị không có timezone được diễn giải theo quy tắc nào?

Không được tự coi mọi timestamp không có offset là UTC.

### 8.2. Các trường hợp test thời gian

- Thời điểm bình thường.
- Thời điểm sát nửa đêm.
- Ngày đầu và cuối tháng.
- Năm nhuận.
- Timestamp có offset dương và âm.
- Dữ liệu không có timezone.
- Giờ địa phương nằm trong khoảng chuyển đổi giờ mùa hè ở nơi áp dụng.
- Timestamp vượt phạm vi đích.
- Chuỗi ngày không hợp lệ.
- Giá trị có độ chính xác cao hơn kiểu đích.

### 8.3. Ngày nghiệp vụ và thời điểm tuyệt đối

Birth date hoặc invoice date có thể là ngày lịch, không phải timestamp. Chuyển một ngày lịch thành UTC timestamp rồi đọc ở timezone khác có thể làm đổi ngày.

Hãy phân biệt:

- **Date:** ngày không có thời điểm hoặc timezone.
- **Local datetime:** ngày giờ địa phương cần timezone để xác định thời điểm.
- **Instant/timestamp:** thời điểm tuyệt đối.
- **Time zone:** quy tắc địa phương, bao gồm lịch sử offset.

Test phải xác minh kiểu đích và phép chuyển đổi giữ đúng ý nghĩa, không chỉ giữ một chuỗi trông giống nhau.

### 8.4. Locale và số thập phân

Các giá trị như 1,234.56 và 1.234,56 có thể mang ý nghĩa khác nhau tùy locale. Cần xác định locale nguồn và cách parse.

Với tiền:

- Không làm mất chữ số thập phân ngoài quy tắc.
- Không đổi đơn vị tiền.
- Không dùng floating point nếu yêu cầu độ chính xác decimal.
- Không tự quy đổi tỷ giá nếu migration không có quy tắc đó.
- Giữ mã tiền tệ cùng giá trị.
- Đối soát tổng theo từng loại tiền.

## 9. Thứ tự migration và quan hệ phụ thuộc

Một migration nhiều bảng thường cần thứ tự xử lý. Ví dụ, bảng cha phải được chuyển trước bảng con nếu khóa ngoại được kiểm tra ngay.

### 9.1. Xác định dependency graph

Có thể biểu diễn các bước:

~~~text
Organizations
     |
     v
Users
     |
     v
Students
     |
     +------> Enrollments <------ Courses
                    |
                    v
                 Payments
~~~

Đây là ví dụ về phụ thuộc. Một hệ thống thực tế có thể cần chuyển nhiều bảng cha trước, hoặc dùng bảng mapping ID để giải quyết tham chiếu vòng.

### 9.2. Test quan hệ trước và sau

- Bản ghi cha tồn tại trước khi tạo bản ghi con nếu constraint yêu cầu.
- Mỗi khóa ngoại trỏ đúng ID đích.
- Quan hệ nhiều-nhiều không bị mất hoặc nhân đôi.
- Tham chiếu vòng được giải quyết theo chiến lược đã chọn.
- Bản ghi bị cách ly có xử lý nhất quán các bản ghi phụ thuộc.
- Retry một bước không tạo quan hệ trùng.

### 9.3. Thứ tự batch và tính độc lập

Nếu batch được xử lý song song, thứ tự hoàn tất có thể khác thứ tự nguồn. Test cần xác minh kết quả cuối không phụ thuộc thứ tự nếu hợp đồng không yêu cầu thứ tự cụ thể.

Nếu một bản ghi con được xử lý trước khi mapping của cha sẵn sàng, hệ thống cần retry hoặc giữ lại theo cơ chế đã thiết kế. Không để lỗi phụ thuộc thứ tự bị bỏ qua hoặc biến thành dữ liệu mồ côi.

## 10. Batch, phân trang và khối lượng lớn

Migration thường chia dữ liệu thành batch để giới hạn bộ nhớ, thời gian transaction và tải hệ thống. Chia batch tạo thêm rủi ro ở ranh giới.

### 10.1. Kiểm tra ranh giới batch

Với batch size là N, cần test:

- N-1 bản ghi.
- Đúng N bản ghi.
- N+1 bản ghi.
- Nhiều batch đầy đủ.
- Batch cuối chỉ có một phần.
- Nguồn rỗng.
- Bản ghi nằm đúng tại ranh giới trang.
- Bản ghi trùng giữa hai trang.
- Thứ tự nguồn thay đổi nếu dùng offset pagination.

Đặc biệt, phân trang bằng offset có thể bỏ sót hoặc lặp bản ghi nếu dữ liệu nguồn thay đổi trong lúc migration. Cursor hoặc snapshot nhất quán có thể cần thiết tùy hệ thống.

### 10.2. Kiểm tra batch bị lỗi

Một batch có thể:

- Thành công toàn bộ.
- Thất bại toàn bộ.
- Thành công một phần.
- Timeout sau khi đã ghi một số bản ghi.
- Bị retry do worker không nhận được xác nhận.
- Bị chạy song song hai lần.

Cần xác định ranh giới transaction và chính sách commit. Nếu batch thành công một phần, hệ thống phải biết chính xác bản ghi nào đã commit và bản ghi nào cần retry.

### 10.3. Hiệu năng và tài nguyên

Đo lường:

- Thời gian mỗi batch.
- Tổng thời gian migration.
- Throughput.
- CPU và bộ nhớ.
- I/O và lock contention.
- Tỷ lệ retry.
- Kích thước log và quarantine.
- Ảnh hưởng tới workload đang chạy.

Không chỉ chạy một bộ dữ liệu nhỏ rồi suy ra migration production sẽ hoàn tất trong thời gian tương ứng. Cần dùng dữ liệu tổng hợp có quy mô đại diện và môi trường gần với cấu hình đích.

## 11. Idempotency và khả năng chạy lại

Migration có thể bị gián đoạn vì lỗi mạng, timeout, restart worker hoặc lỗi hạ tầng. Một thiết kế tốt cần xác định rõ việc chạy lại toàn bộ hay một phần sẽ có tác động gì.

Idempotent migration nghĩa là chạy lại cùng bước trên cùng dữ liệu không tạo thêm tác động ngoài dự kiến và kết quả cuối vẫn đúng theo hợp đồng.

### 11.1. Các tình huống cần test

- Chạy migration lần đầu.
- Chạy lại toàn bộ sau khi hoàn tất.
- Chạy lại một batch đã hoàn tất.
- Retry batch bị timeout.
- Restart sau khi ghi dữ liệu nhưng trước khi cập nhật checkpoint.
- Hai worker cùng nhận một partition.
- Chạy lại sau khi một phần dữ liệu được sửa và đưa khỏi quarantine.

### 11.2. Kiểm tra không nhân đôi

Sau lần chạy thứ hai, xác minh:

- Không tăng số bản ghi đích ngoài dự kiến.
- Không tạo ID nghiệp vụ mới cho cùng một bản ghi nguồn.
- Không nhân đôi quan hệ.
- Không phát lại sự kiện hoặc thông báo ngoài chính sách.
- Không cộng số dư hoặc tổng tiền lần thứ hai.
- Checkpoint phản ánh đúng phần đã xử lý.

Nếu migration dùng upsert, cần kiểm tra khóa conflict và trường nào được phép cập nhật. Upsert sai có thể ghi đè dữ liệu đích mới hơn bằng dữ liệu cũ.

### 11.3. Idempotency không có nghĩa luôn không thay đổi gì

Một migration chạy lại có thể cập nhật checkpoint, audit metadata hoặc trạng thái job. Những thay đổi này có thể hợp lệ nếu được quy định. Mục tiêu là không lặp lại tác động nghiệp vụ hoặc làm sai dữ liệu.

## 12. Xử lý lỗi, retry và quarantine

Không phải bản ghi nào cũng chuyển được. Hệ thống cần chính sách rõ cho lỗi có thể retry và lỗi dữ liệu không thể tự sửa.

### 12.1. Phân loại lỗi

| Loại lỗi | Ví dụ | Cách xử lý thường gặp |
|---|---|---|
| Lỗi tạm thời | Mất kết nối, rate limit | Retry có giới hạn và backoff |
| Lỗi dữ liệu | Ngày không hợp lệ, enum không biết | Quarantine hoặc sửa theo quy tắc |
| Lỗi cấu hình | Thiếu mapping table | Dừng job và sửa cấu hình |
| Lỗi toàn vẹn | Thiếu bản ghi cha | Retry sau khi dependency sẵn sàng hoặc quarantine |
| Lỗi tài nguyên | Hết dung lượng, timeout | Dừng an toàn, phục hồi rồi tiếp tục |
| Lỗi logic | Mapping sai hoặc exception bất ngờ | Dừng, điều tra và sửa migration |

### 12.2. Quarantine

Quarantine là nơi lưu bản ghi không thể chuyển theo quy tắc hiện tại để điều tra hoặc xử lý sau. Một bản ghi cách ly cần có:

- ID nguồn.
- Bản sao dữ liệu nguồn theo chính sách lưu giữ.
- Mã lỗi.
- Mô tả trường hoặc quy tắc vi phạm.
- Phiên bản migration.
- Thời điểm phát hiện.
- Batch hoặc partition.
- Trạng thái xử lý.
- Liên kết tới lần thử lại.

Test cần xác minh quarantine không làm mất dữ liệu gốc và không khiến bản ghi được tính nhầm là đã chuyển thành công.

### 12.3. Retry có kiểm soát

Retry chỉ phù hợp với lỗi có khả năng tạm thời. Lỗi dữ liệu không hợp lệ nếu retry cùng payload thường sẽ thất bại lặp lại.

Test cần kiểm tra:

- Số lần retry tối đa.
- Khoảng backoff.
- Không retry lỗi vĩnh viễn nếu chính sách cấm.
- Không tạo duplicate khi retry.
- Job có thể tiếp tục từ checkpoint.
- Lỗi cuối cùng được ghi lại và có thể truy vết.

## 13. Rollback, phục hồi và khả năng quay lại

Rollback migration có thể khó hơn rollback code vì dữ liệu đã được biến đổi hoặc ứng dụng mới đã ghi thêm dữ liệu. Cần xác định chiến lược trước khi test.

Các cách thường gặp:

- Restore backup hoặc snapshot.
- Chạy migration ngược nếu phép biến đổi có thể đảo ngược.
- Giữ dữ liệu nguồn trong thời gian chuyển tiếp.
- Dùng mapping table để khôi phục ID.
- Chạy forward-fix thay vì rollback.
- Khôi phục một partition hoặc tenant độc lập.

### 13.1. Migration có thể đảo ngược đến đâu?

Không phải phép biến đổi nào cũng reversible. Ví dụ:

- Tách một trường full_name thành first_name và last_name có thể không khôi phục chính xác nếu dữ liệu nguồn không có quy tắc phân tách.
- Làm tròn số decimal làm mất phần lẻ.
- Gộp nhiều bản ghi thành một làm mất ranh giới ban đầu.
- Chuẩn hóa chuỗi có thể làm mất cách viết gốc.
- Loại bỏ trường legacy khiến dữ liệu không thể tái tạo.

Nếu rollback không thể khôi phục chính xác, cần backup hoặc lưu giá trị gốc ở nơi có kiểm soát.

### 13.2. Test rollback

- Snapshot được tạo và có thể khôi phục.
- Khôi phục đúng phiên bản dữ liệu.
- Quan hệ và constraint vẫn hợp lệ sau restore.
- Ứng dụng có thể đọc dữ liệu đã khôi phục.
- Dữ liệu phát sinh sau snapshot được xử lý theo chính sách.
- Rollback không tạo duplicate hoặc bỏ sót transaction.
- Có thể xác định thời điểm và phạm vi phục hồi.

### 13.3. RPO và RTO

Khi migration ảnh hưởng hệ thống quan trọng, có thể cần xác minh:

- **RPO:** mức mất dữ liệu tối đa được chấp nhận.
- **RTO:** thời gian mục tiêu để phục hồi dịch vụ.

Các ngưỡng này phải đến từ yêu cầu vận hành và rủi ro. Test cần mô phỏng sự cố phù hợp để xác minh kế hoạch đạt mục tiêu, không tự đặt con số tùy ý.

## 14. Expand-contract và tương thích trong giai đoạn chuyển tiếp

Một thay đổi schema lớn thường được triển khai theo nhiều giai đoạn để ứng dụng cũ và mới có thể cùng hoạt động trong một khoảng thời gian.

Một chiến lược phổ biến là expand-contract:

1. **Expand:** thêm cấu trúc mới nhưng vẫn giữ cấu trúc cũ.
2. Triển khai ứng dụng có thể đọc hoặc ghi theo cách tương thích.
3. Backfill dữ liệu cũ sang cấu trúc mới.
4. Xác minh và chuyển luồng đọc sang cấu trúc mới.
5. Ngừng ghi cấu trúc cũ khi không còn consumer cần.
6. **Contract:** loại bỏ cấu trúc cũ sau khi xác nhận an toàn.

### 14.1. Test giai đoạn expand

- Schema mới được thêm mà ứng dụng cũ vẫn hoạt động.
- Cột hoặc bảng cũ vẫn có mặt trong thời gian chuyển tiếp.
- Migration không phá query hiện hữu.
- Giá trị default và constraint mới không làm hỏng dữ liệu cũ.
- Các consumer không hiểu trường mới vẫn hoạt động theo chính sách.

### 14.2. Test dual-read hoặc dual-write

Nếu ứng dụng đọc hoặc ghi cả hai cấu trúc, cần xác minh:

- Hai nguồn dữ liệu được đồng bộ đúng.
- Lỗi ghi một phía được xử lý và phục hồi.
- Thứ tự ghi không làm mất cập nhật.
- Retry không nhân đôi tác động.
- Đọc ưu tiên nguồn nào theo từng giai đoạn.
- Có cách phát hiện và sửa sai lệch giữa hai bên.

Dual-write có thể tạo trạng thái một phía thành công, phía còn lại thất bại. Test cần mô phỏng lỗi từng phía và xác minh cơ chế retry, outbox, reconciliation hoặc chính sách bù trừ được thiết kế.

### 14.3. Test contract và cutover

Trước khi chuyển luồng đọc hoặc ghi:

- Backfill đã hoàn tất trong phạm vi yêu cầu.
- Reconciliation không còn sai lệch chưa xử lý.
- Consumer mới có thể đọc dữ liệu đích.
- Các writer cũ đã được kiểm soát.
- Dữ liệu mới phát sinh không bị bỏ sót.
- Monitoring và rollback plan sẵn sàng.

Không nên cutover chỉ vì job báo thành công. Cần điều kiện hoàn tất dựa trên dữ liệu và hành vi ứng dụng.

## 15. Cutover và dữ liệu phát sinh trong khi migration

Nguồn có thể tiếp tục nhận ghi trong lúc migration chạy. Nếu không có chiến lược đồng bộ, các bản ghi mới hoặc cập nhật mới có thể không xuất hiện ở đích.

Các chiến lược thường gặp:

- Dừng ghi trong cửa sổ bảo trì.
- Snapshot nguồn rồi phát lại thay đổi sau snapshot.
- Change Data Capture (CDC).
- Ghi kép trong giai đoạn chuyển tiếp.
- Chuyển theo partition hoặc tenant.
- Đồng bộ delta trước cutover.

### 15.1. Kiểm tra snapshot và watermark

Nếu migration lấy snapshot tại thời điểm T, cần xác định cách xử lý thay đổi sau T:

- Insert mới.
- Update bản ghi cũ.
- Delete.
- Thay đổi quan hệ.
- Thay đổi trạng thái.
- Sự kiện đến trễ hoặc sai thứ tự.

Watermark hoặc log sequence cần có semantics rõ để không bỏ sót hoặc phát lại thay đổi.

### 15.2. Kiểm tra cutover

Một bộ test cutover nên bao gồm:

1. Chốt điều kiện snapshot hoặc watermark.
2. Chạy full migration.
3. Phát lại thay đổi phát sinh.
4. Đối soát dữ liệu.
5. Dừng hoặc khóa writer cũ theo kế hoạch.
6. Chuyển reader sang hệ thống mới.
7. Tạo một số thao tác nghiệp vụ kiểm tra trên hệ thống mới.
8. Xác minh dữ liệu mới tiếp tục được ghi đúng.
9. Kiểm tra log, metric và cảnh báo.
10. Xác nhận khả năng quay lại hoặc forward-fix theo kế hoạch.

### 15.3. Không để hai hệ thống cùng là nguồn sự thật không rõ ràng

Nếu cả hệ thống cũ và mới cùng cho phép ghi mà không có quy tắc phân quyền, dữ liệu có thể phân kỳ. Test cần xác minh hệ thống nào là source of truth tại từng giai đoạn và cách giải quyết conflict.

## 16. Kiểm thử bảo mật và quyền truy cập sau migration

Migration có thể thay đổi ID, owner, tenant hoặc cấu trúc phân quyền. Dữ liệu được chuyển đúng giá trị nhưng sai chủ sở hữu vẫn là lỗi nghiêm trọng.

Cần kiểm tra:

- Owner ID được ánh xạ đúng.
- Tenant hoặc organization boundary được giữ.
- Role và permission không bị nâng quyền.
- Bản ghi bị cách ly không lộ ra cho người dùng thông thường.
- Dữ liệu đã xóa hoặc hết hạn được xử lý theo chính sách.
- Audit trail vẫn truy xuất được.
- ID mới không làm lộ dữ liệu của tenant khác.
- Quyền đọc và ghi của ứng dụng mới phù hợp với dữ liệu đích.

### 16.1. Kiểm tra truy cập chéo tenant

Tạo dữ liệu cho ít nhất hai tenant. Sau migration:

- Tenant A chỉ đọc được bản ghi của A.
- Tenant B chỉ đọc được bản ghi của B.
- Bản ghi không có tenant hợp lệ được cách ly hoặc xử lý theo quy tắc.
- Quan hệ con không vô tình liên kết sang tenant khác.
- Tìm kiếm, export và báo cáo đều giữ đúng phạm vi.

Không chỉ kiểm tra API đọc chi tiết. Các endpoint danh sách, tìm kiếm, thống kê và export cũng có thể bỏ sót điều kiện tenant.

### 16.2. Bảo vệ dữ liệu nhạy cảm

Nếu migration chuyển dữ liệu cá nhân hoặc bí mật:

- Quy tắc mã hóa ở trạng thái lưu và truyền được giữ.
- Không ghi dữ liệu nhạy cảm nguyên văn vào log.
- Quyền truy cập vào staging và quarantine được giới hạn.
- File trung gian và backup có chính sách lưu giữ.
- Dữ liệu test đã được khử định danh.
- Quyền truy cập sau cutover không rộng hơn dự kiến.

## 17. Test migration theo nhiều cấp

Không phải mọi vấn đề đều được phát hiện ở một loại test. Có thể chia theo cấp:

| Cấp test | Phạm vi | Ví dụ |
|---|---|---|
| Unit | Hàm mapping hoặc transform | Chuỗi trạng thái A thành active |
| Component | Một migration step | Chuyển một bảng hoặc collection |
| Integration | Nhiều bảng và dependency | Chuyển học viên và đăng ký |
| Contract | Schema và API consumer/provider | Response mới giữ required và nullable |
| Reconciliation | Toàn bộ hoặc partition dữ liệu | So sánh count, total và ID |
| Performance | Quy mô và tốc độ | Chạy nhiều batch với dữ liệu lớn |
| Recovery | Retry, restart, rollback | Khởi động lại sau timeout |
| Cutover rehearsal | Quy trình chuyển thật trong môi trường thử | Snapshot, delta, switch reader |

### 17.1. Unit test cho transform

Các hàm chuyển đổi nên có test độc lập với dữ liệu nhỏ, xác định:

- Giá trị hợp lệ.
- Giá trị biên.
- Null và absent.
- Sai kiểu.
- Enum cũ.
- Rounding.
- Unicode.
- Lỗi parse.

Unit test giúp khoanh vùng lỗi mapping nhanh và giảm chi phí chạy migration tích hợp.

### 17.2. Integration test cho quan hệ

Cần chạy trên schema nguồn và đích đại diện để kiểm tra:

- Khóa chính và khóa ngoại.
- Transaction.
- Unique constraint.
- Trigger hoặc generated column nếu có.
- Batch commit.
- Quarantine.
- Mapping ID.
- Trạng thái dữ liệu sau migration.

### 17.3. End-to-end và rehearsal

Một lần rehearsal gần với quy trình thực tế giúp xác minh các bước phối hợp: backup, snapshot, migration, delta sync, reconciliation, cutover và monitoring. Môi trường cần có quy mô, cấu hình và đặc điểm dữ liệu đủ đại diện.

## 18. Ví dụ thực hành: chuyển dữ liệu đăng ký khóa học

Giả sử phiên bản cũ có các bảng:

- OLD_LEARNER: thông tin học viên.
- OLD_COURSE: thông tin khóa học.
- OLD_ENROLLMENT: đăng ký khóa học.
- OLD_PAYMENT: thanh toán.

Phiên bản mới thay đổi:

- learner_code thành student_id.
- course_code thành course_id.
- enrollment_status được đổi từ mã số sang enum.
- payment_amount dùng decimal chính xác.
- created_time được chuẩn hóa về UTC.
- Một đăng ký có thể có nhiều payment record.
- Bản ghi không hợp lệ được chuyển vào quarantine.

### 18.1. Quy tắc mapping

| Nguồn | Đích | Quy tắc |
|---|---|---|
| OLD_LEARNER.learner_code | learner.student_id | Giữ khóa nghiệp vụ |
| OLD_COURSE.course_code | course.course_id | Giữ khóa nghiệp vụ |
| OLD_ENROLLMENT.status | enrollment.status | Lookup enum |
| OLD_ENROLLMENT.created_time | enrollment.created_at | Chuyển UTC theo timezone nguồn |
| OLD_PAYMENT.amount | payment.amount | Decimal, giữ độ chính xác |
| OLD_PAYMENT.enrollment_code | payment.enrollment_id | Qua bảng mapping ID |

### 18.2. Bộ dữ liệu kiểm thử

Chuẩn bị:

- Một học viên có đủ dữ liệu.
- Một học viên thiếu phone.
- Một khóa học đã đóng.
- Một đăng ký active.
- Một đăng ký cancelled.
- Một đăng ký có nhiều khoản thanh toán.
- Một thanh toán có số tiền nhiều chữ số thập phân theo định dạng nguồn.
- Một bản ghi có mã trạng thái không nhận diện.
- Một payment tham chiếu tới enrollment không tồn tại.
- Hai bản ghi có khóa nghiệp vụ trùng.

### 18.3. Test case đại diện

| Test ID | Mục tiêu | Kỳ vọng |
|---|---|---|
| TC-MIG-ENR-01 | Mapping học viên | student_id giữ đúng learner_code |
| TC-MIG-ENR-02 | Mapping trạng thái active | Mã cũ được ánh xạ đúng enum |
| TC-MIG-ENR-03 | Mapping trạng thái cancelled | Không biến thành active |
| TC-MIG-ENR-04 | Chuyển timestamp | Thời điểm tuyệt đối được giữ |
| TC-MIG-ENR-05 | Giữ độ chính xác tiền | Giá trị decimal không bị làm tròn ngoài quy tắc |
| TC-MIG-ENR-06 | Một đăng ký có nhiều thanh toán | Tất cả payment trỏ đúng enrollment |
| TC-MIG-ENR-07 | Mã trạng thái không biết | Quarantine hoặc xử lý theo mapping đã duyệt |
| TC-MIG-ENR-08 | Payment thiếu enrollment | Không tạo foreign key sai |
| TC-MIG-ENR-09 | Khóa nghiệp vụ trùng | Xử lý theo chính sách duplicate |
| TC-MIG-ENR-10 | Chạy lại batch | Không nhân đôi enrollment hoặc payment |

### 18.4. Test case chi tiết

**TC-MIG-ENR-05 — Bảo toàn độ chính xác số tiền**

- **Requirement ID:** REQ-MIG-PAYMENT-ACCURACY-01.
- **Mục tiêu:** Xác minh migration giữ giá trị thanh toán theo quy tắc decimal.
- **Tiền điều kiện:** Bản ghi nguồn có amount hợp lệ; đơn vị tiền tệ và scale đã được xác định; schema đích hỗ trợ độ chính xác cần thiết.
- **Source input:** Một payment có amount với phần thập phân được hỗ trợ bởi nguồn.
- **Transformation:** Chuyển amount sang kiểu decimal của hệ thống mới.
- **Kết quả mong đợi:** Giá trị đích bằng giá trị nguồn sau quy tắc chuyển đổi được phê duyệt.
- **Assertion:** So sánh decimal theo scale và rounding policy; mã tiền tệ được giữ đúng; tổng theo payment đối soát được.
- **Bằng chứng:** ID nguồn, ID đích, giá trị trước và sau, quy tắc scale và kết quả reconciliation.
- **Lỗi có thể phát hiện:** Chuyển qua floating point, cắt chữ số hoặc làm tròn không đúng.

**TC-MIG-ENR-10 — Chạy lại batch không tạo dữ liệu trùng**

- **Requirement ID:** REQ-MIG-IDEMPOTENCY-01.
- **Mục tiêu:** Xác minh cùng một batch có thể được retry mà không tạo thêm bản ghi nghiệp vụ.
- **Tiền điều kiện:** Batch có các enrollment và payment đã chuyển; khóa nguồn-đích được lưu; không có thay đổi nguồn ngoài batch.
- **Bước thực hiện:** Chạy batch lần đầu, ghi nhận số lượng và mapping ID; chạy lại đúng batch; đọc lại dữ liệu đích.
- **Kết quả mong đợi:** Mỗi bản ghi nguồn vẫn ánh xạ tới cùng bản ghi đích; số lượng và quan hệ không tăng ngoài dự kiến.
- **Assertion:** Không duplicate khóa nghiệp vụ, không duplicate payment, không cộng tiền lần hai và không phát lại tác động phụ ngoài chính sách.
- **Bằng chứng:** Batch ID, checkpoint, mapping table, count trước/sau và log retry.

## 19. Kiểm tra tính đầy đủ và độ tin cậy của kết quả

Một migration cần có tiêu chí hoàn tất đo được. “Job completed” chỉ là một tín hiệu vận hành, không đủ để kết luận dữ liệu đã đúng.

Có thể xác định các điều kiện:

- Tất cả partition trong phạm vi đã được xử lý.
- Mỗi bản ghi nguồn có trạng thái kết thúc: migrated, quarantined hoặc excluded.
- Không còn batch ở trạng thái chưa xác định.
- Count và tổng nghiệp vụ nằm trong giới hạn đối soát.
- Không có duplicate ngoài chính sách.
- Foreign key và invariant đạt yêu cầu.
- Quarantine đã được báo cáo và có chủ sở hữu xử lý.
- Delta sau snapshot đã được áp dụng.
- Consumer mới đọc được dữ liệu.
- Monitoring không ghi nhận lỗi nghiêm trọng sau cutover.

### 19.1. Dữ liệu chưa xử lý phải được nhìn thấy

Một báo cáo migration tốt không chỉ ghi số bản ghi thành công. Nó cần nêu:

- Tổng số nguồn.
- Số đã chuyển.
- Số cách ly.
- Số loại trừ.
- Số lỗi tạm thời đang retry.
- Số bản ghi chưa phân loại.
- Sai lệch đối soát.
- Phiên bản mapping và thời điểm chạy.

Không được gộp bản ghi chưa xử lý vào số thành công hoặc loại trừ để làm đẹp báo cáo.

### 19.2. Ngưỡng sai lệch

Nếu có phép chuyển đổi làm tròn hoặc dữ liệu nguồn không hoàn hảo, hợp đồng có thể cho phép sai lệch trong một ngưỡng. Ngưỡng phải được xác định trước, có căn cứ nghiệp vụ và được áp dụng đúng nhóm dữ liệu.

Với dữ liệu định danh, số dư hoặc giao dịch, ngưỡng sai lệch có thể phải bằng 0. Với chỉ số tổng hợp hoặc phép tính gần đúng, có thể có tolerance. Không dùng một tolerance chung cho mọi trường.

## 20. Những sai sót thường gặp

**Chỉ kiểm tra job chạy thành công:** Job không báo lỗi không chứng minh dữ liệu đúng. Hãy đối soát số lượng, khóa, giá trị và invariant.

**Chỉ so sánh tổng số bản ghi:** Tổng bằng nhau vẫn có thể có bản ghi mất và bản ghi trùng. Hãy so sánh theo khóa và nhóm nghiệp vụ.

**Bỏ qua dữ liệu lịch sử không còn phổ biến:** Mã trạng thái cũ hoặc định dạng cũ có thể vẫn tồn tại. Hãy lấy mẫu từ nhiều thời kỳ và phiên bản.

**Đồng nhất null với chuỗi rỗng:** Hai trạng thái có thể mang ý nghĩa khác nhau. Hãy xác định quy tắc nguồn và đích.

**Tự đặt default cho dữ liệu thiếu:** Default không có căn cứ có thể tạo dữ liệu sai. Hãy dùng quy tắc được phê duyệt hoặc quarantine.

**Không kiểm tra precision của tiền:** Giá trị có thể bị làm tròn hoặc sai đơn vị. Hãy dùng decimal và đối soát theo tiền tệ.

**Không kiểm tra timezone:** Timestamp có thể lệch giờ hoặc đổi ngày. Hãy xác định timezone nguồn và test ở các mốc biên.

**Bỏ qua quan hệ khóa ngoại:** Bảng đích có thể đủ số dòng nhưng liên kết sai. Hãy xác minh mapping ID và referential integrity.

**Không test retry và chạy lại:** Job bị restart có thể tạo duplicate hoặc cộng tác động lần hai. Hãy kiểm tra idempotency.

**Không giữ dấu vết quarantine:** Bản ghi lỗi có thể mất khỏi quy trình. Hãy lưu ID, lý do và khả năng xử lý lại.

**Rollback nhưng không tính dữ liệu mới phát sinh:** Khôi phục snapshot có thể làm mất cập nhật sau snapshot. Hãy xác định cách phát lại hoặc đối soát delta.

**Cutover trước khi đối soát:** Ứng dụng mới có thể đọc dữ liệu thiếu hoặc sai. Hãy đặt điều kiện cutover dựa trên bằng chứng.

**Chỉ test dữ liệu nhỏ:** Một migration đúng trên vài bản ghi vẫn có thể lỗi ở ranh giới batch, timeout hoặc khối lượng lớn. Hãy bổ sung test scale và recovery.

**Không giữ bản đồ ID:** ID mới không thể truy ngược về nguồn, gây khó điều tra và đối soát. Hãy lưu mapping có tính duy nhất và được bảo vệ.

**Không kiểm tra quyền sau chuyển đổi:** Dữ liệu có thể gắn sai tenant hoặc owner. Hãy test quyền truy cập bằng nhiều tài khoản và phạm vi.

## 21. Quy trình thiết kế test cho migration

Có thể áp dụng quy trình sau:

1. **Xác định phạm vi:** liệt kê nguồn, đích, phiên bản và dữ liệu nằm trong migration.
2. **Đọc hợp đồng mapping:** ghi quy tắc cho từng trường và quan hệ.
3. **Xác định bất biến:** chọn thuộc tính nghiệp vụ phải được bảo toàn.
4. **Phân loại dữ liệu nguồn:** chuẩn, thiếu, null, empty, biên, trùng và lỗi lịch sử.
5. **Tạo fixture:** dùng dữ liệu nhỏ có expected result rõ ràng.
6. **Kiểm tra transform:** viết test cho copy, conversion, lookup, normalization và derivation.
7. **Kiểm tra quan hệ:** xác minh khóa chính, khóa ngoại, tenant và quan hệ nhiều-nhiều.
8. **Thiết kế reconciliation:** xác định count, aggregate, ID set và checksum cần so sánh.
9. **Kiểm tra batch:** bao phủ ranh giới, phân trang, song song và lỗi một phần.
10. **Kiểm tra retry:** xác minh idempotency, checkpoint và resume.
11. **Kiểm tra recovery:** diễn tập backup, rollback hoặc forward-fix.
12. **Kiểm tra cutover:** xác minh snapshot, delta, writer, reader và source of truth.
13. **Kiểm tra bảo mật:** xác minh owner, tenant, quyền và dữ liệu nhạy cảm.
14. **Chạy rehearsal:** dùng dữ liệu và cấu hình đại diện cho quy trình thật.
15. **Lưu bằng chứng:** liên kết kết quả với mapping, requirement, migration version và rủi ro.

### 21.1. Mẫu test case migration

| Trường | Nội dung |
|---|---|
| Test ID | Mã test |
| Requirement / Mapping ID | Quy tắc nguồn |
| Migration version | Phiên bản job hoặc script |
| Source dataset | Fixture hoặc snapshot |
| Source key | Khóa bản ghi nguồn |
| Transformation | Quy tắc chuyển đổi |
| Target key | Khóa bản ghi đích |
| Preconditions | Trạng thái và dependency |
| Expected result | Giá trị hoặc invariant |
| Reconciliation | Count, aggregate hoặc ID mapping |
| Failure policy | Retry, quarantine hoặc stop |
| Recovery | Cách resume hoặc rollback |
| Evidence | Log, mapping, output và report |

## 22. Checklist trước khi nghiệm thu migration

- Phạm vi nguồn và đích đã được xác định chưa?
- Mọi trường nguồn có mapping hoặc quyết định loại trừ rõ ràng chưa?
- Các mã trạng thái lịch sử đã được xử lý đầy đủ chưa?
- Absent, null, empty và sentinel có được phân biệt chưa?
- Type conversion và precision có expected result không?
- Unicode, locale và timezone đã được kiểm tra chưa?
- Primary key, foreign key và unique constraint có hợp lệ không?
- Có kiểm tra duplicate và dữ liệu mồ côi không?
- Count và aggregate có đối soát được không?
- Mỗi bản ghi nguồn có trạng thái kết thúc không?
- Quarantine có lưu lý do và ID nguồn không?
- Batch boundary, pagination và concurrency đã được kiểm tra chưa?
- Retry và chạy lại có idempotent không?
- Checkpoint và resume có hoạt động sau gián đoạn không?
- Backup, rollback hoặc forward-fix đã được diễn tập chưa?
- Snapshot và delta có tránh bỏ sót cập nhật không?
- Ứng dụng cũ và mới có tương thích trong giai đoạn chuyển tiếp không?
- Quyền owner và tenant có được giữ đúng không?
- Log và báo cáo có bảo vệ dữ liệu nhạy cảm không?
- Cutover có điều kiện dựa trên reconciliation và bằng chứng không?
- Regression test có giữ lại lỗi migration đã phát hiện không?

## Kết luận

Thiết kế test cho migration cần xác minh cả giá trị dữ liệu và ý nghĩa nghiệp vụ sau chuyển đổi. Người kiểm thử phải bắt đầu từ hợp đồng mapping, phân loại dữ liệu nguồn, tạo fixture có expected result, kiểm tra chuyển đổi kiểu và quan hệ, rồi đối soát count, khóa, aggregate và invariant. Các tình huống batch, retry, quarantine, rollback, delta sync và cutover cần được kiểm tra riêng vì chúng có thể làm mất hoặc nhân đôi dữ liệu dù từng phép mapping đơn lẻ vẫn đúng. Khi mọi bản ghi có trạng thái xử lý, bằng chứng và liên kết tới quy tắc nguồn, nhóm có thể đánh giá migration dựa trên tính đầy đủ, tính toàn vẹn và khả năng phục hồi thay vì chỉ dựa vào việc job kết thúc thành công.
