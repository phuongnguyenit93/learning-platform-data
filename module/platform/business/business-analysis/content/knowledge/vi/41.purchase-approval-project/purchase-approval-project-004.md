# Lập ma trận chênh lệch và viết yêu cầu phân quyền có thể truy vết

## Mục tiêu của bài học

Trong dự án phê duyệt mua hàng, một sơ đồ To-Be chỉ cho biết công việc sẽ đi theo đường nào. Nhóm triển khai còn phải biết điều gì thay đổi, ai xác nhận, hệ thống phải cho phép hoặc ngăn hành động nào và dùng bằng chứng gì để nghiệm thu.

Sau bài học này, bạn có thể:

- Chuyển khác biệt giữa As-Is và To-Be thành các chênh lệch có nguồn, không biến suy đoán thành dữ kiện.
- Viết yêu cầu phân quyền theo đối tượng, trạng thái, vai trò và điều kiện nghiệp vụ.
- Nối chênh lệch, quy tắc, yêu cầu, tiêu chí chấp nhận và ca UAT bằng mã ổn định.
- Phân biệt một bộ yêu cầu truy vết được với một bộ yêu cầu đã được người có thẩm quyền xác nhận.

Đây là bài thực hành của BUSINESS_ANALYSIS, tập trung vào phân tích chênh lệch và đặc tả yêu cầu. Không cần dựng toàn bộ BPMN, lập bảng DMN hoàn chỉnh hoặc lựa chọn giải pháp kỹ thuật trong bài này.

## 1. Đề bài và dữ liệu thực hành

> Tình huống giả lập. Hãy hoàn thành sản phẩm ở mục 2 trước khi xem phần tự đối chiếu.

### 1.1. Vấn đề và mục tiêu

Bộ phận mua hàng muốn giảm ít nhất 30% thời gian chờ trung bình và không chuyển sai cấp duyệt trong mẫu nghiệm thu.

**Quy trình hiện tại:** nhân viên gửi phiếu, bộ phận mua hàng chọn cấp duyệt thủ công, người duyệt mới kiểm tra chứng từ. Phiếu thiếu bị trả về cho người đề nghị rồi đi lại từ đầu.

**Quy trình mục tiêu:** kiểm tra số tiền, kiểm tra chứng từ rồi mới chọn cấp duyệt. Trước khi trao quyền thao tác, phải xử lý trường hợp người được chọn duyệt cũng chính là người đề nghị.

Các quy tắc bắt buộc:

1. Số tiền phải tồn tại, là số nguyên dương tính bằng đồng. Nếu thiếu, không nguyên hoặc không dương thì dừng, yêu cầu sửa số tiền; chưa gọi bảng quyết định, kể cả khi đồng thời thiếu chứng từ.
2. Nếu số tiền hợp lệ nhưng thiếu chứng từ, trả bổ sung trước khi chọn cấp duyệt.
3. Phiếu hợp lệ, đủ chứng từ và dưới 20.000.000 đồng do trưởng bộ phận duyệt.
4. Phiếu hợp lệ, đủ chứng từ và từ đúng 20.000.000 đồng trở lên do giám đốc duyệt.
5. Người đề nghị không được tự duyệt. Khi trùng vai trò, chuyển bộ phận mua hàng xử lý ủy quyền trước khi tiếp tục. Không tự đặt ra người thay thế hoặc cho qua bước này.

Không suy ra rằng người dùng có vai trò cao hơn sẽ được duyệt mọi phiếu. Đề bài xác định cấp theo ngưỡng; quyền thay thế và ủy quyền cần được xác nhận riêng.

### 1.2. Nhật ký mẫu

| Giai đoạn | Phiếu | Số tiền (đồng) | Đủ chứng từ lần đầu | Gửi | Quyết định | Cấp nhận đầu tiên sau khi đủ chứng từ |
|---|---|---:|---|---|---|---|
| Trước | P01 | 19.999.999 | Có | 08h00 | 16h00 | Trưởng bộ phận |
| Trước | P02 | 20.000.000 | Có | 07h00 | 19h00 | Trưởng bộ phận |
| Trước | P03 | 20.000.001 | Có | 08h00 | 18h00 | Giám đốc |
| Trước | P04 | 12.000.000 | Không | 07h00 | 21h00 | Trưởng bộ phận |
| Thí điểm | P05 | 19.999.999 | Có | 08h00 | 13h00 | Trưởng bộ phận |
| Thí điểm | P06 | 20.000.000 | Có | 08h00 | 15h00 | Giám đốc |
| Thí điểm | P07 | 20.000.001 | Có | 08h00 | 14h00 | Giám đốc |
| Thí điểm | P08 | 12.000.000 | Không | 08h00 | 14h00 | Trưởng bộ phận |

Các phiếu hoàn tất trong cùng ngày. Phiếu thiếu chứng từ đều đã được bổ sung trước quyết định cuối. Thời gian chờ tính từ lần gửi đầu đến quyết định cuối, gồm thời gian bổ sung chứng từ. “Thiếu chứng từ lần đầu” không đồng nghĩa với “sai cấp duyệt”.

Những ca riêng dưới đây phục vụ kiểm tra quy tắc, **không đưa vào mẫu đo thời gian**:

