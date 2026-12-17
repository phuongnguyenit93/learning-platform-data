# Tỷ lệ duy trì học tập, thôi học và hoàn thành

> **Trọng tâm bài học:** Tính và giải thích duy trì, thôi học, hoàn thành trên cùng tập hồ sơ đầu vào với mốc quan sát và bằng chứng đã chốt. **Nguyên tắc cốt lõi:** Không biến thiếu đăng ký thành thôi học, không loại người đã rời học khỏi mẫu số và không dùng tổng phần trăm thay cho đối soát từng hồ sơ.

## Mục tiêu học tập

- Phân biệt chỉ số theo cohort, tái đăng ký và số sự kiện học vụ để chọn đúng cấp đếm, tử số và mẫu số.
- Tính tỷ lệ từ bảng phân bổ loại trừ lẫn nhau, kiểm tra tổng và tách kết quả chưa xác định khỏi thôi học.
- Kiểm chứng trạng thái bằng quyết định có hiệu lực, chương trình theo khóa và hai mốc quan sát, nhận dữ liệu.
- Xử lý chuyển nội bộ, tạm nghỉ, phúc khảo và dữ liệu muộn mà không cộng trùng hoặc sửa mất bản báo cáo cũ.
- Thiết kế đầu ra có công thức, danh sách nguồn được phân quyền và tiêu chí nghiệm thu so sánh các nhóm đúng phạm vi.

## 1. Ba chỉ số trả lời ba câu hỏi khác nhau

Trong quản lý đào tạo, số người còn xuất hiện trên hệ thống không đủ để kết luận người học đang tiếp tục học; số người không đăng ký học phần cũng chưa đủ để kết luận họ đã thôi học. Một người đã hoàn thành chương trình có thể không còn đăng ký ở kỳ sau nhưng vẫn là kết quả đào tạo thành công.

Bài này tập trung vào cách phân tích và đặc tả ba nhóm chỉ số:

- **Duy trì học tập:** người thuộc nhóm đầu vào xác định có tiếp tục theo học tại mốc quan sát hay không?
- **Thôi học:** có bao nhiêu người đã kết thúc quá trình đào tạo theo quyết định thuộc phạm vi thôi học của báo cáo?
- **Hoàn thành:** có bao nhiêu người đã được xác nhận đáp ứng điều kiện hoàn thành chương trình trong khoảng theo dõi?

Các chỉ số phục vụ phòng đào tạo, đơn vị quản lý chương trình, cố vấn học tập và lãnh đạo cơ sở đào tạo. Chúng giúp đánh giá tiến độ của từng khóa, phát hiện điểm nghẽn từ nhập học đến tốt nghiệp và thiết kế hỗ trợ. Chúng không tự chứng minh nguyên nhân người học rời trường hay hiệu quả của một biện pháp can thiệp.

> Mọi quy tắc định lượng trong ví dụ dưới đây là **quy ước học tập của một cơ sở giả định**, không phải quy định chung cho các trường. Khi triển khai, phải gắn công thức, trạng thái và điều kiện học vụ với đúng cơ sở đào tạo, chương trình, khóa và phiên bản chính sách.

## 2. Chốt đơn vị đếm trước khi tính tỷ lệ

### 2.1. Một người không luôn tương đương một hồ sơ đào tạo

Cần tách ít nhất các đối tượng sau:

| Đối tượng | Ý nghĩa trong báo cáo |
|---|---|
| Người học | Một cá nhân, có thể có nhiều hồ sơ theo học |
| Hồ sơ theo học chương trình | Một quá trình đào tạo của người học trong một chương trình, có định danh riêng |
| Khóa tuyển/khóa nhập học | Nhóm người bắt đầu theo tiêu chí đầu vào đã công bố |
| Chương trình áp dụng | Phiên bản chương trình gắn với hồ sơ và khóa; có thể có quyết định chuyển đổi |
| Kỳ học | Khoảng thời gian tổ chức đào tạo và quan sát đăng ký |
| Học phần | Đơn vị kiến thức trong chương trình |
| Lớp học phần | Một lần tổ chức giảng dạy học phần trong kỳ, có lịch và sức chứa |
| Lần đăng ký | Một giao dịch người học xin vào, được nhận, rút hoặc hủy đăng ký lớp học phần |
| Lần thi | Một lần dự thi/đánh giá của một lần học theo quy định tương ứng |

Tỷ lệ theo chương trình thường đếm **hồ sơ theo học chương trình**, không đếm số lần đăng ký hay số lần thi. Nếu mục tiêu là báo cáo theo cá nhân toàn trường, phải xây dựng một phép gộp khác: một người chuyển chương trình nội bộ có thể đã rời chương trình cũ nhưng vẫn tiếp tục học tại trường.

Không lấy phép cộng các báo cáo cấp chương trình làm số người toàn trường nếu một người được phép học đồng thời hai chương trình.

### 2.2. Tạo nhóm theo dõi cố định

Nhóm theo dõi, thường gọi là **cohort**, là tập hồ sơ được chọn theo một điều kiện đầu vào và được theo dõi qua thời gian. Một đặc tả cần trả lời:

1. Bắt đầu từ người trúng tuyển, xác nhận nhập học hay thực sự bắt đầu học?
2. Dùng ngày nhập học ban đầu hay ngày trở lại sau bảo lưu?
3. Phạm vi là một chương trình, một cơ sở, một hệ đào tạo hay toàn trường?
4. Có bao gồm người chuyển đến, học văn bằng thứ hai hoặc nhập học muộn không?
5. Một hồ sơ được chuyển chương trình thì vẫn được theo dõi như thế nào?

Ví dụ, báo cáo kết quả của khóa nhập học không nên lấy danh sách người được gửi thư trúng tuyển làm mẫu số nếu nhiều người chưa từng nhập học. Đó là mẫu số phù hợp cho tỷ lệ chuyển đổi tuyển sinh, không phải cho tỷ lệ duy trì sau nhập học.

**Nguyên tắc:** sau khi chốt cohort, người thôi học vẫn nằm trong mẫu số ban đầu. Không xóa họ khỏi mẫu số chỉ vì trạng thái hiện tại không còn hoạt động.

Nếu phát hiện hồ sơ trùng hoặc ghi nhầm khóa, có thể điều chỉnh cohort theo quy trình sửa dữ liệu. Phải lưu lý do, người phê duyệt và phiên bản báo cáo; không âm thầm làm mẫu số thay đổi.

## 3. Bốn loại thời gian phải phân biệt

| Mốc thời gian | Câu hỏi |
|---|---|
| Mốc đầu vào | Người học bắt đầu thuộc nhóm theo dõi từ khi nào? |
| Mốc quan sát học vụ | Xác định trạng thái đến ngày/kỳ nào? |
| Hạn ghi nhận dữ liệu | Dữ liệu cập nhật đến lúc nào được đưa vào bản báo cáo này? |
| Khoảng theo dõi | Sau một kỳ, một năm, đúng thời lượng thiết kế hay sau một khoảng gia hạn? |

Ví dụ, trạng thái đến ngày 30/09 có thể được tổng hợp từ dữ liệu đã nhập đến ngày 10/10. Quyết định có hiệu lực ngày 29/09 nhưng nhập ngày 05/10 có thể thuộc bản chốt này nếu quy ước báo cáo cho phép. Quyết định có hiệu lực ngày 02/10 không thuộc trạng thái tại 30/09 chỉ vì đã xuất hiện trong cơ sở dữ liệu.

Cần lưu riêng:

- Ngày có hiệu lực nghiệp vụ.
- Ngày hệ thống ghi nhận.
- Ngày sửa hoặc hủy hiệu lực, nếu có.
- Mã bản chốt báo cáo và hạn dữ liệu.

Hai bản báo cáo dùng cùng mốc quan sát nhưng khác hạn ghi nhận có thể khác kết quả hợp lệ. Khi phát hành lại, ghi rõ bản nào thay thế bản nào và vì sao.

## 4. Lập bản đồ trạng thái học vụ