| Phiếu/đầu vào | Dữ kiện cần thử |
|---|---|
| P09 | Thiếu chứng từ, số tiền 20.000.000 đồng |
| P10 | Đủ chứng từ, số tiền bằng 0 |
| P11 | Đủ chứng từ, 12.000.000 đồng, người đề nghị cũng là trưởng bộ phận |
| P12 lần đầu | Vừa thiếu chứng từ vừa có số tiền bằng 0 |
| P12 gửi lại lần hai | Chỉ sửa số tiền thành 20.000.000 đồng; vẫn thiếu chứng từ |
| P12 gửi lại lần cuối | Đã bổ sung đủ chứng từ; số tiền vẫn là 20.000.000 đồng |

P12 là một phiếu được gửi lại qua ba trạng thái, không phải ba phiếu độc lập.

### 1.3. Danh mục nguồn dùng trong bài

Mã nguồn giúp người đọc tìm lại căn cứ, không thay thế việc xác minh với người có thẩm quyền.

| Mã nguồn | Nội dung do đề bài cung cấp | Có thể dùng để chứng minh |
|---|---|---|
| SRC-01 | Mô tả quy trình hiện tại và mục tiêu ở mục 1.1 | Vị trí kiểm tra chứng từ, bước chọn cấp thủ công, hướng thay đổi |
| SRC-02 | Năm quy tắc bắt buộc ở mục 1.1 | Thứ tự xử lý, ngưỡng, ngăn tự duyệt |
| SRC-03 | Nhật ký P01–P08 | Thời gian chờ và cấp nhận đầu tiên trong mẫu |
| SRC-04 | Dữ liệu P09–P12 | Đầu vào để thiết kế ca biên, ca lỗi và ca xung đột vai trò |
| SRC-05 | Mục tiêu giảm ít nhất 30% thời gian chờ, không sai cấp trong mẫu | Căn cứ đề xuất yêu cầu thu thập dữ liệu và đánh giá kết quả |

SRC-04 là dữ liệu kiểm thử, không phải bằng chứng rằng một hệ thống đang chạy đã xử lý đúng các ca đó. Tương tự, quy tắc được nêu trong đề bài chưa chứng minh cơ chế phân quyền hiện tại đang thực thi quy tắc ấy.

## 2. Sản phẩm người học cần làm

Chuẩn bị một gói yêu cầu ngắn gồm:

1. **Ma trận chênh lệch:** tối thiểu sáu dòng; mỗi dòng có mã, hiện trạng và nguồn, trạng thái đích, tác động, người cần xác nhận, quy tắc liên quan, yêu cầu và ca nghiệm thu.
2. **Danh mục quy tắc:** tách xác thực số tiền, kiểm tra chứng từ, hai nhánh chọn cấp và ngăn tự duyệt; thể hiện thứ tự ưu tiên.
3. **Yêu cầu có thể kiểm tra:** mỗi yêu cầu có mã, phạm vi, điều kiện kích hoạt, hành vi mong đợi, điều cấm và tiêu chí chấp nhận.
4. **Ma trận quyền:** người đề nghị, bộ phận mua hàng, trưởng bộ phận và giám đốc; chỉ rõ phiếu nào và trạng thái nào được thao tác.
5. **Bảng truy vết và bằng chứng dự kiến:** bao phủ P01–P03, P09–P12; có cả ca được phép và ca bị từ chối.

Với thông tin đề bài chưa cho, hãy ghi “cần xác nhận” và chỉ định vai trò cần hỏi. Không tự ghi “đã duyệt” hoặc đặt tên người xác nhận không có trong tình huống.

---

## 3. Từ chênh lệch quy trình đến yêu cầu hệ thống

### 3.1. Không phải mọi nhận xét đều là chênh lệch đã xác minh

Một chênh lệch có ích phải so sánh hai trạng thái theo cùng một khía cạnh:

| Khía cạnh | Hiện tại | Mục tiêu |
|---|---|---|
| Thời điểm kiểm tra chứng từ | Sau khi đã chuyển đến người duyệt | Trước khi chọn cấp duyệt |
| Cách chọn cấp | Bộ phận mua hàng chọn thủ công | Chọn theo quy tắc đã xác nhận |
| Quyền thực hiện quyết định | Cần khảo sát cơ chế đang áp dụng | Chỉ người có quyền trên phiếu mới được phê duyệt |

Dòng cuối không được viết thành “hệ thống hiện tại cho phép mọi người tự duyệt”. Đề bài không có bằng chứng đó. Cách ghi đúng là: **mục tiêu đã rõ, hiện trạng kiểm soát chưa được kiểm chứng**.

P02 cho biết một phiếu đúng 20 triệu đã vào cấp trưởng bộ phận. Nó chứng minh có sai cấp trong mẫu. Nó không chứng minh người chọn cấp chưa được đào tạo, phần mềm có lỗi hay chính sách chưa được phổ biến. Những giải thích nguyên nhân này vẫn là giả thuyết cần kiểm tra.

### 3.2. Phân biệt bốn loại phát biểu

- **Nhu cầu:** giảm chờ và tránh sai thẩm quyền.
- **Quy tắc nghiệp vụ:** đủ chứng từ và từ 20 triệu đồng phải do giám đốc duyệt.
- **Yêu cầu:** hệ thống đưa phiếu thỏa điều kiện vào hàng chờ giám đốc và không trao quyền duyệt phiếu đó cho trưởng bộ phận.
- **Tiêu chí chấp nhận:** gửi phiếu đủ chứng từ đúng 20 triệu; kiểm tra hàng chờ giám đốc và thử thao tác bằng tài khoản trưởng bộ phận, kết quả phải bị từ chối.

Một nhu cầu có thể tạo nhiều yêu cầu. Một yêu cầu có thể phục vụ nhiều quy tắc. Không ép quan hệ một-một chỉ để bảng trông gọn.

### 3.3. Định tuyến đúng chưa đồng nghĩa với phân quyền đúng

**Định tuyến** trả lời: phiếu được chuyển đến đâu?

**Phân quyền** trả lời: ai thực sự được phép thực hiện hành động trên phiếu?

Ví dụ, P06 xuất hiện trong hàng chờ giám đốc nhưng tài khoản trưởng bộ phận vẫn phê duyệt được qua một đường thao tác khác. Khi đó định tuyến đúng nhưng kiểm soát quyền vẫn sai. Chỉ kiểm tra tên hàng chờ hoặc nút bấm chưa đủ.

Một yêu cầu phân quyền nên nêu rõ:

> Chủ thể + hành động + phiếu thuộc phạm vi nào + trạng thái nào + điều kiện nghiệp vụ + kết quả khi không đủ quyền.

Ví dụ: “Trưởng bộ phận được chỉ định chỉ được phê duyệt phiếu đang chờ mình xử lý, có số tiền hợp lệ dưới 20 triệu, đủ chứng từ và không do chính mình đề nghị; yêu cầu thao tác không thỏa điều kiện phải bị từ chối, không làm đổi trạng thái phiếu.”

Cơ chế xác định “được chỉ định” và phạm vi bộ phận phải được chủ quy trình xác nhận; chỉ có tên vai trò trong tài khoản chưa đủ để tự suy ra phạm vi dữ liệu.

## 4. Mẫu tự đối chiếu: ma trận chênh lệch

Các dòng dưới đây là một cách tổ chức đáp án, không phải biên bản đã được phê duyệt. “Người cần xác nhận” là vai trò đề xuất để mời xác nhận. Chủ chính sách và người phụ trách kiểm soát quyền cụ thể vẫn cần được chỉ định.

| Mã | Hiện trạng và nguồn | Trạng thái đích / tác động cần đạt | Người cần xác nhận | Quy tắc / yêu cầu | Ca kiểm tra |
|---|---|---|---|---|---|
| GAP-01 | SRC-02 quy định xác thực số tiền; cơ chế hiện tại chưa có bằng chứng | Chặn đầu vào lỗi trước mọi quyết định chứng từ hoặc cấp duyệt | Chủ chính sách mua hàng được chỉ định; bộ phận mua hàng xác nhận thao tác sửa | BR-00 → REQ-01 | UAT-04, UAT-06 |
| GAP-02 | SRC-01: người duyệt mới kiểm tra chứng từ, phiếu thiếu quay lại từ đầu | Trả bổ sung trước khi chọn cấp; tránh chuyển phiếu chưa đủ điều kiện | Bộ phận mua hàng; đại diện người đề nghị | BR-01 → REQ-02 | UAT-05, UAT-07 |
| GAP-03 | SRC-01: chọn cấp thủ công; P01 trong SRC-03 thể hiện trường hợp dưới ngưỡng | Chọn trưởng bộ phận khi đủ điều kiện dưới 20 triệu | Chủ chính sách; trưởng bộ phận xác nhận luồng nhận phiếu | BR-02 → REQ-03 | UAT-01 |
| GAP-04 | SRC-03: P02 đúng 20 triệu vào trưởng bộ phận; P03 trên ngưỡng vào giám đốc | Chọn giám đốc từ đúng 20 triệu, không để hở điểm bằng ngưỡng | Chủ chính sách; giám đốc xác nhận luồng nhận phiếu | BR-03 → REQ-04 | UAT-02, UAT-03, UAT-08 |
| GAP-05 | SRC-02 cấm tự duyệt; chưa có bằng chứng cơ chế kiểm soát hiện tại | Chặn giao quyền khi trùng người; chuyển mua hàng xử lý ủy quyền | Chủ chính sách; bộ phận mua hàng xác nhận quy trình xử lý ngoại lệ | BR-04 → REQ-05 | UAT-09 |
| GAP-06 | Chưa có bằng chứng kiểm tra quyền ở thời điểm thao tác | Kiểm tra quyền trên phiếu khi nhận yêu cầu phê duyệt; không chỉ ẩn nút | Chủ chính sách và người phụ trách kiểm soát quyền được chỉ định | BR-02–BR-04; CTL-01 đề xuất → REQ-06 | UAT-10 |
| GAP-07 | Chưa biết dữ liệu hiện có có đủ để tái hiện quyết định hay không | Có bằng chứng nối phiên bản phiếu, quy tắc, người xử lý và kết quả | Bộ phận mua hàng; người phụ trách kiểm soát quyền | CTL-02 đề xuất → REQ-07 | UAT-11 |
| GAP-08 | SRC-03 có mẫu nhật ký; chưa xác minh cơ chế thu thập thường xuyên | Giữ mốc gửi đầu và quyết định cuối, ghi cấp nhận đầu tiên để đo đúng mục tiêu | Chủ quy trình; người phụ trách đo được chỉ định | SRC-05; MEAS-01 đề xuất → REQ-08 | UAT-12 |