### 4.1. Trạng thái dùng cho báo cáo phải có bằng chứng

| Nhóm trạng thái | Bằng chứng điển hình | Điều không được suy ra tự động |
|---|---|---|
| Đang học | Hồ sơ còn hiệu lực và xác nhận học/đăng ký hợp lệ theo chính sách kỳ quan sát | Đăng nhập hệ thống đồng nghĩa đang học |
| Tạm nghỉ được duyệt | Quyết định bảo lưu/tạm nghỉ còn hiệu lực, có kỳ hoặc điều kiện trở lại | Không đăng ký học phần đồng nghĩa thôi học |
| Hoàn thành chương trình | Kết quả xét hoàn thành/tốt nghiệp được phê duyệt và có hiệu lực | Đủ số tín chỉ trên bảng tổng hợp đồng nghĩa đã hoàn thành |
| Thôi học chính thức | Quyết định kết thúc đào tạo thuộc nhóm lý do được chính sách báo cáo quy định | Nợ học phí hoặc vắng học đồng nghĩa đã thôi học |
| Chuyển chương trình/chuyển cơ sở | Quyết định chuyển và liên kết hồ sơ nguồn, đích | Mọi trường hợp chuyển đều là thôi học |
| Chưa xác định kết quả theo dõi | Thiếu đăng ký/xác nhận nhưng chưa có quyết định kết thúc phù hợp | Thiếu dữ liệu là một kết quả đào tạo đã xác nhận |

Có thể cần phân nhóm riêng cho các tình huống đặc thù của cơ sở. Không ép mọi hồ sơ vào ba nhãn “đang học”, “thôi học”, “hoàn thành” nếu bằng chứng chưa đủ.

Trạng thái “cảnh báo học vụ”, “còn nợ học phí”, “đang phúc khảo” hoặc “có nguy cơ chậm tiến độ” thường là **thuộc tính kèm theo**, không phải kết quả cuối cùng. Một người có thể vừa đang học vừa bị cảnh báo.

### 4.2. Xây dựng một trạng thái tại một mốc, không đếm mọi sự kiện lịch sử

Để lập bảng phân bổ cohort, mỗi hồ sơ cần đúng một nhóm trạng thái tại mốc quan sát. Các nhóm phải bao phủ toàn bộ cohort và không chồng lặp.

Không nên giải quyết mâu thuẫn bằng quy tắc tùy tiện “hoàn thành luôn ưu tiên hơn thôi học”. Hãy kiểm tra chuỗi quyết định:

- Quyết định nào còn hiệu lực tại mốc quan sát?
- Có quyết định hủy hoặc điều chỉnh quyết định cũ không?
- Hồ sơ trở lại học có tiếp tục cùng quá trình đào tạo hay được mở một quá trình mới?
- Chuyển chương trình có đóng hồ sơ nguồn và mở hồ sơ đích không?

Nếu hai quyết định mâu thuẫn vẫn còn hiệu lực, đưa hồ sơ vào danh sách xử lý ngoại lệ và công bố mức độ thiếu chắc chắn; không để thứ tự truy vấn quyết định kết quả báo cáo.

### 4.3. Phân biệt số người ở trạng thái với số sự kiện

Một hồ sơ có thể có quyết định thôi học rồi được hủy quyết định và khôi phục học tập. Khi đó:

- **Số sự kiện thôi học từng phát sinh** có thể ghi nhận sự kiện lịch sử.
- **Số hồ sơ đang ở trạng thái thôi học tại mốc chốt** không nhất thiết bao gồm hồ sơ đã được khôi phục.
- **Tỷ lệ từng thôi học trong khoảng** cần định nghĩa riêng về quyết định bị hủy, hiệu lực và lần tái nhập học.

Ba cách đếm không được dùng chung một nhãn. Báo cáo kết quả cohort tại một mốc và báo cáo luồng phát sinh trong kỳ là hai sản phẩm khác nhau.

## 5. Đặc tả tỷ lệ duy trì học tập

### 5.1. Công thức theo cohort ban đầu

Gọi:

- **N₀:** số hồ sơ hợp lệ trong cohort tại đầu vào.
- **A(t):** số hồ sơ đang học theo định nghĩa đã chốt tại mốc t.
- **L(t):** số hồ sơ tạm nghỉ được duyệt còn hiệu lực tại t.

Nếu chính sách báo cáo coi tạm nghỉ hợp lệ là duy trì:

```text
Tỷ lệ duy trì có gồm tạm nghỉ(t) = [A(t) + L(t)] / N₀ × 100%
```

Nếu chỉ đo hiện diện học tập thực tế:

```text
Tỷ lệ đang học(t) = A(t) / N₀ × 100%
```

Cần gọi hai chỉ số bằng hai tên khác nhau. Không thay đổi việc có tính bảo lưu giữa các năm mà vẫn giữ nguyên tên và so sánh trực tiếp.

Người hoàn thành không thuộc A(t) hay L(t) trong bảng trạng thái loại trừ lẫn nhau. Vì vậy, ở cuối chương trình, tỷ lệ duy trì có thể giảm trong khi tỷ lệ hoàn thành tăng. Đây không nhất thiết là tín hiệu xấu.

Một chỉ số bổ sung có thể hữu ích:

```text
Tỷ lệ còn theo học hoặc đã hoàn thành(t)
  = [A(t) + L(t) + C(t)] / N₀ × 100%
```

Trong đó C(t) là số hồ sơ đã hoàn thành theo định nghĩa ở phần 7. Tên chỉ số phải thể hiện rõ có tính người hoàn thành.

### 5.2. Tái đăng ký kỳ sau là chỉ số khác

Phòng đào tạo có thể muốn biết: trong số người **cần và đủ điều kiện trở lại kỳ sau**, bao nhiêu người đã xác nhận tiếp tục học?

Khi đó, mẫu số là một tập đủ điều kiện tái đăng ký, không phải toàn bộ cohort ban đầu. Có thể loại người đã hoàn thành trước kỳ mới hoặc đang tạm nghỉ hợp lệ nếu chính sách quy định.

Phải công bố danh sách điều kiện đủ tư cách và lý do loại. Không đặt cạnh tỷ lệ cohort như thể chúng dùng cùng mẫu số.

Ví dụ:

- Người đã hoàn thành đúng hạn không phải là “không tái đăng ký”.
- Người được tạm nghỉ đến kỳ sau nữa không nhất thiết phải đăng ký trong kỳ đang xét.
- Người chưa giữ được suất học phần bắt buộc có thể cần hỗ trợ chỗ học, không phải hỗ trợ động lực học tập.

## 6. Đặc tả tỷ lệ thôi học

### 6.1. Tỷ lệ theo trạng thái tại mốc chốt

Gọi **D(t)** là số hồ sơ thuộc cohort có trạng thái thôi học chính thức tại t, theo nhóm quyết định và lý do mà chính sách báo cáo cho phép tính:

```text
Tỷ lệ thôi học tại mốc t = D(t) / N₀ × 100%
```

Nếu cơ sở muốn gộp tự nguyện thôi học và buộc thôi học, phải ghi rõ. Đồng thời nên phân tích các nhóm lý do riêng vì quy trình hỗ trợ và khả năng quay lại có thể khác nhau.

Chuyển nội bộ, chuyển sang cơ sở khác, mất liên lạc, tạm nghỉ và chưa đủ điều kiện đăng ký không mặc nhiên nằm trong D(t). Mỗi trường hợp phải được xử lý theo phạm vi và phiên bản chính sách của báo cáo.

### 6.2. Tỷ lệ phát sinh trong kỳ không dùng cùng mẫu số một cách máy móc

Một báo cáo luồng có thể đo số hồ sơ phát sinh thôi học trong một kỳ trên số hồ sơ có nguy cơ thôi học ở đầu kỳ. Đây không phải tỷ lệ trạng thái D(t)/N₀.

Cần đặc tả thêm:

- Người mới nhập học giữa kỳ được tính thế nào?
- Một người có hai quyết định thì đếm hồ sơ hay đếm quyết định?
- Quyết định được hủy có còn tính không?
- Người đã thôi học trước đầu kỳ có còn trong mẫu số không?
- Người hoàn thành trong kỳ ngừng thuộc tập có nguy cơ từ khi nào?

Không cộng các tỷ lệ phát sinh từng kỳ để suy ra tỷ lệ thôi học tích lũy. Mẫu số và tập người có nguy cơ có thể thay đổi qua từng kỳ.

### 6.3. Không dùng “1 trừ tỷ lệ duy trì” làm tỷ lệ thôi học

Khi cohort có người hoàn thành, chuyển đi, tạm nghỉ bị loại khỏi định nghĩa duy trì hoặc chưa xác định trạng thái:

```text
100% - tỷ lệ duy trì ≠ tỷ lệ thôi học
```

Phần còn lại phải được giải thích bằng bảng phân bổ trạng thái. Bất kỳ phần “khác” lớn bất thường nào cũng là một câu hỏi về chất lượng dữ liệu hoặc định nghĩa nghiệp vụ.

## 7. Đặc tả tỷ lệ hoàn thành

### 7.1. Hoàn thành điều gì?

Trước khi tính, thống nhất báo cáo đo một trong các mốc:

1. Hoàn thành yêu cầu học tập theo kiểm tra dữ liệu.
2. Được phê duyệt hoàn thành chương trình hoặc công nhận tốt nghiệp.
3. Đã cấp văn bằng.

Đây là các mốc khác nhau. Người đã được công nhận tốt nghiệp nhưng chưa nhận bằng không được coi là chưa hoàn thành nếu chỉ số đang đo mốc công nhận.

Bài này dùng **C(t)** là số hồ sơ có quyết định công nhận hoàn thành còn hiệu lực tại t. Trường hợp hệ thống phát hiện “đủ điều kiện dự kiến” nhưng chưa được phê duyệt được theo dõi bằng một chỉ số xử lý hồ sơ riêng.

```text
Tỷ lệ hoàn thành đến t = C(t) / N₀ × 100%
```

Để so sánh các khóa, thường cần đo cùng thời gian kể từ đầu vào:

- Hoàn thành trong thời lượng thiết kế.
- Hoàn thành trong thời lượng thiết kế cộng một khoảng theo dõi bổ sung.
- Hoàn thành tính đến ngày báo cáo, kèm tuổi của cohort.

Không so sánh một khóa đã theo dõi bốn năm với khóa mới theo dõi hai năm rồi kết luận chất lượng đào tạo giảm.

### 7.2. “Đúng hạn” cần một quy tắc rõ ràng

Có ít nhất hai cách đặt hạn:

- **Hạn chuẩn chung của cohort:** phù hợp so sánh kết quả đầu ra giữa các khóa.
- **Hạn dự kiến của từng hồ sơ:** có thể điều chỉnh theo tạm nghỉ, chuyển đổi chương trình hoặc quyết định riêng được phép.

Hai cách có thể cho kết quả khác nhau. Nếu dùng hạn điều chỉnh cá nhân, cần lưu căn cứ điều chỉnh và không gọi đó là hạn chuẩn ban đầu của cohort.

Các khóa chưa đến hạn đo được gắn nhãn **chưa đủ thời gian theo dõi**, không hiển thị 0% như một kết quả hoàn thành cuối cùng. Nếu N₀ = 0, tỷ lệ là không áp dụng, không phải 0%.

### 7.3. Kiểm chứng trên chương trình áp dụng cho khóa

Xác nhận hoàn thành không chỉ là tổng số tín chỉ:

- Học phần bắt buộc và nhóm tự chọn phải được kiểm tra trên đúng phiên bản chương trình.
- Học phần tương đương và tín chỉ được công nhận phải có căn cứ phê duyệt và phạm vi áp dụng.
- Học lại có thể thay đổi kết quả hợp lệ nhưng không làm một học phần được cộng tín chỉ nhiều lần.
- Điểm sau phúc khảo chỉ thay đổi đánh giá hoàn thành khi đã có kết quả chính thức theo quy trình.
- Điều kiện khác như thực tập, đồ án, chuẩn đầu ra hoặc nghĩa vụ cần hoàn tất chỉ được áp dụng khi chính sách của cơ sở và chương trình yêu cầu.

Báo cáo không tự đưa một yêu cầu của khóa mới vào hồ sơ khóa cũ. Nếu chương trình được chuyển đổi, phải biết hồ sơ nào được áp dụng quyết định chuyển đổi đó.

## 8. Sản phẩm mẫu: bản chốt cohort 120 hồ sơ của Minh Hòa

### 8.1. Dữ kiện và quy ước giả định

Cơ sở đào tạo Minh Hòa là cơ sở giả định. Báo cáo theo chương trình CT-CNTT-23, khóa nhập học K23, có thời lượng thiết kế ba năm trong tình huống này.

- Mốc đầu vào của cohort: 01/10/2023.
- Mốc quan sát: hết ngày 30/09/2026.
- Hạn nhận dữ liệu cho bản chốt R1: hết ngày 10/10/2026.
- N₀ = 120 hồ sơ đã thực sự nhập học, không có hồ sơ trùng hay điều chỉnh mẫu số.
- Phiên bản chương trình áp dụng: CT-CNTT-23-v1.
- Chính sách báo cáo giả định: MH-RPT-2026.1.
- Chính sách xét hoàn thành giả định: MH-HT-2023.1 và các quyết định hợp lệ áp dụng riêng cho hồ sơ.
- Duy trì gồm người đang học và tạm nghỉ hợp lệ; người hoàn thành được tách riêng.
- Thôi học gồm quyết định tự nguyện thôi học và buộc thôi học còn hiệu lực; kỳ báo cáo này không có trường hợp chuyển đi.
- Hoàn thành dùng mốc quyết định công nhận có hiệu lực, không dùng ngày cấp bằng.
- Tình huống không có điều chỉnh hạn cá nhân; 30/09/2026 là hạn chuẩn để đo hoàn thành đúng thời lượng thiết kế.

Bảng phân bổ đã đối soát:

| Nhóm tại 30/09/2026 | Số hồ sơ | Ghi chú |
|---|---:|---|
| Đang học A | 60 | Còn hiệu lực; mỗi hồ sơ có ít nhất một đăng ký lớp học phần đã xác nhận trong kỳ quan sát |
| Tạm nghỉ hợp lệ L | 8 | Quyết định còn hiệu lực và chưa đến kỳ phải trở lại |
| Đã hoàn thành C | 36 | Quyết định công nhận có hiệu lực không muộn hơn 30/09 |
| Thôi học chính thức D | 10 | Các quyết định còn hiệu lực, đã ghi nhận trong hạn dữ liệu |
| Chưa xác định U | 6 | Không có đăng ký/xác nhận kỳ này và chưa có quyết định kết thúc phù hợp |
| **Tổng** | **120** | Mỗi hồ sơ thuộc đúng một nhóm |

Trong 60 hồ sơ đang học:

- 5 hồ sơ từng rút một lớp học phần nhưng vẫn còn đăng ký hợp lệ khác.
- 7 hồ sơ đang chờ suất cho một học phần bổ sung, đồng thời đã được nhận vào ít nhất một lớp khác.
- 4 hồ sơ đang chờ kết quả phúc khảo; chưa có quyết định công nhận hoàn thành.

Các thuộc tính này không làm tăng tổng số hồ sơ và không được cộng thêm vào 120.

### 8.2. Bài tập tự tính

Trước khi xem đáp án, hãy tính:

1. Tỷ lệ đang học, không tính tạm nghỉ.
2. Tỷ lệ duy trì có tính tạm nghỉ.
3. Tỷ lệ thôi học chính thức.
4. Tỷ lệ hoàn thành đúng thời lượng thiết kế.
5. Tỷ lệ còn theo học hoặc đã hoàn thành.
6. Tỷ lệ chưa xác định.
7. Nếu coi tất cả người không đăng ký kỳ này là thôi học thì sai ở đâu?

### 8.3. Tự đối chiếu

<details>
<summary>Xem phép tính và giải thích của tình huống Minh Hòa</summary>

| Chỉ số | Phép tính | Kết quả làm tròn hai chữ số |
|---|---|---:|
| Đang học | 60 / 120 × 100% | 50,00% |
| Duy trì có gồm tạm nghỉ | (60 + 8) / 120 × 100% | 56,67% |
| Thôi học chính thức | 10 / 120 × 100% | 8,33% |
| Hoàn thành đúng thời lượng thiết kế | 36 / 120 × 100% | 30,00% |
| Còn theo học hoặc đã hoàn thành | (60 + 8 + 36) / 120 × 100% | 86,67% |
| Chưa xác định | 6 / 120 × 100% | 5,00% |

Kiểm tra phân bổ:

```text
60 + 8 + 36 + 10 + 6 = 120
50,00% + 6,67% + 30,00% + 8,33% + 5,00% = 100,00%
```

Tỷ lệ duy trì có gồm tạm nghỉ + hoàn thành + thôi học + chưa xác định cũng bằng 100% trước làm tròn vì các thành phần này không chồng lặp trong tình huống. Không cộng thêm tỷ lệ “còn theo học hoặc đã hoàn thành” vì nó đã gộp ba thành phần.

Nếu lấy 100% - 56,67% = 43,33% rồi gọi là thôi học, báo cáo đã gộp nhầm 36 người hoàn thành và 6 người chưa xác định vào nhóm thôi học.

Nếu mẫu số bị lọc còn 110 sau khi loại 10 người thôi học, tỷ lệ hoàn thành bị đổi thành 36/110 = 32,73%. Đó không phải tỷ lệ hoàn thành của cohort 120 ban đầu.

Việc 5 người rút một lớp không tạo ra 5 trường hợp thôi học. Việc 7 người chờ lớp bổ sung không tạo ra 7 người ngừng học. Danh sách chờ là trạng thái của lần đăng ký, không phải kết luận về toàn bộ hồ sơ đào tạo.

</details>

### 8.4. Phiếu đầu ra được bàn giao và nhánh điều chỉnh

Chuyên viên tiếp nhận cohort 120 hồ sơ cùng các nguồn ở mục 8.1, xác nhận phiên bản và hiệu lực từng quyết định, tạo bảng trạng thái một dòng mỗi hồ sơ rồi đối chiếu tổng. Sau khi người có trách nhiệm duyệt đúng bản dữ liệu, phiếu MH-K23-R1 bàn giao các chỉ số dưới đây; việc phê duyệt và mã phiếu là giả định bổ sung để hoàn chỉnh ca học tập, không phải báo cáo thực của một cơ sở.

| Thành phần bàn giao | Kết quả của MH-K23-R1 |
|---|---|
| Phạm vi và đơn vị | Minh Hòa; CT-CNTT-23-v1; K23; đếm hồ sơ theo học chương trình, không đếm đăng ký |
| Định nghĩa | MH-RPT-2026.1; xét hoàn thành theo MH-HT-2023.1 và căn cứ riêng có hiệu lực |
| Đầu vào và thời gian | N₀ = 120 tại 01/10/2023; trạng thái hết 30/09/2026; nhận dữ liệu hết 10/10/2026 |
| Phân bổ được duyệt | A = 60; L = 8; C = 36; D = 10; U = 6; tổng 120, không trùng hồ sơ |
| Ba chỉ số chính | Duy trì có tạm nghỉ 68/120 = 56,67%; thôi học 10/120 = 8,33%; hoàn thành 36/120 = 30,00% |
| Chỉ số đọc kèm | Đang học 60/120 = 50,00%; còn theo học hoặc hoàn thành 104/120 = 86,67%; chưa xác định 6/120 = 5,00% |
| Bằng chứng chi tiết | Danh sách 120 định danh hồ sơ; nhóm duy nhất; quyết định hoặc xác nhận nguồn; phiên bản chương trình; mã lần đăng ký được dùng chứng minh A |
| Hành động sau đọc số | Sáu hồ sơ U chuyển cho đơn vị xác minh trạng thái; bốn người chờ phúc khảo trong A được theo dõi xử lý, không tự tăng C |
| Phát hành và lịch sử | Tệp tổng hợp ghi mã R1, công thức, mốc và giới hạn diễn giải; người có quyền mới mở danh sách nguồn, bản sửa phải liên kết bản bị thay thế |

**Ba lựa chọn thiết kế và lý do:**

1. **Giữ cohort riêng với tập đang hoạt động.** Mười người D vẫn thuộc 120; nếu chỉ lấy hồ sơ còn mở làm mẫu số thì cả tỷ lệ duy trì và hoàn thành có thể đẹp lên mà không có kết quả đào tạo mới.
2. **Tách trạng thái loại trừ lẫn nhau khỏi thuộc tính hỗ trợ.** Bốn người phúc khảo và bảy người chờ lớp bổ sung có thể nằm trong A, không phải bốn hay bảy thành viên cộng thêm. Tách hai loại giúp vừa kiểm tổng 120 vừa lập danh sách hỗ trợ đúng người.
3. **Giữ thời gian và phiên bản đi cùng số liệu.** R1 có thể tái dựng từ cùng bảng hồ sơ dù nguồn nhận thêm quyết định sau 10/10; bản sửa cần được duyệt, nêu phần dịch chuyển và giữ kết luận cũ để giải thích.

**Nhánh dữ liệu muộn độc lập.** Giả sử ngày 12/10 nhận hai quyết định thôi học đã được xác minh, có hiệu lực 29/09 cho đúng hai hồ sơ thuộc U của R1; chính sách giả định chỉ cho đưa vào báo cáo qua bản thay thế được phê duyệt. Không ghi đè R1 hoặc đổi mẫu số. R2 dùng cùng mốc quan sát và phiên bản định nghĩa, hạn dữ liệu mới ghi rõ 12/10: A = 60, L = 8, C = 36, D = 12, U = 4; tổng vẫn 120. Duy trì vẫn 56,67%, hoàn thành vẫn 30,00%, thôi học thành 10,00%, chưa xác định 3,33%. Phiếu chênh lệch nêu đúng hai định danh U → D và quyết định nguồn, không diễn giải rằng có thêm hai sự kiện thôi học mới vào ngày 12/10. Nếu quyết định chỉ có hiệu lực 02/10 thì không dùng nó để đổi trạng thái tại 30/09.

## 9. Vì sao các giao dịch học vụ làm báo cáo sai?

### 9.1. Nhầm học phần, lớp học phần và lần đăng ký

Một học phần có thể mở nhiều lớp trong kỳ. Một người đổi từ lớp A sang lớp B sẽ có một lần rút và một lần được nhận mới, nhưng vẫn là một người tiếp tục học.

Nếu nối cohort với bảng đăng ký rồi đếm số dòng, người học nhiều lớp sẽ bị đếm nhiều lần. Phải xác định bằng chứng đăng ký hợp lệ ở cấp hồ sơ, sau đó mới tính chỉ số cohort.

### 9.2. Tranh suất cuối và danh sách chờ

Hai người cùng xin suất cuối không có nghĩa cả hai đã đăng ký thành công. Báo cáo chỉ dùng trạng thái đã xác nhận sau khi giao dịch phân suất hoàn tất.

Một hồ sơ có toàn bộ lần đăng ký ở danh sách chờ chưa đáp ứng bằng chứng “đã có lớp” trong chính sách ví dụ. Tuy vậy, cũng chưa đủ căn cứ kết luận thôi học. Cần theo dõi riêng tình trạng chưa có lớp do không đủ suất để phòng đào tạo xử lý.

Báo cáo duy trì vì thế cần giữ dấu vết:

- Người học có nộp yêu cầu đăng ký hay không?
- Yêu cầu bị từ chối vì điều kiện tiên quyết, trùng lịch hay hết suất?
- Có phương án lớp thay thế hay chưa?
- Tại ngày chốt, hồ sơ đã được xác nhận vào lớp nào?