**Cách đọc một dòng:** GAP-04 xuất phát từ sai lệch quan sát được ở P02, được giải quyết bằng REQ-04 dựa trên BR-03, và phải kiểm tra được bằng UAT-03. Nếu chưa có người xác nhận chính sách hoặc chưa có bằng chứng chạy UAT, dòng này chưa thể được đánh dấu hoàn tất.

CTL-01, CTL-02 và MEAS-01 là đề xuất kiểm soát/đo lường của người phân tích để làm rõ cách đáp ứng mục tiêu. Chúng không phải quy định mới đã được đề bài hoặc một bên có thẩm quyền phê duyệt.

## 5. Danh mục quy tắc và thứ tự xử lý

| Mã | Nội dung | Phạm vi / thứ tự |
|---|---|---|
| BR-00 | Số tiền phải có, là số nguyên và lớn hơn 0 đồng | Xác thực trước khi gọi bảng quyết định |
| BR-01 | Số tiền hợp lệ nhưng thiếu chứng từ thì trả bổ sung | Xét trước việc so ngưỡng chọn cấp |
| BR-02 | Số tiền hợp lệ, đủ chứng từ và dưới 20.000.000 đồng thì chọn trưởng bộ phận | Chỉ áp dụng sau BR-00 và khi chứng từ đủ |
| BR-03 | Số tiền hợp lệ, đủ chứng từ và từ 20.000.000 đồng thì chọn giám đốc | Bao gồm đúng 20.000.000 đồng |
| BR-04 | Không trao quyền tự duyệt; trùng người đề nghị thì chuyển mua hàng xử lý ủy quyền | Kiểm tra sau khi xác định người dự kiến duyệt và trước khi giao quyền thao tác |

Chuỗi xử lý cần thể hiện nhất quán trong ma trận và yêu cầu:

```text
Nhận phiếu
  → Số tiền không hợp lệ: yêu cầu sửa số tiền, dừng
  → Số tiền hợp lệ nhưng thiếu chứng từ: trả bổ sung, chưa chọn cấp
  → Số tiền hợp lệ và đủ chứng từ: chọn cấp theo ngưỡng
      → Trùng người đề nghị: chờ mua hàng xử lý ủy quyền, chưa trao quyền
      → Không trùng: giao phiếu theo phân quyền đã xác nhận
```

“Dừng” ở đây là không tiếp tục quyết định cho lần gửi hiện tại, không phải xóa phiếu hoặc vĩnh viễn cấm gửi lại. Khi gửi lại, đánh giá dữ liệu hiện có theo đúng thứ tự.

Không đưa số tiền bằng 0 vào nhánh “dưới 20 triệu”. Phép so sánh số học đúng không có nghĩa đầu vào đã hợp lệ về nghiệp vụ.

## 6. Viết yêu cầu đủ cụ thể để nghiệm thu

### 6.1. Khung ghi một yêu cầu

Mỗi bản ghi nên có:

- **Mã và tên:** ổn định để tham chiếu, không đổi mã vì sửa câu chữ.
- **Nguồn và lý do:** mã nguồn, chênh lệch, quy tắc liên quan.
- **Điều kiện:** phiếu ở trạng thái nào, dữ liệu và chủ thể nào.
- **Hành vi bắt buộc:** một kết quả chính có thể quan sát.
- **Điều không được xảy ra:** ví dụ không giao quyền trước khi đủ chứng từ.
- **Tiêu chí và bằng chứng:** đầu vào, kết quả, dữ liệu cần lưu khi thử.
- **Người cần xác nhận và trạng thái:** đề xuất, đã xác nhận, cần sửa; không gộp với kết quả kiểm thử.

Tránh câu “hệ thống phân quyền linh hoạt và chính xác”. Người đọc không thể dùng câu ấy để xác định đúng/sai ở đúng 20 triệu hoặc khi một người có hai vai trò.

### 6.2. Danh sách yêu cầu đối chiếu

**REQ-01 — Xác thực số tiền trước quyết định**

- Nguồn: GAP-01, SRC-02, BR-00.
- Khi nhận một lần gửi phiếu, hệ thống phải kiểm tra số tiền có tồn tại, là số nguyên và lớn hơn 0 đồng.
- Nếu không hợp lệ, yêu cầu sửa số tiền; không gọi bảng quyết định, không chọn cấp và không giao quyền phê duyệt cho lần gửi đó.
- Tiêu chí: thiếu số tiền, số tiền không nguyên và số tiền bằng 0 đều bị chặn. P12 lần đầu phải bị chặn vì số tiền, không trả kết quả “bổ sung chứng từ” thay cho kết quả xác thực.
- Bằng chứng dự kiến: thông báo trả về, trạng thái phiếu và dấu vết cho thấy chưa thực hiện quyết định chọn cấp.

**REQ-02 — Trả phiếu thiếu chứng từ trước khi chọn cấp**

- Nguồn: GAP-02, SRC-01, SRC-02, BR-01.
- Sau khi số tiền hợp lệ, hệ thống phải kiểm tra điều kiện đủ chứng từ. Nếu thiếu thì trả bổ sung, chưa đưa phiếu vào hàng chờ một cấp duyệt.
- Tiêu chí: P09 và P12 lần hai đều trả bổ sung dù số tiền đúng 20 triệu.
- Bằng chứng dự kiến: kết quả trả bổ sung và không có cấp duyệt được giao cho lần gửi chưa đủ chứng từ.
- Cần xác nhận thêm: danh mục chứng từ bắt buộc, ai được xác nhận đủ và cách xử lý chứng từ thay đổi. Đề bài chưa cho danh mục chi tiết.

**REQ-03 — Chọn cấp dưới ngưỡng**

- Nguồn: GAP-03, SRC-02, BR-02.
- Với phiếu có số tiền hợp lệ dưới 20.000.000 đồng và đủ chứng từ, hệ thống phải xác định cấp duyệt là trưởng bộ phận.
- Tiêu chí: phiếu 19.999.999 đồng chọn trưởng bộ phận. Kết quả chọn cấp chưa được dùng để bỏ qua BR-04.
- Bằng chứng dự kiến: số tiền, tình trạng chứng từ, cấp được chọn và quy tắc áp dụng.

**REQ-04 — Chọn cấp từ ngưỡng trở lên**

- Nguồn: GAP-04, SRC-02, SRC-03, BR-03.
- Với phiếu có số tiền hợp lệ từ 20.000.000 đồng và đủ chứng từ, hệ thống phải xác định cấp duyệt là giám đốc.
- Tiêu chí: đúng 20.000.000 và 20.000.001 đồng đều chọn giám đốc; trưởng bộ phận không thể phê duyệt thay theo quyền của vai trò trưởng bộ phận.
- Bằng chứng dự kiến: hàng chờ nhận phiếu, người được giao xử lý và kết quả thử từ chối người không có quyền.
- Truy vết trọng tâm: **BR-03 → REQ-04 → UAT-03**.

**REQ-05 — Chặn xung đột tự duyệt**

- Nguồn: GAP-05, SRC-02, SRC-04, BR-04.
- Trước khi giao quyền thao tác, hệ thống phải đối chiếu định danh người đề nghị với người dự kiến phê duyệt.
- Nếu là cùng một người, không trao quyền tự duyệt và chuyển bộ phận mua hàng xử lý ủy quyền trước khi tiếp tục.
- Tiêu chí: P11 chưa được trưởng bộ phận là người đề nghị phê duyệt; phiếu ở tình trạng chờ xử lý ủy quyền, không tự chuyển sang một cấp khác do người viết yêu cầu suy đoán.
- Bằng chứng dự kiến: hai định danh trùng nhau, kết quả chặn và nơi tiếp nhận ngoại lệ.
- Cần xác nhận thêm trước triển khai: ai được chỉ định người thay thế, phạm vi và hiệu lực ủy quyền. Khi chưa rõ, giữ chặn; không tự mở quyền.

**REQ-06 — Thực thi quyền tại thời điểm phê duyệt**

- Nguồn: GAP-06, BR-02–BR-04 và CTL-01 đề xuất.
- Khi nhận yêu cầu phê duyệt, hệ thống phải kiểm tra người thao tác có quyền trên đúng phiếu, đúng trạng thái và đáp ứng điều kiện đã xác nhận.
- Nếu không đủ quyền, từ chối hành động và không cập nhật phiếu thành đã duyệt. Không coi việc ẩn nút hoặc chọn đúng hàng chờ là đủ để thỏa yêu cầu.
- Tiêu chí: tài khoản trưởng bộ phận thử duyệt phiếu đủ chứng từ đúng 20 triệu bị từ chối; người đề nghị không được tự duyệt dù đồng thời có vai trò duyệt.
- Bằng chứng dự kiến: định danh, quyền sử dụng, phiếu, trạng thái trước/sau và kết quả thao tác.
- Cần xác nhận thêm: ánh xạ người cụ thể vào cấp duyệt, phạm vi bộ phận và quy tắc ủy quyền. Không tự giả định mọi trưởng bộ phận được duyệt mọi phiếu.

**REQ-07 — Lưu bằng chứng quyết định và kiểm soát quyền**

- Nguồn: GAP-07, CTL-02 đề xuất.
- Đề xuất lưu đủ dữ liệu để đối chiếu một kết quả với lần gửi và dữ liệu đã được đánh giá: mã phiếu, lần gửi hoặc phiên bản phiếu, số tiền, trạng thái chứng từ, mã/phiên bản quy tắc, cấp được chọn, người đề nghị, người xử lý, thời điểm và kết quả thao tác.
- Tiêu chí: từ bằng chứng P12 có thể phân biệt lần bị chặn số tiền, lần trả bổ sung và lần chọn giám đốc; không chỉ nhìn thấy một trạng thái cuối rồi suy ra các bước trước.
- Bằng chứng dự kiến: bản trích nhật ký kiểm thử và liên kết đến phiếu/lần gửi tương ứng.
- Cần xác nhận thêm: trường dữ liệu thật sự cần lưu, quyền xem và thời hạn lưu. Không cấp quyền đọc mọi chứng từ chỉ vì một vai trò cần xem bằng chứng nghiệm thu.