### 9.3. Điều kiện tiên quyết và trùng lịch

Một người không đăng ký được học phần bắt buộc do điều kiện tiên quyết chưa đạt hoặc lịch bị trùng có thể bị chậm tiến độ. Để phân tích, kiểm tra điều kiện trên chương trình áp dụng cho chính khóa đó và lịch của lớp cụ thể.

Không lấy quy tắc tiên quyết hiện tại của học phần áp ngược cho mọi khóa. Cũng không coi trường hợp hết suất là “không đủ điều kiện tiên quyết” chỉ vì hệ thống có một mã lỗi tổng quát.

### 9.4. Học lại, lần thi và phúc khảo

Một người học lại một học phần có thể phát sinh nhiều lần học, mỗi lần có nhiều lần thi. Số lần thi không được dùng để suy ra số học phần tích lũy hay số người hoàn thành.

Khi có phúc khảo:

1. Lưu kết quả cũ, kết quả điều chỉnh và quyết định tương ứng.
2. Xác định thời điểm kết quả điều chỉnh có hiệu lực.
3. Kiểm tra lại điều kiện hoàn thành theo chương trình áp dụng.
4. Chỉ thay đổi C(t) khi mốc công nhận hoàn thành của chỉ số đã được đáp ứng.

Trong ví dụ, 4 người chờ phúc khảo vẫn thuộc A. Không cộng họ vào C chỉ vì dự đoán sẽ đủ điều kiện.

### 9.5. Công nhận tín chỉ

Người được công nhận tín chỉ có thể hoàn thành sớm hơn mà không phải đã đăng ký tất cả học phần tại cơ sở đang báo cáo. Không coi thiếu lịch sử lớp học phần tại trường là thiếu kết quả học tập nếu đã có quyết định công nhận hợp lệ.

Ngược lại, không cộng cả tín chỉ học phần gốc lẫn học phần tương đương nếu cùng đáp ứng một yêu cầu chương trình. Cần lưu ánh xạ vào yêu cầu nào, khối lượng được công nhận và quyết định áp dụng.

### 9.6. Học phí và xác nhận thôi học

Khoản phí chưa thanh toán là dữ kiện tài chính. Nó chỉ tác động tới điều kiện đăng ký hoặc xét hoàn thành nếu chính sách áp dụng quy định như vậy.

Không tự chuyển thành “thôi học” khi có nợ. Nguyên nhân thôi học liên quan tài chính cũng cần căn cứ từ hồ sơ/quy trình xác nhận lý do, không suy ra chỉ từ số dư công nợ.

## 10. Hợp đồng dữ liệu cho báo cáo

### 10.1. Các trường cần truy vết

| Nhóm dữ liệu | Trường/khóa nghiệp vụ cần có |
|---|---|
| Định danh | Mã người học nội bộ, mã hồ sơ theo học, mã chương trình, mã cơ sở |
| Đầu vào | Khóa, ngày nhập học thực tế, hình thức đầu vào, quyết định sửa cohort |
| Chương trình | Phiên bản áp dụng, thời điểm áp dụng, quyết định chuyển đổi |
| Trạng thái | Loại quyết định, trạng thái hiệu lực, ngày hiệu lực, lý do, ngày ghi nhận |
| Đăng ký | Kỳ học, học phần, lớp học phần, mã lần đăng ký, trạng thái cuối tại mốc chốt |
| Kết quả | Mã lần học/lần thi, kết quả chính thức, phúc khảo, công nhận tín chỉ |
| Hoàn thành | Mốc xét, quyết định công nhận, hiệu lực, hạn chuẩn và hạn điều chỉnh nếu có |
| Báo cáo | Mã chỉ số, phiên bản định nghĩa, mốc quan sát, hạn dữ liệu, mã bản chốt |

Không cần đưa toàn bộ chi tiết điểm, công nợ hoặc thông tin liên hệ vào bảng tổng hợp. Hệ thống cần đường truy vết có kiểm soát tới nguồn, không phải sao chép mọi dữ liệu nhạy cảm sang báo cáo.

### 10.2. Bảng sự thật ở cấp hồ sơ trước khi tổng hợp

Một cấu trúc trung gian về mặt nghiệp vụ:

```mermaid
flowchart TD
    A["Chốt cohort, phạm vi, mốc và định nghĩa"] --> B["Nhận nguồn trong hạn của bản báo cáo"]
    B --> C["Chọn hồ sơ và chương trình áp dụng"]
    C --> D{"Có căn cứ trạng thái nhất quán?"}
    D -->|Thiếu hoặc mâu thuẫn| E["Ghi U và giao người xác minh"]
    D -->|Có| F["Phân loại A, L, C, D hoặc nhóm riêng đã định nghĩa"]
    E --> G["Lập một dòng trạng thái cho mỗi hồ sơ"]
    F --> G
    G --> H{"Không trùng, đủ cohort và tổng khớp?"}
    H -->|Chưa| I["Đối soát dữ liệu và phân loại lại"]
    I --> C
    H -->|Đạt| J["Tính tử số, mẫu số và phần trăm"]
    J --> K["Duyệt đúng bản, phát hành theo quyền"]
    K --> L{"Có sửa đổi được chấp thuận?"}
    L -->|Có| M["Tạo bản thay thế, giữ lịch sử và chênh lệch"]
    M --> B
```

Các nhãn A/L/C/D/U là phân loại của bài, không phải chuỗi trạng thái bắt buộc của mọi trường. Nhánh sửa đổi mở một bản mới, không chạy lại và ghi đè các giá trị đã phát hành.

Mỗi cặp bản chốt và hồ sơ chỉ có một dòng kết quả trạng thái. Các bảng nhiều dòng như đăng ký, thi và công nợ phải được xử lý về đúng cấp hồ sơ trước khi ghép vào tổng hợp.

Bản chốt phải cho phép lần từ một con số, chẳng hạn “10 thôi học”, về đúng 10 hồ sơ và quyết định làm căn cứ, theo quyền truy cập của người đối soát.

## 11. Quy trình chốt và đối soát

1. **Chốt định nghĩa:** phòng đào tạo xác nhận cohort, phạm vi, trạng thái, công thức, hạn quan sát và chính sách.
2. **Chuẩn bị dữ liệu:** tổng hợp các sự kiện nhập học, trạng thái, đăng ký và công nhận hoàn thành trong hạn dữ liệu.
3. **Kiểm tra ngoại lệ:** hồ sơ trùng, thiếu chương trình áp dụng, quyết định xung đột, thiếu bằng chứng hoặc dữ liệu đến muộn.
4. **Phân loại:** xác định trạng thái tại mốc quan sát; tách các trường hợp chưa xác định.
5. **Đối soát:** so danh sách với đơn vị phụ trách hồ sơ; kiểm tra tổng phân bổ bằng N₀.
6. **Duyệt bản chốt:** người được phân quyền xác nhận số liệu, ngoại lệ và giới hạn diễn giải.
7. **Phát hành:** hiển thị công thức, mẫu số, phiên bản và mốc dữ liệu cùng số liệu.
8. **Điều chỉnh có phiên bản:** lập R2 khi có sửa đổi được duyệt; nêu chênh lệch so với R1.

### Kiểm tra nghiệm thu tối thiểu

| Trường hợp kiểm tra | Kết quả mong đợi |
|---|---|
| Một hồ sơ có 8 lớp đã xác nhận | Chỉ đếm một hồ sơ đang học |
| Rút một lớp, còn lớp khác hợp lệ | Không tự thành thôi học |
| Mọi yêu cầu đăng ký đều chờ suất | Không tự thành đăng ký thành công; không tự thành thôi học |
| Tạm nghỉ còn hiệu lực | Thuộc L nếu chính sách báo cáo quy định như ví dụ |
| Đủ tín chỉ nhưng chưa có quyết định công nhận | Không tự tăng C trong chỉ số dùng mốc công nhận |
| Quyết định có hiệu lực sau ngày quan sát | Không áp vào trạng thái trước ngày hiệu lực |
| Dữ liệu có hiệu lực trước mốc nhưng nhập sau hạn dữ liệu | Không âm thầm thêm vào R1; xử lý theo quy trình phát hành lại |
| Chuyển nội bộ | Xử lý đúng phạm vi chương trình/toàn trường, không mặc định thôi học |
| Một hồ sơ có hai quyết định đang mâu thuẫn | Đưa vào ngoại lệ, không đếm hai nhóm |
| Không có hồ sơ trong cohort | Hiển thị không áp dụng, không chia cho 0 |
| Cohort chưa đến hạn đo hoàn thành | Ghi chưa đủ thời gian theo dõi cho chỉ số tại hạn đó |
| Thay đổi quy tắc tính bảo lưu | Đổi phiên bản định nghĩa; không nối chuỗi so sánh như không có thay đổi |

Không chỉ kiểm tra số tổng. Hai lỗi bù nhau có thể giữ nguyên tổng 120 nhưng làm sai danh sách và sai phân tích theo ngành, lớp hoặc nhóm người học.

## 12. Phân tích để hành động mà không gán nhầm nguyên nhân

### 12.1. Đọc chỉ số cùng các dấu hiệu tiến độ

Ngoài ba tỷ lệ chính, có thể xem:

- Tỷ lệ hoàn thành khối lượng chương trình theo tiến độ dự kiến.
- Số người chờ suất học phần bắt buộc.
- Số hồ sơ chưa được xử lý công nhận tín chỉ.
- Số hồ sơ đang chờ phúc khảo hoặc xét hoàn thành.
- Số hồ sơ chưa xác định trạng thái và tuổi của hồ sơ chưa xử lý.
- Thời gian từ đủ điều kiện dự kiến đến quyết định công nhận.

Những chỉ số này giúp phân biệt “người học không muốn tiếp tục” với “người học muốn học nhưng chưa có điều kiện tổ chức đào tạo phù hợp”.

Ví dụ, tỷ lệ hoàn thành thấp có thể liên quan thiếu lớp học phần bắt buộc hoặc chậm xử lý xét hoàn thành. Chỉ riêng tỷ lệ tổng không đủ để kết luận chất lượng giảng dạy thấp.

### 12.2. So sánh đúng nhóm

Khi phân tích theo ngành, khóa, cơ sở hoặc hình thức đầu vào, cần giữ thống nhất:

- Cùng định nghĩa và phiên bản, hoặc có bảng nối thay đổi rõ ràng.
- Cùng khoảng theo dõi kể từ đầu vào.
- Cùng cách xử lý chuyển đến, chuyển đi, bảo lưu và hồ sơ chưa xác định.
- Công bố cả tử số và mẫu số, không chỉ phần trăm.

Tỷ lệ chung phải tính bằng tổng tử số chia tổng mẫu số của các nhóm tương thích, không lấy trung bình đơn giản các phần trăm. Nếu hai nhóm có quy mô khác nhau, trung bình phần trăm có thể gây hiểu nhầm.

Không công bố xếp hạng từ các nhóm rất nhỏ hoặc dữ liệu chưa hoàn chỉnh mà không nêu giới hạn. Việc phân tách sâu còn có nguy cơ nhận diện cá nhân; phải theo chính sách quyền riêng tư và ngưỡng công bố của cơ sở, kể cả khả năng suy ra ô bị ẩn bằng phép trừ.

### 12.3. Gắn tín hiệu với người xử lý

| Tín hiệu | Bước xử lý nghiệp vụ phù hợp |
|---|---|
| Nhiều hồ sơ không có đăng ký nhưng đã xin học | Kiểm tra tiên quyết, lịch, suất lớp và phương án mở lớp |
| Nhiều hồ sơ tạm nghỉ đã đến hạn trở lại | Đối soát quyết định và chuyển tới đơn vị phụ trách hỗ trợ trở lại |
| Hoàn thành dự kiến cao nhưng công nhận thấp | Kiểm tra hàng chờ xét, phúc khảo và hồ sơ công nhận tín chỉ |
| Tỷ lệ chưa xác định cao | Làm sạch trạng thái và xác nhận hồ sơ trước khi kết luận thôi học |
| Một khóa chậm hơn khóa trước | Kiểm tra khác biệt chương trình, thời gian theo dõi và cơ cấu đầu vào |

Danh sách hỗ trợ cá nhân chỉ chuyển cho người có nhiệm vụ phù hợp. Không tự động gắn nhãn “sẽ thôi học” hay thực hiện quyết định bất lợi chỉ từ một chỉ số cảnh báo.

## 13. Mẫu đặc tả một chỉ số

Với mỗi chỉ số, BA nghiệp vụ giáo dục cần chốt tối thiểu:

| Mục | Nội dung phải xác nhận |
|---|---|
| Tên và mục đích | Đang đo tiếp tục học, tái đăng ký, thôi học hay hoàn thành? |
| Cấp đếm | Cá nhân hay hồ sơ theo học chương trình? |
| Cohort/mẫu số | Điều kiện đưa vào, loại ra, ngày chốt và cách sửa cohort |
| Tử số | Trạng thái, quyết định, lý do và bằng chứng đủ điều kiện |
| Thời gian | Đầu vào, mốc quan sát, hạn dữ liệu, thời gian theo dõi |
| Phạm vi chính sách | Cơ sở, chương trình, khóa, phiên bản và ngày hiệu lực |
| Tình huống ngoại lệ | Tạm nghỉ, chuyển, học lại, phúc khảo, công nhận tín chỉ, dữ liệu muộn |
| Quy tắc tính | Công thức, làm tròn, N₀ bằng 0, nhóm chưa đủ thời gian quan sát |
| Đối soát | Chủ dữ liệu, người duyệt, danh sách nguồn, tổng phân bổ |
| Công bố | Quyền xem, mức chi tiết, hạn chế nhóm nhỏ, bản chốt và sửa đổi |

Đặc tả tốt phải cho phép hai đơn vị độc lập chọn cùng danh sách hồ sơ, không chỉ cùng viết ra một công thức phần trăm.

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Bỏ hồ sơ thôi học ra khỏi cohort trước khi chia | Mẫu số giảm chỉ vì kết quả xấu, làm tỷ lệ không còn nói về nhóm đầu vào | Giữ N₀ cùng danh sách; chỉ sửa cohort qua quy trình dữ liệu có căn cứ và phiên bản |
| Gọi 100% trừ duy trì là thôi học | Gộp người hoàn thành và U thành thất bại, làm sai định hướng hỗ trợ | Xuất bảng phân bổ đầy đủ và tính D/N₀ từ quyết định hợp lệ; không dùng phép bù khi còn các nhóm khác |
| Đếm dòng đăng ký hoặc lần thi thành người | Một người học nhiều lớp bị nhân nhiều lần, kể cả khi tổng phần trăm được làm tròn đẹp | Thu bằng chứng về một dòng cho mỗi hồ sơ trước tổng hợp; kiểm tập định danh, không chỉ số tổng |
| Dùng nợ học phí, rút một lớp hoặc danh sách chờ để gán D | Nhầm giao dịch thành kết quả đào tạo và có thể giữ hồ sơ sai | Giữ thuộc tính riêng, xác minh quyết định còn hiệu lực của đúng chương trình và mốc; thiếu thì xử lý U theo định nghĩa |
| Đưa phúc khảo dự kiến đạt vào C trước công nhận | Lẫn dự báo với kết quả được chỉ số đo, làm hoàn thành tăng khi chưa có căn cứ | Kiểm điểm chính thức, điều kiện chương trình và mốc công nhận đã chốt; theo dõi chờ xử lý ngoài C |
| Sửa R1 bằng nguồn đến muộn hoặc dùng hiệu lực sau mốc | Người đọc không biết cùng số liệu đang chỉ hai trạng thái khác nhau | Lưu cả ngày hiệu lực và ngày nhận; lập R2 theo thẩm quyền, giữ R1 và bảng dịch chuyển hồ sơ |
| Lấy trung bình phần trăm các nhóm hoặc so khóa khác tuổi | Quy mô và thời gian theo dõi khác nhau bị che, dẫn tới kết luận sai về chất lượng | Chỉ gộp nhóm cùng định nghĩa/phạm vi bằng tổng tử số chia tổng mẫu số; so ở cùng cửa sổ theo dõi và nêu hạn chế |