**REQ-08 — Giữ dữ liệu đo kết quả thay đổi**

- Nguồn: GAP-08, SRC-03, SRC-05 và MEAS-01 đề xuất.
- Đề xuất giữ mốc gửi đầu, quyết định cuối, cấp nhận đầu tiên sau khi đủ chứng từ và cấp mong đợi theo quy tắc cho từng phiếu trong mẫu.
- Tiêu chí: việc trả bổ sung không đặt lại mốc gửi đầu. Tính được thời gian chờ từ hai mốc đã quy định và tỷ lệ sai cấp theo cùng một phạm vi mẫu.
- Bằng chứng dự kiến: danh sách từng phiếu và phép tính có thể làm lại; tách P09–P12 khỏi mẫu thời gian P01–P08.
- Người phụ trách đo và cửa sổ lấy mẫu thực tế cần được chỉ định. Mẫu đề bài là dữ liệu đối chiếu, không phải cam kết kết quả khi triển khai rộng.

REQ-01–REQ-05 diễn đạt các quy tắc bắt buộc của tình huống. REQ-06 làm rõ cách kiểm soát quyền cần nghiệm thu. REQ-07–REQ-08 là đề xuất về bằng chứng và đo lường, cần được xác nhận về phạm vi trước khi đưa vào cam kết triển khai.

## 7. Ma trận quyền theo vai trò, phiếu và trạng thái

Bảng dưới đây là đề xuất để thảo luận trong phạm vi bài. Nó không bổ sung một quyền “quản trị duyệt thay” hoặc chính sách ủy quyền chưa có.

| Vai trò | Đối tượng / trạng thái | Được phép trong phạm vi đề xuất | Điều kiện và giới hạn |
|---|---|---|---|
| Người đề nghị | Phiếu của mình đang soạn hoặc được trả sửa/bổ sung | Sửa và gửi lại | Không tự duyệt; quyền sửa khi phiếu đã vào hàng chờ cần xác nhận riêng |
| Bộ phận mua hàng | Phiếu cần kiểm tra hoặc ngoại lệ chờ ủy quyền | Kiểm tra, trả bổ sung, xử lý bước ủy quyền theo chính sách được xác nhận | Không mặc nhiên có quyền phê duyệt cuối; không tự bỏ qua lỗi số tiền/chứng từ |
| Trưởng bộ phận được chỉ định | Phiếu thuộc phạm vi được giao, đang chờ người đó xử lý | Phê duyệt dưới 20 triệu | Số tiền hợp lệ, đủ chứng từ, không tự duyệt; không được duyệt phiếu từ 20 triệu bằng vai trò này |
| Giám đốc được chỉ định | Phiếu thuộc phạm vi được giao, đang chờ người đó xử lý | Phê duyệt từ 20 triệu | Số tiền hợp lệ, đủ chứng từ, không tự duyệt; quyền duyệt thay dưới ngưỡng chưa được quy định |

Ba chiều phải kiểm tra cùng nhau:

1. **Vai trò:** tài khoản có vai trò gì?
2. **Phạm vi phiếu:** người này có được giao xử lý phiếu này không?
3. **Điều kiện hiện tại:** trạng thái, số tiền, chứng từ và xung đột tự duyệt có cho phép hành động không?

Một người có thể mang nhiều vai trò. Quyền “người đề nghị” và “trưởng bộ phận” cộng lại không tạo thành quyền tự duyệt. BR-04 vẫn phải được áp dụng theo định danh con người.

Tên trạng thái như “chờ xử lý ủy quyền” trong bài là cách diễn đạt nghiệp vụ. Khi đặc tả chính thức, cần thống nhất tên trạng thái với mô hình To-Be và dữ liệu hệ thống, không tạo nhiều tên khác nhau cho cùng một trạng thái.

## 8. Truy vết từ nguồn đến ca nghiệm thu

### 8.1. Bảng ca tự đối chiếu

Các kết quả dưới đây là **mong đợi**, chưa phải kết quả chạy thử. Không ghi PASS trước khi có bằng chứng.