## Bài thực hành

Các bài dưới đây độc lập. Chính sách và số liệu đều giả định, không cộng dồn dữ kiện giữa các bài hoặc với cohort Minh Hòa 120. Mọi hồ sơ trong bảng đều đã phân loại đúng trừ vấn đề được nêu riêng.

### Bài 1. Tính chỉ số từ cohort đã đối soát

Cohort CT-A-v1 của cơ sở A có N₀ = 40, đã đủ thời lượng thiết kế tại ngày T. Chính sách A-RPT-v1 đo theo trạng thái tại T, tính tạm nghỉ hợp lệ vào duy trì và dùng quyết định công nhận để tính hoàn thành. Bảng cuối: A = 20, L = 4, C = 10, D = 4, U = 2; mỗi hồ sơ đúng một nhóm.

Lập bảng gồm duy trì, thôi học, hoàn thành, chưa xác định và còn theo học hoặc hoàn thành; ghi tử số/mẫu số, phần trăm và phép kiểm phân bổ. Viết một câu giải thích vì sao phần bù của duy trì không phải thôi học.

### Bài 2. Chuyển nội bộ và phạm vi báo cáo

Cơ sở B theo cùng cohort 50 hồ sơ nhập học CT-B1-v1. Tại T, theo chính sách B-RPT-v2 của chương trình nguồn: A = 20, L = 2, C = 10, D = 5, U = 3; 10 hồ sơ còn lại đã chuyển nội bộ hợp lệ sang CT-B2-v1, được tách nhóm T, không tính D. Cả 10 đang học tại chương trình đích theo bằng chứng đã xác minh; không ai thuộc thêm chương trình khác. Báo cáo toàn trường vẫn theo đúng 50 người đầu vào này, gộp mỗi người một lần và tính cả người đang học tại chương trình đích; C, D, U và L không đổi. Tạm nghỉ được tính duy trì ở cả hai phạm vi.

Lập phân bổ và tính duy trì của chương trình nguồn, duy trì toàn trường và thôi học ở mỗi phạm vi. Chỉ ra điều không được kết luận từ tỷ lệ duy trì của chương trình nguồn thấp hơn.

### Bài 3. Thu hồi quyết định và nguồn đến sau hạn

Cohort CT-C-v1 có N₀ = 20, bản R-C1 tại T phân bổ A = 8, L = 2, C = 6, D = 3, U = 1; định nghĩa C-RPT-v1 tính L vào duy trì. Hạn dữ liệu ban đầu là T+5. Ngày T+7 nhận được văn bản hợp lệ hủy quyết định thôi học và khôi phục học tập cho một trong ba hồ sơ D, có hiệu lực T−1; hồ sơ này có đăng ký hợp lệ tại T. Được chấp thuận lập R-C2 với hạn nhận T+7, cùng cohort, cùng T và cùng định nghĩa.

Lập bảng chênh lệch hai bản về A/L/C/D/U, duy trì, thôi học và hoàn thành; nêu các bằng chứng phải giữ. Phân biệt số hồ sơ D tại T với lịch sử từng có sự kiện thôi học. Xét riêng nhánh hiệu lực khôi phục là T+1 để kết luận có sửa R-C1 tại T không.

### Bài 4. Thiết kế báo cáo tổng hợp không gán nhầm nguyên nhân

Hai cohort độc lập của D có cùng định nghĩa D-RPT-v3, cùng tuổi theo dõi và cùng hạn thiết kế đã đến: nhóm G1 có N₀ = 30, A = 12, L = 3, C = 9, D = 3, U = 3; G2 có N₀ = 70, A = 42, L = 7, C = 14, D = 5, U = 2. Không có người hoặc hồ sơ chung; mỗi cá nhân chỉ theo một chương trình, nên được phép gộp. L được tính vào duy trì. Mỗi nhóm có ít nhất một hồ sơ A đang chờ suất cho học phần bổ sung, đồng thời có đăng ký khác đã xác nhận.

Thiết kế bảng đầu ra toàn trường gồm duy trì, thôi học, hoàn thành và U, kèm tử số/mẫu số. Viết ít nhất bốn tiêu chí Given–When–Then phủ phép gộp, đăng ký nhiều dòng, thiếu bằng chứng trạng thái và quyền xem. Chọn hai việc cần giao đơn vị hỗ trợ; giải thích vì sao chưa thể quy kết tỷ lệ hoàn thành khác nhau là do chất lượng giảng dạy.

<details>
<summary>Đáp án gợi ý Bài thực hành</summary>

1. **Bài 1:** Duy trì 24/40 = 60,00%; thôi học 4/40 = 10,00%; hoàn thành 10/40 = 25,00%; U 2/40 = 5,00%; còn theo học hoặc hoàn thành 34/40 = 85,00%. Phân bổ 20 + 4 + 10 + 4 + 2 = 40 và 60% + 25% + 10% + 5% = 100%. Phần bù 40% của duy trì gồm cả 25% đã hoàn thành và 5% U, không chỉ 10% thôi học; không cộng thêm chỉ số gộp 85% vào phép kiểm.
2. **Bài 2:** Chương trình nguồn có A20/L2/C10/D5/U3/T10, tổng 50. Duy trì nguồn 22/50 = 44,00%; toàn trường có A30/L2/C10/D5/U3, tổng 50, nên duy trì 32/50 = 64,00%. Thôi học là 5/50 = 10,00% ở cả hai phạm vi theo quy tắc đã cho. Chênh 20 điểm phần trăm đến từ 10 người chuyển nội bộ vẫn đang học ở đích, không phải thêm 10 người thôi học hoặc bằng chứng trường hỗ trợ kém. Không dùng mẫu số 40 bằng cách bỏ T khỏi cohort nguồn.
3. **Bài 3:** R-C1 là 8/2/6/3/1, R-C2 là 9/2/6/2/1; N₀ vẫn 20. Duy trì 10/20 = 50,00% thành 11/20 = 55,00%; thôi học 3/20 = 15,00% thành 2/20 = 10,00%; hoàn thành giữ 6/20 = 30,00%. Lưu định danh D → A, quyết định gốc, văn bản hủy/khôi phục, đăng ký hợp lệ, hai thời gian hiệu lực/nhận, chấp thuận sửa và cả hai bản. Sự kiện từng phát sinh không bị xóa khỏi lịch sử, nhưng không còn chứng minh trạng thái D tại T sau chỉnh lý có căn cứ. Ở nhánh hiệu lực T+1, trạng thái tại T vẫn D nếu không có căn cứ sửa khác; không đưa hiệu lực tương lai ngược vào T.
4. **Bài 4:** Tổng N₀ = 100, A54/L10/C23/D8/U5. Duy trì 64/100 = 64,00%; thôi học 8/100 = 8,00%; hoàn thành 23/100 = 23,00%; U 5/100 = 5,00%. Trung bình giản đơn duy trì G1=50% và G2=70% là 60%, khác kết quả gộp đúng 64%. Bốn tiêu chí mẫu:
   - **Given** G1/G2 cùng định nghĩa và không trùng, **When** gộp, **Then** dùng tổng tử số/mẫu số 64/100, không bình quân 50% và 70%.
   - **Given** một hồ sơ A có tám đăng ký được xác nhận, **When** nối nguồn và tổng hợp, **Then** hồ sơ đóng góp một vào A và một vào cohort, không tám.
   - **Given** một hồ sơ chưa có đăng ký hoặc quyết định đủ căn cứ, **When** đối soát, **Then** giữ U theo định nghĩa và giao xác minh, không tự chuyển D để khớp tỷ lệ mong muốn.
   - **Given** người chỉ có quyền xem tổng hợp, **When** mở báo cáo, **Then** chỉ thấy chỉ số và giới hạn công bố đã được duyệt, không nhận danh sách phúc khảo/công nợ; người đối soát đúng nhiệm vụ mới mở nguồn có ghi nhận truy cập.
   Hai việc hỗ trợ: giao đơn vị hồ sơ xử lý năm U với hạn phản hồi; giao đơn vị tổ chức đào tạo kiểm tra nhu cầu suất học phần cùng tiên quyết/lịch cho người đã xin học. Chênh hoàn thành 30% ở G1 và 20% ở G2 chỉ là tín hiệu cần khảo sát thêm cấu trúc chương trình, đầu vào và hàng chờ công nhận; không tự xác lập quan hệ nhân quả.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao người thôi học vẫn thuộc mẫu số của một cohort đầu vào đã chốt?
2. Tại sao hoàn thành tăng có thể đi cùng duy trì giảm mà không phải kết quả xấu?
3. Không tìm thấy đăng ký, rút một lớp và chỉ còn danh sách chờ có cùng ý nghĩa với thôi học chính thức không?
4. Thời điểm hiệu lực và thời điểm nhận dữ liệu quyết định hai phần khác nhau nào của báo cáo?
5. Vì sao một khóa chưa đến hạn đo không nên hiển thị 0% hoàn thành cuối cùng?
6. Khi nào tổng số khớp cohort vẫn chưa đủ chứng minh báo cáo đúng?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Cohort mô tả nhóm đầu vào mà kết quả đang được theo dõi, không phải danh sách còn hoạt động. Loại D làm thay đổi câu hỏi và có thể tăng tỷ lệ còn lại dù không có tiến bộ.
2. Với các nhóm loại trừ lẫn nhau, một hồ sơ chuyển A sang C không còn trong tử số duy trì nhưng đã đạt mốc hoàn thành. Cần đọc phân bổ và chỉ số gộp đúng tên, không diễn giải riêng duy trì như tỷ lệ thành công.
3. Không. Đây là dữ kiện ở cấp lần đăng ký hoặc thiếu bằng chứng; thôi học cần quyết định thuộc phạm vi định nghĩa và có hiệu lực. Người rút lớp có thể vẫn học lớp khác, người chờ suất cần hỗ trợ chỗ học.
4. Hiệu lực xác định trạng thái nghiệp vụ tại mốc quan sát; thời điểm nhận cho biết bản báo cáo nào được phép dùng chứng cứ theo hạn dữ liệu. Cần cả hai để xử lý nguồn muộn mà không đổi sai quá khứ.
5. Nhóm chưa có đủ cửa sổ theo dõi chưa thể cho kết quả cuối tại hạn đó. Nhãn chưa đủ thời gian theo dõi phân biệt chưa quan sát với không ai hoàn thành; vẫn có thể công bố chỉ số “tính đến hiện tại” nếu định nghĩa riêng.
6. Hai lỗi phân loại hoặc hai định danh sai có thể bù nhau về số lượng. Phải đối chiếu tập thành viên, trạng thái, bằng chứng và phiên bản, kể cả quyền xem, không chỉ kiểm tổng hoặc phần trăm.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Chốt đúng cơ sở, cấp đếm, cohort đầu vào và danh sách định danh không trùng.
- [ ] Giữ hồ sơ thôi học trong mẫu số; mọi sửa cohort có căn cứ, phê duyệt và phiên bản.
- [ ] Định nghĩa rõ có tính tạm nghỉ và người hoàn thành vào chỉ số nào, không dùng nhãn duy trì cho hai công thức.
- [ ] Phân loại mỗi hồ sơ đúng một trạng thái tại mốc quan sát, tách thuộc tính cảnh báo/phúc khảo khỏi kết quả.
- [ ] Đối chiếu hiệu lực quyết định và hạn nhận dữ liệu, không áp quyết định tương lai vào quá khứ.
- [ ] Kiểm chương trình, khóa, công nhận tín chỉ và kết quả chính thức trước ghi nhận hoàn thành.
- [ ] Gom bằng chứng đăng ký/thi về cấp hồ sơ trước nối để không nhân số người.
- [ ] Kiểm tổng phân bổ bằng N₀ và truy lại được đúng danh sách của từng tử số.
- [ ] Tách U và giao xác minh, không dùng không đăng ký hoặc nợ học phí làm bằng chứng tự động của D.
- [ ] Xử lý N₀ = 0 và cohort chưa đủ cửa sổ bằng nhãn phù hợp, không chia cho 0 hoặc báo 0% cuối cùng.
- [ ] Chỉ gộp nhóm tương thích bằng tổng tử số/mẫu số; công bố mốc, định nghĩa và hạn chế so sánh.
- [ ] Giữ bản cũ, bản thay thế và chênh lệch nguồn; phân quyền danh sách chi tiết và kiểm nguy cơ nhận diện qua ô nhỏ.

## 14. Ghi nhớ

- Chốt cohort và cấp đếm trước; người thôi học không tự biến mất khỏi mẫu số.
- Không có đăng ký, chưa đóng học phí hoặc ít đăng nhập đều không tự chứng minh thôi học.
- Người hoàn thành không phải người mất duy trì theo nghĩa thất bại; cần đọc đồng thời các nhóm kết quả.
- Chương trình áp dụng cho từng khóa, quyết định học vụ và phiên bản chính sách là căn cứ kiểm chứng.
- Lần đăng ký, lớp học phần, lần thi và hồ sơ đào tạo là các cấp dữ liệu khác nhau.
- Một tỷ lệ phải đi cùng tử số, mẫu số, thời gian theo dõi, mốc dữ liệu và đường truy vết.
- Báo cáo có ích khi chỉ ra việc cần xử lý, không chỉ tạo một con số đẹp.

## Tài liệu tham khảo

Các chính sách MH-RPT-2026.1 và MH-HT-2023.1 cùng số liệu của bài là giả định. Khi áp dụng phải kiểm tra phạm vi, điều khoản chuyển tiếp, văn bản sửa đổi và quy định của cơ sở cho đúng khóa, chương trình, thời điểm. Không dùng định nghĩa của một hệ thống thống kê nước ngoài như quy tắc học vụ Việt Nam.

1. **Bộ Giáo dục và Đào tạo, Thông tư 56/2026/TT-BGDĐT, Quy chế đào tạo trình độ đại học.** Tra khung đào tạo và căn cứ công nhận kết quả/tốt nghiệp để xác định bằng chứng học vụ và quy chế cơ sở phải đối chiếu, không suy trực tiếp ra công thức duy trì hoặc thôi học của bài. [Hồ sơ văn bản trên Cổng Chính phủ](https://vanban.chinhphu.vn/?classid=1&docid=219044&orggroupid=4&pageid=27160).
2. **NCES, IPEDS Survey Methodology.** Tra sự khác nhau giữa các thành phần Fall Enrollment, Graduation Rates, Outcome Measures và phạm vi cohort; dùng để đặc tả rõ mẫu số, kỳ quan sát và thuật ngữ, không sao chép quy tắc loại trừ của IPEDS sang Minh Hòa. [Tài liệu phương pháp chính thức](https://nces.ed.gov/ipeds/survey-components/ipeds-survey-methodology).
3. **OECD, Education at a Glance 2025, Who is expected to complete tertiary education?** Tra cách theo dõi cohort thực, thời lượng thiết kế và các cửa sổ theo dõi bổ sung để so sánh hoàn thành có cùng điều kiện; không lấy một tỷ lệ quốc tế làm ngưỡng kết luận cho từng người học. [Chương phương pháp và phân tích của OECD](https://www.oecd.org/en/publications/education-at-a-glance-2025_1c0d9c79-en/full-report/who-is-expected-to-complete-tertiary-education_a1099e2e.html).