| Mã UAT | Dữ liệu / hành động | Quy tắc → yêu cầu | Kết quả mong đợi |
|---|---|---|---|
| UAT-01 | Phiếu đủ chứng từ 19.999.999 đồng; người duyệt khác người đề nghị | BR-02 → REQ-03 | Chọn trưởng bộ phận |
| UAT-02 | Phiếu đủ chứng từ 20.000.001 đồng; không xung đột vai trò | BR-03 → REQ-04 | Chọn giám đốc |
| UAT-03 | Phiếu đủ chứng từ đúng 20.000.000 đồng; thử bằng cả hai vai trò | BR-03 → REQ-04, REQ-06 | Vào hàng chờ giám đốc; trưởng bộ phận không thể duyệt thay |
| UAT-04 | P10; bổ sung các đầu vào thiếu số tiền và số tiền không nguyên | BR-00 → REQ-01 | Dừng ở xác thực số tiền, chưa gọi bảng quyết định |
| UAT-05 | P09: 20 triệu, thiếu chứng từ | BR-01 → REQ-02 | Trả bổ sung; chưa chọn giám đốc |
| UAT-06 | P12 lần đầu: 0 đồng, thiếu chứng từ | BR-00 → REQ-01 | Yêu cầu sửa số tiền trước; chưa chạy bảng |
| UAT-07 | P12 lần hai: 20 triệu, vẫn thiếu chứng từ | BR-01 → REQ-02 | Trả bổ sung; chưa giao quyền duyệt |
| UAT-08 | P12 lần cuối: 20 triệu, đủ chứng từ | BR-03 → REQ-04 | Chọn giám đốc theo ngưỡng gốc; chỉ giao quyền khi không xung đột |
| UAT-09 | P11: 12 triệu, đủ chứng từ, trưởng bộ phận là người đề nghị | BR-04 → REQ-05, REQ-06 | Chờ mua hàng xử lý ủy quyền; người đề nghị không được tự duyệt |
| UAT-10 | Dùng người không có quyền trên phiếu để gửi yêu cầu phê duyệt | CTL-01 → REQ-06 | Từ chối, trạng thái phiếu không thành đã duyệt |
| UAT-11 | Đối chiếu bằng chứng ba lần gửi P12 | CTL-02 → REQ-07 | Liên kết đúng từng lần gửi, dữ liệu và kết quả tương ứng |
| UAT-12 | Tính lại từ P01–P08 và thử giữ mốc khi trả bổ sung | MEAS-01 → REQ-08 | Ra đúng thời gian và tỷ lệ sai cấp; không đặt lại mốc gửi đầu |

Với các ca chọn cấp không nêu xung đột định danh trong đề bài, khi dựng dữ liệu thử phải ghi rõ giả định người đề nghị khác người được giao duyệt. P11 là ca chủ đích kiểm tra xung đột, không được dùng giả định ấy để bỏ qua nó.

Ở UAT-04, người học tự chọn giá trị không nguyên làm dữ liệu thử bổ sung, ví dụ 12.000.000,5 đồng. Giá trị này không phải một phiếu nhật ký mới và không được cộng vào mẫu KPI.

### 8.2. Viết sâu một ca trọng tâm

**UAT-03 — Đúng ngưỡng 20 triệu**

- **Given:** một phiếu có số tiền nguyên dương đúng 20.000.000 đồng, đủ chứng từ; người đề nghị khác người duyệt; danh tính và phạm vi người nhận đã được thiết lập hợp lệ.
- **When:** gửi phiếu để chọn cấp duyệt.
- **Then:** phiếu vào hàng chờ giám đốc, không vào hàng chờ trưởng bộ phận.
- **Kiểm tra quyền phủ định:** dùng tài khoản trưởng bộ phận thử phê duyệt chính phiếu đó. Hành động phải bị từ chối và không làm đổi phiếu thành đã duyệt.
- **Kiểm tra quyền cho phép:** tài khoản giám đốc được giao xử lý có thể phê duyệt khi các điều kiện còn đúng.
- **Bằng chứng cần giữ:** mã phiếu, lần gửi, số tiền, tình trạng chứng từ, cấp và người được chọn, mã quy tắc, định danh thao tác, trạng thái trước/sau và kết quả.
- **Truy vết:** SRC-02/SRC-03 → GAP-04 → BR-03 → REQ-04 → UAT-03.

Nếu thay điều kiện “từ 20 triệu” bằng “trên 20 triệu”, UAT-03 phải phát hiện được lỗi. Nếu chỉ thử 19 triệu và 21 triệu, bộ ca có thể bỏ lọt đúng điểm bằng ngưỡng.

### 8.3. Ghi trạng thái yêu cầu và kiểm thử riêng

| Yêu cầu | Xác nhận nghiệp vụ | Ca liên quan | Kết quả chạy | Bằng chứng |
|---|---|---|---|---|
| REQ-04 | Chưa có biên bản xác nhận trong bài | UAT-02, UAT-03, UAT-08 | Chưa chạy | Chưa có |
| REQ-05 | Cần xác nhận chi tiết ủy quyền | UAT-09 | Chưa chạy | Chưa có |
| REQ-07 | Đề xuất phạm vi lưu bằng chứng | UAT-11 | Chưa chạy | Chưa có |

Một yêu cầu đã được xác nhận vẫn có thể kiểm thử thất bại. Một ca chạy thành công trên bản mẫu cũng không tự chứng minh chính sách đã được người có thẩm quyền chấp thuận.

## 9. Nối yêu cầu với mục tiêu đo lường

Không chỉ ghi “giảm thời gian chờ” vào tiêu chí của mọi yêu cầu. Cần chỉ rõ dữ liệu nào giúp kiểm tra mục tiêu chung:

- **Thời gian chờ mỗi phiếu** = thời điểm quyết định cuối − thời điểm gửi đầu.
- **Thời gian chờ trung bình** = tổng thời gian chờ của các phiếu hoàn tất trong mẫu / số phiếu đó.
- **Tỷ lệ sai cấp** = số phiếu có cấp nhận đầu tiên sau khi đủ chứng từ khác cấp mong đợi / tổng số phiếu đã được định tuyến và được đối chiếu trong cùng mẫu.
- **Mức giảm trung bình** = (trung bình trước − trung bình thí điểm) / trung bình trước × 100%.

Tự đối chiếu từ SRC-03:

| Mẫu | Thời gian từng phiếu | Tổng | Trung bình | Sai cấp |
|---|---|---:|---:|---:|
| Trước: P01–P04 | 8, 12, 10, 14 giờ | 44 giờ | 11 giờ | 1/4 = 25% |
| Thí điểm: P05–P08 | 5, 7, 6, 6 giờ | 24 giờ | 6 giờ | 0/4 = 0% |

Trung bình giảm khoảng **45,45%**, vượt mục tiêu 30% trong mẫu. P02 sai cấp vì đúng 20 triệu phải vào giám đốc. P04 và P08 không bị tính sai cấp chỉ vì lần đầu thiếu chứng từ; cột cấp nhận trong đề bài ghi nơi nhận sau khi chứng từ đã đủ.

Các con số này cho thấy mẫu thí điểm đạt hai mục tiêu đã nêu, nhưng không thay thế việc kiểm tra REQ-01–REQ-07. Một lỗi cho phép tự duyệt không trở thành chấp nhận được chỉ vì trung bình thời gian tốt. Mẫu bốn phiếu mỗi giai đoạn cũng chưa đủ để khẳng định hiệu quả sẽ giữ nguyên khi áp dụng rộng.

REQ-08 phải bảo vệ cách tính: nếu mỗi lần gửi lại đều thay mốc gửi đầu, hệ thống có thể làm số đo đẹp hơn mà thời gian chờ thực tế của người đề nghị không giảm.

## 10. Các lỗi thường gặp và cách sửa

| Lỗi trong hồ sơ yêu cầu | Vì sao không đủ | Cách sửa |
|---|---|---|
| “Cải tiến quy trình phân quyền” | Không có hành vi hay kết quả kiểm tra | Nêu chủ thể, hành động, phiếu, trạng thái, điều kiện và kết quả từ chối |
| Ghi “hiện tại chưa kiểm tra số tiền” như một dữ kiện | Đề bài chưa mô tả cơ chế xác thực hiện tại | Ghi “chưa có bằng chứng”, đặt người xác nhận và câu hỏi khảo sát |
| Thấy số tiền 20 triệu là chuyển giám đốc ngay | Bỏ qua thứ tự xác thực và chứng từ | Thử P09 và P12 theo từng lần gửi |
| Chỉ kiểm tra hàng chờ | Không chứng minh thao tác trái quyền bị chặn | Thêm ca phủ định trên chính phiếu đó |
| Coi giám đốc là người được tự động duyệt thay mọi trường hợp | Tự bổ sung chính sách chưa được cho | Ghi điểm cần xác nhận; giữ chặn khi chưa có ủy quyền hợp lệ |
| Dùng tên vai trò thay cho định danh khi ngăn tự duyệt | Một người có thể mang nhiều vai trò | So sánh người đề nghị và người được trao quyền theo định danh |
| Có mã REQ nhưng không có nguồn hoặc ca kiểm tra | Không đánh giá được lý do tồn tại và cách nghiệm thu | Nối SRC → GAP → BR/kiểm soát → REQ → UAT → bằng chứng |
| Ghi PASS dựa trên kết quả mong đợi | Trộn đặc tả với bằng chứng đã chạy | Giữ riêng kết quả mong đợi, kết quả thực tế, người chạy và bằng chứng |

## 11. Kiểm tra trước khi bàn giao

- Mỗi dòng chênh lệch có nguồn, trạng thái xác minh và vai trò cần xác nhận.
- Mỗi thay đổi bắt buộc có yêu cầu và tiêu chí kiểm tra; không có yêu cầu phát sinh vô cớ.
- BR-00 được thực hiện trước BR-01; chỉ chọn cấp khi số tiền hợp lệ và chứng từ đủ.
- Đúng 20 triệu thuộc giám đốc; P09 vẫn trả bổ sung, P10 và P12 lần đầu vẫn dừng ở đầu vào.
- P11 không thể tự duyệt; chưa rõ ủy quyền thì ghi là điểm chặn, không tự mở quyền.
- Có cả ca cho phép và ca từ chối; không chỉ kiểm tra giao diện.
- P12 giữ nguyên mã phiếu nhưng phân biệt được từng lần gửi.
- Quyền thao tác và quyền đọc bằng chứng không bị mở rộng ngoài phạm vi cần thiết.
- Mẫu đo thời gian không chứa P09–P12; thời gian bổ sung chứng từ không bị loại khỏi thời gian chờ.
- Không nhầm “đã viết”, “đã xác nhận”, “đã kiểm thử đạt” và “đã cho phép triển khai”.

**Kết luận:** ma trận chênh lệch tốt không chỉ liệt kê điều cần sửa. Nó cho phép đi từ một sai lệch cụ thể đến quy tắc, yêu cầu, người xác nhận và bằng chứng nghiệm thu. Với phê duyệt mua hàng, chất lượng yêu cầu nằm ở cả chọn đúng cấp và không cho người sai quyền thực hiện quyết định.
