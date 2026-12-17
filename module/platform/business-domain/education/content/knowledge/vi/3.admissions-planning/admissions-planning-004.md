# Phương thức xét tuyển và bộ tiêu chí áp dụng

> **Trọng tâm bài học:** Biến từng phương thức xét tuyển thành bộ tiêu chí có phạm vi, minh chứng, công thức, quy tắc xếp hạng và phân bổ kiểm chứng được. **Nguyên tắc cốt lõi:** Chỉ đánh giá trên dữ liệu đã chốt theo đúng phiên bản chính sách của cơ sở; đủ điều kiện xét chưa đồng nghĩa trúng tuyển, và một người không được chiếm hai suất trái quy tắc đã công bố.

## Mục tiêu học tập

- Phân biệt phương thức xét tuyển với điều kiện dự tuyển, cách tính điểm, quy tắc xếp hạng và quyết định trúng tuyển.
- Lập ma trận tiêu chí có đầu vào, ngưỡng, mã lý do và cách xử lý thiếu minh chứng cho từng phương thức.
- Gắn mỗi kết quả đánh giá với đúng cơ sở đào tạo, chương trình, khóa tuyển, đợt, ảnh chụp dữ liệu và phiên bản chính sách.
- Tính điểm, phá đồng hạng và phân bổ chỉ tiêu của tình huống hai phương thức mà không đếm trùng người.
- Kiểm chứng dữ liệu thiếu, tranh suất cuối, danh sách chờ và điều chỉnh sau phúc khảo bằng kỳ vọng nghiệp vụ cụ thể.

## 1. Phạm vi áp dụng

Trong kế hoạch tuyển sinh, tên phương thức như “xét học bạ”, “xét kết quả kỳ thi” hay “xét tuyển kết hợp” chưa đủ để vận hành. Cơ sở đào tạo cần xác định phương thức được dùng cho chương trình nào, ai đủ điều kiện, dùng minh chứng nào, tính điểm ra sao, xếp hạng trong nhóm nào và xử lý thế nào khi nhiều người cạnh tranh suất cuối.

Bài học tập trung vào phân tích nghiệp vụ tuyển sinh của **BUSINESS_DOMAIN_EDUCATION**: từ cấu hình phương thức, lập bộ tiêu chí đến đánh giá hồ sơ và tạo đầu vào cho quyết định trúng tuyển. Các khái niệm BA cơ bản không được trình bày lại.

**Giới hạn áp dụng:** toàn bộ tên cơ sở, mã chính sách, công thức, ngưỡng và số liệu trong ví dụ dưới đây là giả định học tập. Chúng không đại diện cho quy chế tuyển sinh hiện hành của Việt Nam hay của một trường có thật. Khi triển khai, phải đối chiếu văn bản có hiệu lực của cơ quan quản lý và đề án, quyết định được phê duyệt tại cơ sở cụ thể; không dùng trực tiếp các con số minh họa làm quy định.

## 2. Tách đúng các khái niệm trước khi thiết kế tiêu chí

### 2.1. Phương thức là con đường đánh giá, không phải một điểm số

**Phương thức xét tuyển** xác định loại căn cứ mà cơ sở đào tạo chấp nhận để đánh giá người dự tuyển. Ví dụ: kết quả học tập, kết quả một kỳ thi được chấp nhận, thành tích thuộc diện tuyển thẳng hoặc tổ hợp nhiều loại minh chứng.

Một phương thức phải trả lời được các câu hỏi sau:

1. Ai được đăng ký và trong phạm vi chương trình nào?
2. Minh chứng nào được chấp nhận, do đơn vị nào phát hành, có thời hạn gì?
3. Điều kiện nào là bắt buộc, điều kiện nào chỉ ảnh hưởng điểm hoặc thứ tự?
4. Nếu dùng điểm, công thức và thang điểm là gì?
5. Cạnh tranh chỉ tiêu chung hay chỉ tiêu riêng? Nếu riêng, được chuyển phần dư bằng thủ tục nào?
6. Quy tắc đồng hạng, nhiều phương thức và nhiều nguyện vọng là gì?
7. Ai xác minh, ai phê duyệt và người dự tuyển được biết lý do đến mức nào?

### 2.2. Các lớp quyết định không được gộp

| Lớp nghiệp vụ | Câu hỏi | Ví dụ kết quả |
|---|---|---|
| Điều kiện tiếp nhận | Có nhận hồ sơ cho đợt và chương trình này không? | Trong hạn, đúng đối tượng, đã chọn phương thức mở đăng ký |
| Tính hợp lệ của minh chứng | Có thể dùng dữ liệu này để xét không? | Đã xác minh kết quả thi; học bạ còn thiếu trang |
| Điều kiện đủ để xét | Hồ sơ có qua tất cả điều kiện bắt buộc không? | Đạt ngưỡng tối thiểu; không đạt điều kiện môn bắt buộc |
| Tính điểm hoặc xác lập diện xét | Giá trị dùng để so sánh là gì? | Điểm xét 88,00; thuộc diện thành tích nhóm A |
| Xếp hạng và phân bổ | Trong phạm vi chỉ tiêu, hồ sơ được ưu tiên đến đâu? | Trong nhóm dự kiến trúng tuyển; ở danh sách chờ |
| Quyết định trúng tuyển | Kết quả nào đã được cấp có thẩm quyền phê duyệt? | Có quyết định trúng tuyển, kèm thời hạn xác nhận |
| Xác nhận và nhập học | Người trúng tuyển đã thực hiện thủ tục tiếp theo chưa? | Đã xác nhận; đã nhập học; quá hạn |

“Đủ điều kiện xét” không đồng nghĩa “trúng tuyển”. “Trúng tuyển” cũng chưa đồng nghĩa “đã nhập học”. Một hồ sơ không đạt ngưỡng bắt buộc không được đưa vào danh sách chờ chỉ vì còn thiếu chỉ tiêu.

### 2.3. Đừng nhầm các đối tượng của vòng đời đào tạo

| Đối tượng | Ý nghĩa trong bài toán |
|---|---|
| Hồ sơ tuyển sinh | Thông tin và minh chứng của người dự tuyển cho một kỳ tuyển sinh |
| Lựa chọn xét tuyển | Yêu cầu xét vào một chương trình bằng một phương thức trong một đợt; có thể gắn thứ tự nguyện vọng |
| Khóa tuyển/khóa đào tạo | Nhóm người học đầu vào theo đợt hoặc năm, là căn cứ gắn chương trình đào tạo áp dụng |
| Chương trình đào tạo theo phiên bản | Cấu trúc học tập và yêu cầu hoàn thành áp dụng cho nhóm người học xác định |
| Học phần | Đơn vị nội dung đào tạo; không phải một lựa chọn xét tuyển |
| Lớp học phần | Một lần tổ chức giảng dạy học phần trong kỳ học, có lịch và sức chứa riêng |
| Kỳ học | Khoảng thời gian tổ chức hoạt động học tập trong quá trình đào tạo |
| Lần đăng ký học phần | Một yêu cầu hoặc kết quả đăng ký của người học vào lớp học phần cụ thể |
| Lần thi | Một lần người học tham gia đánh giá; có thể phát sinh nhiều lần cho cùng học phần theo quy chế |

Kết quả kỳ thi dùng để tuyển sinh cần lưu định danh kỳ thi, đơn vị tổ chức và lần dự thi liên quan. Không mặc nhiên nhập nó thành một lần thi học phần trong hồ sơ đào tạo. Tương tự, danh sách chờ tuyển sinh không phải danh sách chờ của lớp học phần.

Điều kiện đầu vào chương trình cũng không tự thay thế điều kiện tiên quyết của từng học phần. Sau nhập học, các quyết định công nhận tín chỉ, cho đăng ký, học lại hay xét tốt nghiệp phải dùng chương trình áp dụng cho khóa và phiên bản chính sách học vụ tương ứng.

## 3. Xác định phạm vi áp dụng và đóng phiên bản chính sách

### 3.1. Một bộ tiêu chí cần có “địa chỉ áp dụng”

Không nên cấu hình một quy tắc chung mang tên “điểm chuẩn ngành Công nghệ thông tin” rồi dùng cho mọi nơi và mọi năm. Tối thiểu cần làm rõ:

| Chiều phạm vi | Điều phải xác định |
|---|---|
| Cơ sở đào tạo | Đơn vị nào chịu trách nhiệm; có áp dụng chung cho các cơ sở thành viên hay không |
| Địa điểm đào tạo | Cơ sở/campus nào, nếu chỉ tiêu hoặc điều kiện khác nhau |
| Bậc và hình thức | Ví dụ chương trình trình độ đại học, hình thức đào tạo xác định |
| Chương trình tuyển | Mã chương trình, tên công bố; không suy ra chỉ từ tên ngành |
| Khóa đầu vào | Khóa nào dự kiến được tiếp nhận và chương trình đào tạo nào dự kiến áp dụng |
| Kỳ và đợt tuyển | Cửa sổ đăng ký, hạn bổ sung minh chứng, thời điểm chốt dữ liệu |
| Phương thức | Mã ổn định, phiên bản bộ tiêu chí và nguồn dữ liệu được nhận |
| Chính sách | Mã văn bản, phiên bản, ngày hiệu lực, người phê duyệt, bản công bố |
| Phân bổ chỉ tiêu | Nhóm chỉ tiêu dùng chung hoặc riêng; quy tắc điều chuyển, nếu có |

Một quyết định đánh giá nên tham chiếu trực tiếp đến phiên bản đã áp dụng. Chỉ giữ đường dẫn đến “chính sách mới nhất” sẽ không giải thích được vì sao cùng một dữ liệu từng cho ra kết quả khác trước đây.

### 3.2. Chốt giả định cho ví dụ xuyên suốt

Ví dụ dùng **Cơ sở đào tạo An Hòa**, chương trình `CNTT-AH`, khóa `K2030`, đợt `D1-2030`, chính sách tuyển sinh giả định `AH-TS-2030-v1`:

- Bốn suất của đợt được phê duyệt: hai suất phương thức học bạ `HB`, hai suất phương thức năng lực `NL`.
- Một người có thể đăng ký cả hai phương thức cho cùng chương trình.
- Nếu có thể được nhận bằng `NL`, giữ kết quả `NL` và không chiếm suất `HB`. Đây là thứ tự phân bổ riêng của chính sách giả định, đã công bố trước khi đăng ký.
- Không cộng hai điểm phương thức, không chọn điểm cao hơn giữa hai thang rồi suy ra kết quả chung.
- Đợt này không tự chuyển suất giữa `HB` và `NL`. Chỉ tiêu dư chỉ được xử lý bằng một quyết định điều chỉnh được phê duyệt và công bố theo quy trình áp dụng.
- Chương trình đào tạo dự kiến cho khóa là `CT-CNTT-K2030-v1`. Chính sách tuyển sinh và chương trình đào tạo có định danh riêng.

Các mốc thời gian giả định, cùng múi giờ UTC+07:00:

| Mốc | Thời điểm | Ý nghĩa |
|---|---|---|
| Hạn đăng ký | 17:00 ngày 10/07/2030 | Ngừng tiếp nhận lựa chọn mới của đợt |
| Hạn bổ sung minh chứng | 17:00 ngày 12/07/2030 | Người có hồ sơ đã tiếp nhận được bổ sung theo phạm vi cho phép |
| Chốt dữ liệu đã xác minh | 12:00 ngày 15/07/2030 | Tạo ảnh chụp dữ liệu làm căn cứ chạy xét |
| Chạy xét | Ngày 16/07/2030 | Tạo kết quả dự kiến để kiểm tra và phê duyệt |
| Phê duyệt kết quả | Ngày 17/07/2030 | Phát hành quyết định của người có thẩm quyền |
| Hạn xác nhận | 17:00 ngày 20/07/2030 | Xử lý chấp nhận, từ chối hoặc quá hạn theo chính sách |

Phải làm rõ hạn là bao gồm đúng thời điểm kết thúc hay không. Ví dụ này nhận thao tác có thời điểm ghi nhận **không muộn hơn** hạn tương ứng. Không dùng đồng hồ trên thiết bị người dự tuyển làm căn cứ duy nhất.

### 3.3. Khi chính sách thay đổi

Một sửa đổi sau công bố phải có phạm vi và hướng xử lý hồ sơ đã nộp. Ví dụ: văn bản mới có hiệu lực cho đợt bổ sung, hay sửa lỗi áp dụng cho toàn bộ đợt D1? Ai phê duyệt, có cần chạy lại, có ảnh hưởng thông báo đã gửi không?

Không đổi ngưỡng trong phiên bản `v1` rồi ghi đè kết quả cũ. Cần lưu phiên bản thay thế hoặc bản đính chính, quan hệ với phiên bản trước, tập hồ sơ bị ảnh hưởng, lần chạy mới và quyết định xử lý kết quả đã công bố. Nếu chưa rõ hiệu lực chuyển tiếp, chưa được tự chọn cách có lợi hoặc bất lợi cho một nhóm hồ sơ.

## 4. Phân tích từng loại phương thức

| Loại phương thức | Căn cứ chính | Điểm cần đặc tả |
|---|---|---|
| Kết quả học tập | Học bạ, bảng điểm thuộc các lớp/học kỳ được chấp nhận | Chọn năm/học kỳ nào; cách lấy điểm môn; thang điểm; điều kiện hồ sơ sửa đổi; tổ hợp hợp lệ |
| Kết quả kỳ thi | Kết quả của kỳ thi do đơn vị được chấp nhận tổ chức | Kỳ thi, năm thi, lần dự thi, phần thi; thời hạn; cách xác minh; có chọn kết quả cao nhất hay phải dùng một lần thi thống nhất |
| Tuyển thẳng hoặc diện thành tích | Quyết định, chứng nhận, danh sách đối tượng | Thành tích nào, cấp nào, lĩnh vực phù hợp, thời hạn; có chỉ tiêu giới hạn và thứ tự ưu tiên khi vượt chỉ tiêu hay không |
| Xét tuyển kết hợp | Nhiều loại minh chứng | Minh chứng nào là điều kiện bắt buộc, minh chứng nào tạo điểm; trọng số, quy đổi và cách xử lý thiếu một thành phần |
| Phỏng vấn, năng khiếu hoặc hồ sơ chuyên môn | Kết quả đánh giá do hội đồng/chủ thể được chỉ định thực hiện | Thang đánh giá, cấu phần bắt buộc, điểm liệt, người chấm, xử lý chênh lệch, kết quả đánh giá lại |

Không mặc định phương thức nào cũng dùng tổng điểm. Một diện tuyển thẳng có thể vận hành bằng điều kiện và thứ tự ưu tiên thay vì công thức số. Nhưng nếu số người đủ điều kiện vượt số suất được phép nhận thì vẫn phải có quy tắc phân bổ được phê duyệt.

Với kết quả nhiều lần dự thi, cần hỏi rõ: lấy điểm cao nhất của một lần thi hoàn chỉnh, dùng lần gần nhất hay được ghép điểm thành phần giữa các lần? Nếu chính sách chỉ cho dùng một lần thi, không được ghép phần toán của lần thứ nhất với phần ngôn ngữ của lần thứ hai để tạo một kết quả không tồn tại.

Với một hồ sơ đủ nhiều tổ hợp học bạ, cần chỉ rõ tổ hợp do người dự tuyển chọn hay hệ thống chọn tổ hợp có lợi nhất theo phạm vi đã công bố. Cách chọn phải truy vết được; không tự tạo tổ hợp ngoài danh mục.

## 5. Cấu trúc bộ tiêu chí có thể vận hành

### 5.1. Mỗi tiêu chí cần đủ thông tin để ra quyết định

Một tiêu chí chỉ ghi “có chứng chỉ hợp lệ” còn bỏ ngỏ nhiều quyết định. Mô tả đầy đủ nên có:

- **Mã và mục đích:** xác định đối tượng, kiểm tra ngưỡng, tính điểm, ưu tiên hay phá đồng hạng.
- **Phạm vi:** chương trình, phương thức, đợt, phiên bản chính sách.
- **Đầu vào:** trường dữ liệu, đơn vị, thang điểm, nguồn phát hành, minh chứng.
- **Phép đánh giá:** toán tử, ngưỡng bao gồm hay không bao gồm, công thức hoặc danh mục chấp nhận.
- **Cách kết hợp:** tất cả điều kiện cùng đạt hay chỉ cần một nhóm; nhóm nào ưu tiên.
- **Dữ liệu thiếu:** được bổ sung, chờ xác minh, không áp dụng hoặc không đạt sau hạn.
- **Kết quả:** đạt, không đạt, chưa đủ dữ liệu; mã lý do và ảnh hưởng bước tiếp theo.
- **Trách nhiệm:** ai xác minh, ai được sửa, trường hợp nào cần phê duyệt ngoại lệ.
- **Dấu vết:** dữ liệu và phiên bản minh chứng đã dùng, thời điểm đánh giá, lần chạy.

### 5.2. Tách điều kiện bắt buộc, điểm và ưu tiên

Giả sử một phương thức kết hợp yêu cầu đồng thời:

```text
Đủ điều kiện = Đúng đối tượng
              AND Minh chứng bắt buộc đã xác minh
              AND Đạt ngưỡng học tập
              AND Đạt ngưỡng thành phần bắt buộc

Điểm xét = Công thức điểm gốc + Điểm ưu tiên được chấp nhận
```

Điểm ưu tiên không tự bù một điều kiện bắt buộc bị trượt, trừ khi văn bản áp dụng quy định rõ cơ chế đó. Ví dụ giả định yêu cầu từng môn ít nhất 5,00: hồ sơ có trung bình cao nhưng một môn 4,90 vẫn không đủ điều kiện.

“Ưu tiên” cũng cần tách thành hai loại:

1. **Cộng điểm:** làm thay đổi điểm xét theo công thức và mức trần xác định.
2. **Ưu tiên thứ tự:** chỉ so sánh sau các khóa xếp hạng trước đó; không làm thay đổi điểm xét.

Không biến một nhãn ưu tiên thành cả cộng điểm lẫn ưu tiên đồng hạng nếu chính sách không cho phép áp dụng đồng thời.

### 5.3. Bảng quy tắc cho chính sách giả định

`AH-TS-2030-v1` chỉ minh họa tuyển bằng hai phương thức; không triển khai phương thức khác trong đợt này.

| Mã | Phạm vi | Quy tắc | Thiếu hoặc không đạt |
|---|---|---|---|
| C01 | Cả HB và NL | Đối tượng dự tuyển thuộc danh mục của đợt, đã xác minh điều kiện hoàn thành bậc học đầu vào theo chính sách giả định | Chờ bổ sung trước hạn; không đủ điều kiện nếu chưa đạt khi chốt |
| C02 | Cả HB và NL | Lựa chọn chương trình và phương thức được tiếp nhận đúng hạn | Lựa chọn ngoài hạn không được đưa vào lần chạy của đợt |
| HB01 | HB | Có điểm tổng kết lớp 12 của Toán, Ngữ văn, Tiếng Anh, thang 0–10, từ học bạ đã xác minh | Chưa đủ dữ liệu; không thay điểm thiếu bằng 0 |
| HB02 | HB | Từng môn ≥ 5,00 và trung bình ba môn ≥ 6,50 | Không đủ điều kiện HB |
| HB03 | HB | Điểm gốc bằng trung bình ba môn nhân 10 | Chỉ tính sau khi HB01 và HB02 đạt |
| NL01 | NL | Kết quả từ kỳ thi giả định `NL-AH-2030`, tổng điểm hợp lệ trong khoảng 0–1.200, có điểm thành phần định lượng | Kết quả ngoài nguồn/năm được chấp nhận không dùng cho NL |
| NL02 | NL | Tổng điểm gốc của kỳ thi ≥ 720 | Không đủ điều kiện NL |
| NL03 | NL | Điểm gốc quy đổi bằng tổng điểm kỳ thi × 100 / 1.200 | Không ghép kết quả từ nhiều lần dự thi |
| UT01 | Cả HB và NL | Cộng đúng 1,00 điểm nếu có diện `U1` đã xác minh; không thuộc diện được ghi nhận 0,00 | Diện đang xác minh không được tự coi là đã được cộng hoặc đã bị từ chối |
| DX01 | Cả HB và NL | Điểm xét = min(100, điểm gốc + điểm ưu tiên); làm tròn một lần đến hai chữ số thập phân theo quy tắc nửa lên | Sai thang điểm hoặc công thức thì dừng đánh giá để sửa dữ liệu/cấu hình |
| XH01 | HB | Xếp điểm xét giảm dần, rồi điểm Toán, Ngữ văn, Tiếng Anh lần lượt giảm dần | Nếu còn bằng nhau ở ranh giới chỉ tiêu, dùng thủ tục đồng hạng đã công bố |
| XH02 | NL | Xếp điểm xét giảm dần, rồi điểm thành phần định lượng giảm dần | Nếu còn bằng nhau ở ranh giới chỉ tiêu, dùng thủ tục đồng hạng đã công bố |
| PB01 | Cả HB và NL | Phân bổ NL trước; người đã có suất NL không chiếm suất HB; sau đó phân bổ HB | Không lấy một người làm hai suất nhập học |

Trong ví dụ, thủ tục cuối cho nhóm đồng hạng tại ranh giới là bốc thăm có giám sát theo phụ lục giả định `AH-DH-2030-v1`, lưu biên bản và kết quả thứ tự. Không tự bốc thăm trong lần chạy xét; nhóm này được chuyển sang trạng thái chờ hoàn tất thủ tục, chưa phát hành kết quả cuối cho phần chỉ tiêu bị ảnh hưởng. Cơ sở thật phải xác minh thủ tục nào được phép dùng, không mặc định bốc thăm là hợp lệ ở mọi nơi.

### 5.4. Điểm chuẩn hóa không tự tạo ra tính tương đương

Đưa hai loại điểm về thang 100 chỉ làm đồng nhất cách biểu diễn. Phân bố điểm, độ khó, ý nghĩa đo lường và nhóm người dự tuyển có thể khác nhau. Không được suy luận “90 điểm HB tương đương 90 điểm NL” chỉ từ công thức quy đổi.

Nếu cơ sở dùng bảng quy đổi để so sánh nhiều phương thức trong một nhóm chỉ tiêu, bảng đó phải là thành phần được phê duyệt của chính sách, gắn đúng nguồn điểm và năm/đợt áp dụng. Cần lưu khoảng đầu vào, giá trị đầu ra, quy tắc biên, nội suy nếu có và phiên bản bảng. Khi chưa có căn cứ quy đổi, không tự dựng bảng bằng cảm tính hoặc tự lấy trung bình các phương thức.

### 5.5. Thứ tự tính và làm tròn là một phần của quy tắc

Với ví dụ này:

```text
Điểm HB gốc = ((Toán + Ngữ văn + Tiếng Anh) / 3) × 10
Điểm NL gốc = Tổng điểm kỳ thi × 100 / 1.200
Điểm xét    = làm_tròn_nửa_lên(min(100, Điểm gốc + Ưu tiên), 2)
```

Quy tắc “nửa lên” nghĩa là 88,125 được ghi thành 88,13 khi làm tròn đến hai chữ số thập phân. Không làm tròn trung bình môn rồi mới nhân 10 trong khi công thức đã quy định chỉ làm tròn cuối cùng.

Chính sách cũng cần xác định xếp hạng theo điểm xét đã làm tròn hay giá trị chưa làm tròn. Ví dụ đang dùng **điểm xét đã làm tròn**, sau đó mới dùng các khóa đồng hạng. Không hiển thị cùng một điểm cho hai người nhưng âm thầm dùng số lẻ bị ẩn để quyết định suất cuối.

## 6. Từ bộ tiêu chí đến kết quả có thể giải thích

### 6.1. Luồng xử lý của một lần xét

```mermaid
flowchart TD
    A["Lựa chọn xét tuyển đã tiếp nhận"] --> B["Xác định cơ sở, khóa, đợt và phiên bản chính sách"]
    B --> C["Kiểm tra nguồn và tình trạng minh chứng"]
    C --> D{"Đủ dữ liệu đã xác minh?"}
    D -->|Chưa và còn hạn| E["Chờ bổ sung hoặc xác minh, ghi mã lý do"]
    E --> C
    D -->|Thiếu tại mốc chốt| F["Không đủ điều kiện cho lần chạy, giữ lịch sử"]
    D -->|Có| G{"Đạt mọi điều kiện bắt buộc?"}
    G -->|Không| F
    G -->|Có| H["Tính điểm hoặc xác lập diện xét"]
    H --> I["Chốt ảnh chụp tập hồ sơ đủ điều kiện"]
    I --> J["Xếp hạng, phân bổ theo nhóm chỉ tiêu"]
    J --> K{"Đạt giới hạn suất, chống trùng và thứ tự nguyện vọng?"}
    K -->|Chưa| J
    K -->|Đạt| L["Kiểm tra và phê duyệt kết quả"]
    L --> M["Công bố quyết định và hạn xác nhận"]
    M --> N["Xác nhận, nhập học hoặc xử lý suất được giải phóng"]
```

Các bước kiểm tra trùng và phân bổ có thể phải lặp đến khi thỏa các ràng buộc. Không được hiểu sơ đồ là mỗi bước chỉ chạy đúng một lần trong mọi mô hình tuyển sinh.

Ảnh chụp đầu vào của một lần xét phải bao gồm không chỉ điểm mà cả trạng thái xác minh, lựa chọn đăng ký, ưu tiên, chỉ tiêu và phiên bản chính sách. Người kiểm tra cần tái lập được cùng một kết quả từ cùng một ảnh chụp và các biên bản xử lý đồng hạng liên quan.

### 6.2. Lưu quyết định ở đúng cấp

Một người có thể không đủ điều kiện HB nhưng đủ điều kiện NL. Vì vậy, kết luận “không đủ điều kiện” cần gắn với **lựa chọn chương trình–phương thức–đợt**, không gắn chung vào con người.

| Đối tượng | Dữ liệu cần giữ |
|---|---|
| Người dự tuyển | Định danh phục vụ chống trùng, thông tin cần thiết cho liên hệ và xử lý hồ sơ |
| Lựa chọn xét tuyển | Hồ sơ, chương trình, phương thức, đợt, thứ tự nguyện vọng nếu có |
| Minh chứng | Loại, đơn vị phát hành, mã tham chiếu, dữ liệu trích xuất, trạng thái xác minh, phiên bản |
| Kết quả đánh giá tiêu chí | Mã tiêu chí, kết quả, giá trị dùng, lý do, người hoặc quy trình đánh giá |
| Kết quả tính điểm | Điểm gốc, từng khoản cộng, điểm sau giới hạn, điểm cuối và công thức |
| Lần chạy xét | Mốc chốt, chính sách, ảnh chụp dữ liệu, chỉ tiêu, người thực hiện, tình trạng phê duyệt |
| Kết quả phân bổ | Vị trí trong đúng danh sách, suất đang giữ, lý do không phân bổ, trạng thái chờ |
| Quyết định chính thức | Số/mã quyết định, người phê duyệt, thời điểm hiệu lực, thông báo đã phát hành |

Không cần đưa toàn bộ bản sao minh chứng cá nhân vào mọi màn hình báo cáo. Người dự tuyển được xem kết quả và lý do của mình; nhân sự nghiệp vụ chỉ xem dữ liệu thuộc trách nhiệm. Danh sách công bố phải theo phạm vi và cách che thông tin được phê duyệt tại cơ sở.

### 6.3. Ba trạng thái đánh giá tối thiểu

- **Đạt:** có đủ dữ liệu đã được chấp nhận và thỏa tiêu chí.
- **Không đạt:** dữ liệu hợp lệ cho thấy không thỏa, hoặc hết hạn mà vẫn thiếu điều kiện bắt buộc theo quy tắc đã công bố.
- **Chưa thể kết luận:** còn thiếu minh chứng, chưa xác minh hoặc đang xử lý kết quả điều chỉnh trong khoảng thời gian được phép.

“Chưa thể kết luận” cần mã lý do và thời hạn xử lý. Đây không phải chỗ giữ hồ sơ vô thời hạn. Đến mốc chốt phải áp dụng đúng quy tắc về hồ sơ chưa hoàn tất, đồng thời giữ nguyên lịch sử từng lần đánh giá.

## 7. Sản phẩm mẫu: hai phương thức cho bốn suất

### 7.1. Dữ liệu đầu vào

Áp dụng đúng `AH-TS-2030-v1`, chương trình `CNTT-AH`, khóa `K2030`, đợt `D1-2030`. Sáu người đều có lựa chọn HB đúng hạn; A đến E có thêm lựa chọn NL đúng hạn. Những điều kiện chung không nêu ngoại lệ đã được xác minh đạt. Diện U1 của A và B đã xác minh; C, D, E được xác minh không thuộc diện U1.

| Người | Toán | Ngữ văn | Tiếng Anh | Điểm NL / 1.200 | Điểm ưu tiên | Ghi chú minh chứng |
|---|---:|---:|---:|---:|---:|---|
| A | 9,00 | 9,00 | 9,00 | 1.080 | 1,00 | Đã xác minh đầy đủ |
| B | 9,00 | 8,70 | 8,70 | 1.116 | 1,00 | Đã xác minh đầy đủ |
| C | 9,50 | 9,00 | 8,50 | 1.068 | 0,00 | Đã xác minh đầy đủ |
| D | 8,50 | 9,00 | 8,90 | 1.056 | 0,00 | Đã xác minh đầy đủ |
| E | 8,00 | 9,20 | 9,20 | 1.044 | 0,00 | Đã xác minh đầy đủ |
| F | 9,50 | 9,00 | Thiếu | Không đăng ký | 0,00 | Còn thiếu điểm Tiếng Anh tại mốc chốt |

Điểm thành phần định lượng của A đến E đều có và đã xác minh; không phát sinh đồng hạng NL trong tập dữ liệu này nên không cần dùng đến chúng để xác định thứ tự. Điểm ưu tiên 0,00 của F không khắc phục được việc thiếu minh chứng học tập.

### 7.2. Tự làm trước khi xem kết quả

1. Hồ sơ nào đủ điều kiện theo từng phương thức tại mốc chốt?
2. Tính điểm HB và NL của A đến E theo đúng thứ tự tính và làm tròn.
3. Phân bổ bốn suất theo thứ tự NL trước, HB sau.
4. Giải thích vì sao không được lấy hai người đầu ở mỗi bảng rồi kết luận đã tuyển bốn người khác nhau.
5. D và E có cùng điểm HB. Ai đứng trước, và căn cứ nằm ở tiêu chí nào?
6. Nếu F bổ sung điểm sau mốc chốt nhưng chưa có quyết định mở lại dữ liệu, lần chạy hiện tại có tự thay đổi không?

### 7.3. Kết quả tự đối chiếu

<details>
<summary>Xem lời giải và bộ kết quả bàn giao của tình huống mẫu</summary>

Các phép tính tiêu biểu:

```text
A: HB = ((9,00 + 9,00 + 9,00) / 3) × 10 + 1,00 = 91,00
   NL = 1.080 × 100 / 1.200 + 1,00                = 91,00

B: HB = ((9,00 + 8,70 + 8,70) / 3) × 10 + 1,00 = 89,00
   NL = 1.116 × 100 / 1.200 + 1,00                = 94,00
```

| Người | Điểm HB | Điểm NL | Điều kiện tại mốc chốt |
|---|---:|---:|---|
| A | 91,00 | 91,00 | Đủ điều kiện cả hai |
| B | 89,00 | 94,00 | Đủ điều kiện cả hai |
| C | 90,00 | 89,00 | Đủ điều kiện cả hai |
| D | 88,00 | 88,00 | Đủ điều kiện cả hai |
| E | 88,00 | 87,00 | Đủ điều kiện cả hai |
| F | Không tính | Không áp dụng | Không đủ điều kiện HB của lần chạy do chưa hoàn tất minh chứng bắt buộc khi chốt |

**Bước 1: phân bổ NL.** Thứ tự là B, A, C, D, E. Hai suất NL thuộc về B và A ở kết quả dự kiến.

**Bước 2: phân bổ HB.** Danh sách điểm ban đầu là A, C, B, D, E. Loại A và B khỏi tập còn cạnh tranh suất HB vì họ đã có suất NL. Thứ tự còn lại là C, D, E. D đứng trước E vì Toán 8,50 > 8,00 theo `XH01`. Hai suất HB thuộc về C và D ở kết quả dự kiến.

**Đối soát:** bốn người được phân bổ là A, B, C, D; NL có hai suất, HB có hai suất; không có người nào giữ hai suất. E là người tiếp theo của danh sách HB còn hiệu lực, đồng thời có thứ tự trong danh sách NL; cần đánh giá lại phạm vi đủ điều kiện khi có đợt gọi bổ sung. F không nằm trong danh sách chờ đủ điều kiện của lần chạy này.

Nếu chỉ lấy A, C từ HB và B, A từ NL thì mới có ba người khác nhau, dù đã đếm bốn dòng kết quả. Đây là lỗi trùng phân bổ, không phải bằng chứng đã sử dụng đủ bốn suất.

Kết quả trên chỉ là **dự kiến** cho đến khi được phê duyệt. Bổ sung của F sau mốc chốt không tự làm thay đổi ảnh chụp hoặc kết quả. Muốn mở lại phải có căn cứ và thẩm quyền theo chính sách, đánh giá tác động đến toàn bộ nhóm liên quan rồi tạo lần chạy mới. Không sửa riêng F và giữ nguyên bảng xếp hạng cũ.

### 7.4. Bộ đầu ra hoàn chỉnh để phê duyệt và bàn giao

Phiếu kết quả `AH-D1-R01` ghi: cơ sở An Hòa; chương trình `CNTT-AH`; khóa `K2030`; đợt `D1-2030`; chính sách `AH-TS-2030-v1`; chương trình đào tạo dự kiến `CT-CNTT-K2030-v1`; ảnh chụp `AH-D1-S01` tại 12:00 ngày 15/07/2030 UTC+07:00; ngày chạy 16/07/2030; chỉ tiêu NL=2, HB=2; công thức và thứ tự theo bảng tiêu chí mục 5.3. Mã ảnh chụp tham chiếu tập lựa chọn, phiên bản minh chứng, trạng thái xác minh, diện ưu tiên và cấu hình chỉ tiêu, không chỉ bảng điểm.

| Người | Đủ điều kiện HB / NL | Kết quả phân bổ R01 | Căn cứ giải thích và xử lý tiếp |
|---|---|---|---|
| A | Có / Có | Giữ 1 suất NL; HB không chiếm suất | NL hạng 2; PB01 ngăn giữ thêm HB |
| B | Có / Có | Giữ 1 suất NL; HB không chiếm suất | NL hạng 1; PB01 ngăn giữ thêm HB |
| C | Có / Có | Giữ 1 suất HB | HB đứng đầu tập còn cạnh tranh sau khi loại người đã có NL |
| D | Có / Có | Giữ 1 suất HB | HB 88,00; Toán 8,50 thắng E theo XH01 |
| E | Có / Có | Chưa được phân bổ | Đứng tiếp theo HB, NL hạng 5 ban đầu; lưu riêng hai vị trí, chưa tự cấp suất khi có chỗ trống |
| F | Không / Không có lựa chọn | Không đủ điều kiện HB ở R01 | Mã lý do `HB01-MISSING-AT-CUTOFF`; thiếu Tiếng Anh khi chốt, không đưa vào hàng chờ đủ điều kiện |

Phiếu đối soát kèm theo ghi **4 người duy nhất, NL 2/2, HB 2/2, 0 người giữ hai suất, 0 người chưa đủ điều kiện được nhận**. Nhân sự kiểm tra ký xác nhận việc tái lập điểm và thứ tự từ S01; người có thẩm quyền mới phê duyệt quyết định. Không đưa E và F vào cùng một trạng thái “trượt”: E đủ điều kiện nhưng hết suất, F thiếu điều kiện cho lần chạy.

Để khép kín nhánh bình thường của ví dụ, bổ sung giả định: kết quả R01 được phê duyệt bằng quyết định giả định `AH-QD-D1-01` ngày 17/07/2030; A, B, C, D đều xác nhận không muộn hơn 17:00 ngày 20/07/2030. Bộ bàn giao lưu bốn thông báo gắn quyết định, phương thức được nhận và hạn phản hồi; bốn sự kiện xác nhận có thời điểm; số xác nhận NL=2, HB=2. **Chưa kết luận đã nhập học:** trạng thái và minh chứng nhập học được xử lý ở quy trình sau. E giữ kết quả chờ theo phạm vi được phê duyệt; F giữ lý do không đủ, không xóa hồ sơ.

**Các điều kiện nghiệm thu Given–When–Then của bộ đầu ra:**

| Mã | Given | When | Then |
|---|---|---|---|
| AC01 | Ảnh chụp S01, v1 và chỉ tiêu NL=2/HB=2 đã cố định | Chạy lại cùng dữ liệu | Tạo cùng điểm và phân bổ A/B ở NL, C/D ở HB; không tạo thêm suất |
| AC02 | R01 chưa được phê duyệt | Cán bộ xem kết quả | Chỉ thấy nhãn dự kiến; chưa phát hành thông báo trúng tuyển chính thức |
| AC03 | F thiếu điểm ở S01, nộp bản bổ sung sau chốt | Tiếp nhận bản mới khi chưa có quyền mở lại | Lưu minh chứng mới và tình trạng xử lý; R01/S01 không đổi |
| AC04 | Hai yêu cầu đủ điều kiện cùng cạnh tranh một suất được phép cấp | Cả hai yêu cầu cấp suất | Tối đa một yêu cầu thành công; yêu cầu còn lại không phát hành thông báo trúng tuyển, gửi lại yêu cầu thành công không tạo thêm suất |

Nhánh ngoại lệ AC03 không làm hợp lệ hóa hồi tố hồ sơ F. Nếu có quyết định mở lại, tạo S02/R02 liên kết lần trước, đánh giá toàn bộ tập bị ảnh hưởng và phê duyệt lại theo phạm vi cho phép; không sửa R01 tại chỗ. AC04 chỉ kiểm chứng an toàn cấp suất; người được chọn vẫn phải đúng thứ tự đã phê duyệt, không mặc định “ai bấm trước thắng”.

### 7.5. Vì sao chọn thiết kế này?

1. **Kết luận ở cấp lựa chọn, phân bổ ở cấp người và nhóm chỉ tiêu:** A có hai lựa chọn đủ điều kiện nhưng chỉ một suất. Nhờ đó không biến đủ điều kiện ở nhiều phương thức thành nhiều người nhập học.
2. **Ảnh chụp và phiên bản cố định:** có thể tái lập R01, giải thích sai lệch khi minh chứng đổi và xác định đúng nhóm bị tác động; liên kết “chính sách mới nhất” không đáp ứng được việc này.
3. **Tách mã lý do khỏi thứ hạng:** E chờ do hết suất khác F chưa đủ điều kiện; vận hành mới biết ai có thể được xét bổ sung và ai phải giải quyết thiếu minh chứng.
4. **Phê duyệt, xác nhận, nhập học là ba mốc riêng:** một bảng phân bổ hợp lệ chưa cho quyền công bố và một xác nhận đúng hạn chưa chứng minh hoàn thành nhập học.

</details>

## 8. Các ngoại lệ thường làm sai kết quả

### 8.1. Nhiều nguyện vọng và nhiều chương trình

Ví dụ ở trên chỉ có một chương trình, nên không giải bài toán ưu tiên giữa các chương trình. Khi có nhiều nguyện vọng, phải thêm ít nhất:

- Thứ tự ưu tiên nào do người dự tuyển chọn và còn được đổi đến khi nào.
- Một người được giữ tối đa bao nhiêu kết quả ở từng giai đoạn.
- Quy tắc xét nguyện vọng cao hơn, điều kiện giải phóng lựa chọn thấp hơn.
- Phân bổ chỉ tiêu cấp chương trình hay nhóm chương trình.
- Nếu có cơ chế phối hợp kết quả bên ngoài, nguồn kết quả cuối và thời điểm đồng bộ là gì.

Không dùng quy tắc “NL trước HB” của ví dụ để suy ra “NL ở nguyện vọng thấp hơn thắng HB ở nguyện vọng cao hơn”. Hai chiều ưu tiên này khác nhau, cần đặc tả thứ tự áp dụng chung.

### 8.2. Hai yêu cầu tranh suất cuối

Một suất vừa được giải phóng có thể xuất hiện trên màn hình của hai cán bộ. Cả hai cùng thấy còn một suất và cùng phê duyệt hai người khác nhau sẽ làm vượt chỉ tiêu.

Yêu cầu nghiệp vụ cần giữ:

- Việc giữ hoặc cấp suất chỉ thành công khi sức chứa còn khả dụng ở đúng nhóm chỉ tiêu tại thời điểm quyết định.
- Chỉ một yêu cầu được nhận suất cuối; yêu cầu còn lại nhận kết quả rõ ràng và không phát hành thông báo trúng tuyển sai.
- Gửi lại cùng yêu cầu không sinh thêm suất hoặc thêm quyết định.
- Nếu dùng giữ chỗ tạm thời, phải có chủ thể giữ, thời hạn, điều kiện giải phóng và dấu vết.

Đây là ràng buộc chống phân bổ vượt chỉ tiêu. Không đồng nhất nó với cách giữ chỗ lớp học phần: mỗi bài toán có nhóm chỉ tiêu, thời hạn và quyết định pháp lý/nghiệp vụ riêng.

### 8.3. Danh sách chờ và gọi bổ sung

Danh sách chờ phải gắn chương trình, đợt, phương thức/nhóm chỉ tiêu, lần chạy và phiên bản chính sách. Một vị trí chờ không có ý nghĩa nếu không biết thuộc danh sách nào.

Khi A hoặc B không xác nhận suất NL, không tự chuyển E vào suất HB chỉ vì E đứng tiếp theo ở HB. Trước hết xác định suất được giải phóng thuộc nhóm nào, người nào đủ điều kiện cho nhóm đó, họ đã giữ kết quả khác chưa, và có được chuyển phương thức hoặc gọi bổ sung trong giai đoạn này không.

Chính sách phải chỉ rõ khi nào kết quả đủ điều kiện trước đó còn được dùng, có cần xác minh lại, thời hạn phản hồi lời mời và xử lý quá hạn. Gọi bổ sung không được làm một người đang giữ suất khác bị đếm hai lần. Nếu chưa có quy trình gọi bổ sung được phê duyệt, không suy ra quyền nhận thêm người từ danh sách dự kiến.

### 8.4. Khiếu nại, phúc khảo và kết quả thay đổi

Phân biệt ba tình huống:

1. **Sửa dữ liệu hồ sơ:** cơ sở nhập sai một điểm đã có trên minh chứng.
2. **Khiếu nại việc áp dụng tiêu chí:** dữ liệu đúng nhưng áp sai công thức, ngưỡng hoặc phiên bản.
3. **Phúc khảo tại nơi tổ chức thi:** đơn vị có thẩm quyền thay đổi kết quả thi gốc, tạo minh chứng mới hoặc kết quả đính chính.

Mỗi tình huống cần nguồn xác nhận, thẩm quyền, thời hạn và cách xử lý riêng. Không nhận lời khai “đang phúc khảo” làm điểm mới đã được xác nhận. Cũng không sửa đè bản điểm cũ khi đã có bản chính thức thay thế.

Ví dụ E được đơn vị tổ chức thi điều chỉnh kết quả NL sau công bố. Cần kiểm tra việc dùng kết quả điều chỉnh có được áp dụng hồi tố cho đợt này không. Nếu có, phải xác định tập hồ sơ và các quyết định bị ảnh hưởng, xử lý theo văn bản và tạo dấu vết phê duyệt. Không chỉ nâng vị trí E mà bỏ qua người đang giữ suất bị tác động.

### 8.5. Công nhận tín chỉ và điều kiện học tập sau nhập học

Một chứng chỉ được chấp nhận để xét tuyển không tự động là quyết định công nhận tín chỉ. Khi người học đề nghị miễn hoặc công nhận học phần:

- Xác định họ thuộc khóa và phiên bản chương trình đào tạo nào.
- Dùng chính sách công nhận tín chỉ của cơ sở đang có hiệu lực cho hồ sơ đó.
- Đối chiếu học phần, chuẩn đầu ra, khối lượng, thời hạn minh chứng và thẩm quyền phê duyệt theo chính sách.
- Lưu quyết định công nhận riêng, không suy ra từ điểm tuyển sinh.

Kết quả công nhận, học lại, điểm sau phúc khảo hay lần thi bổ sung có thể ảnh hưởng kiểm tra tiên quyết về sau, nhưng không nên bị gom vào bộ tiêu chí tuyển sinh. Ví dụ “đủ điều kiện vào chương trình CNTT-AH” chưa chứng minh người học đủ điều kiện đăng ký một lớp học phần có tiên quyết trong kỳ đầu.

Với người đã nhập học khóa K2030, việc đăng ký phải đối chiếu `CT-CNTT-K2030-v1`, kết quả học phần được công nhận và chính sách học vụ áp dụng. Kiểm tra trùng lịch dùng các buổi của lớp học phần trong đúng kỳ học, không dùng ngày tuyển sinh; một lần đăng ký học lại cũng không được ghi đè lần đăng ký hay lần thi trước. Đây là ranh giới bàn giao dữ liệu sang quản lý đào tạo, không phải điều kiện tuyển sinh bổ sung tự đặt ra.

### 8.6. Rút hồ sơ, gian lận hoặc minh chứng không còn được chấp nhận

Cần tách việc người dự tuyển chủ động rút lựa chọn khỏi việc cơ sở hủy kết quả do minh chứng không hợp lệ. Cả hai có thể giải phóng suất nhưng có căn cứ, thẩm quyền, thông báo và quyền khiếu nại khác nhau.

Không xóa hồ sơ để “làm sạch” danh sách. Giữ trạng thái kết thúc, lý do, quyết định và quan hệ đến suất đã giải phóng. Phạm vi lưu giữ dữ liệu cá nhân phải theo chính sách được áp dụng, không mặc định lưu vô thời hạn.

## 9. Kiểm chứng bộ tiêu chí trước khi mở đăng ký

Các ca kiểm chứng dưới đây là đầu vào cần thiết cho việc thống nhất chính sách và yêu cầu nghiệp vụ. Chúng không thay cho quá trình phê duyệt tại cơ sở.

| Ca | Dữ kiện | Kỳ vọng theo ví dụ giả định |
|---|---|---|
| Sát ngưỡng môn | Một môn 4,99; trung bình vẫn cao | Không đủ HB; điểm ưu tiên không bù được HB02 |
| Đúng ngưỡng | Mỗi môn ≥ 5,00, trung bình đúng 6,50 | Đạt HB02 nếu các điều kiện khác đạt |
| Thiếu điểm | Chưa có điểm Tiếng Anh trước hạn bổ sung | Chờ bổ sung, không tính như 0 và không xếp hạng đủ điều kiện |
| Hết hạn còn thiếu | Vẫn thiếu điểm bắt buộc tại mốc chốt | Không đủ điều kiện cho lần chạy, có mã lý do |
| Sai nguồn | Điểm 1.150 từ kỳ thi không thuộc danh mục NL01 | Không dùng cho NL dù điểm cao |
| Nhiều lần thi | Có hai lần dự thi, từng phần cao ở lần khác nhau | Chỉ chọn kết quả nguyên lần theo quy tắc được công bố; không ghép |
| Điểm và ưu tiên vượt trần | Điểm gốc 99,50, ưu tiên 1,00 | Điểm xét 100,00 theo DX01 |
| Đồng điểm cuối | D và E cùng HB 88,00 | D đứng trước vì Toán cao hơn |
| Đồng mọi khóa | Bằng toàn bộ khóa xếp hạng tại ranh giới | Chờ thủ tục đồng hạng; chưa tự cấp vượt chỉ tiêu |
| Hai phương thức | Một người đứng trong nhóm nhận của cả HB và NL | Chỉ giữ một suất theo PB01 và phân bổ lại suất còn lại |
| Tranh suất cuối | Hai cán bộ cấp cùng một suất trống | Tối đa một quyết định giữ/cấp suất thành công |
| Gửi lại thao tác | Lặp lại yêu cầu cấp suất đã thành công | Không tạo suất hoặc quyết định thứ hai |
| Bản điểm đính chính | Điểm thay đổi sau mốc chốt | Không tự sửa lần chạy; áp dụng quy trình mở lại/điều chỉnh có thẩm quyền |
| Hai phiên bản chính sách | Hồ sơ đã xét theo v1, có v2 cho đợt khác | Không tự áp v2 cho hồ sơ v1 |
| Chứng chỉ tuyển sinh | Chứng chỉ đã tạo lợi thế khi tuyển | Không tự công nhận tín chỉ sau nhập học |

Ngoài kết quả từng hồ sơ, cần kiểm chứng các bất biến của toàn đợt:

- Số suất đã phân bổ không vượt chỉ tiêu của từng nhóm và tổng phạm vi được phê duyệt.
- Một người không giữ số suất vượt giới hạn được phép ở giai đoạn hiện tại.
- Mọi người được phân bổ đều đạt các điều kiện bắt buộc của đúng phương thức.
- Mọi điểm và vị trí đều có thể giải thích bằng dữ liệu, công thức, thứ tự ưu tiên và chính sách đã lưu.
- Không có hồ sơ chờ xác minh bị coi như đã đạt, cũng không bị loại sớm trái hạn bổ sung.
- Lần chạy chưa phê duyệt không được trình bày như quyết định trúng tuyển chính thức.

## 10. Bộ đầu ra cần bàn giao cho vận hành tuyển sinh

Phân tích hoàn tất không chỉ tạo danh sách các phương thức. Bộ đầu ra nên bao gồm:

1. **Danh mục phương thức mở cho đợt:** chương trình, đối tượng, nguồn minh chứng và giới hạn áp dụng.
2. **Ma trận tiêu chí:** điều kiện bắt buộc, điểm, ưu tiên, đồng hạng, dữ liệu thiếu và mã lý do.
3. **Bản đặc tả công thức:** thang điểm, thứ tự tính, quy đổi, làm tròn, giới hạn, ví dụ sát biên.
4. **Quy tắc phân bổ:** chỉ tiêu, nhiều phương thức, nhiều nguyện vọng, suất cuối, danh sách chờ và điều chuyển.
5. **Bản đồ trách nhiệm:** tiếp nhận, xác minh, sửa dữ liệu, phê duyệt chính sách, phê duyệt kết quả và giải quyết khiếu nại.
6. **Quy trình phiên bản và thay đổi:** mốc chốt, dữ liệu đầu vào, chạy lại, sửa quyết định và thông báo liên quan.
7. **Tập tình huống kiểm chứng:** bình thường, sát ngưỡng, thiếu minh chứng, đồng hạng, trùng người, tranh suất và thay đổi sau công bố.
8. **Quy tắc công bố và truy cập:** ai xem gì, cách giải thích kết quả, cách bảo vệ minh chứng cá nhân.

### Câu hỏi chốt với hội đồng tuyển sinh

- Một người đủ nhiều phương thức được giữ kết quả nào, và có khác với thứ tự nguyện vọng không?
- Mỗi điều kiện thiếu sẽ làm hồ sơ chờ, bị loại hay được xét ở phương thức khác?
- Ai chịu trách nhiệm về tính tương đương khi quy đổi nhiều nguồn điểm?
- Nếu đồng hạng đúng suất cuối, quy tắc nào đã được công bố để kết thúc quyết định?
- Điểm điều chỉnh sau công bố tác động đến ai, và thẩm quyền xử lý thuộc về ai?
- Khi một người không nhập học, suất được trả về nhóm nào và ai được gọi tiếp?
- Chương trình đào tạo áp dụng cho khóa đã xác định chưa, và điều kiện sau nhập học đã được tách khỏi tuyển sinh chưa?

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Cộng ưu tiên để cứu hồ sơ có môn 4,90 trong HB | Gộp ngưỡng bắt buộc với công thức điểm; nhận người chưa đạt HB02 | Đánh giá HB01/HB02 trước HB03/UT01; sai: trung bình cao nên cho qua → đúng: không đủ HB, ghi điều kiện môn bị thiếu |
| Làm tròn trung bình thành 6,50 rồi kiểm tra ngưỡng | Dùng số hiển thị thay giá trị tính; người dưới ngưỡng lọt vào xếp hạng | Kiểm tra ngưỡng bằng giá trị chưa làm tròn; chỉ làm tròn điểm cuối theo DX01, lưu cả thành phần và công thức |
| So HB 90 với NL 89 để chọn phương thức tốt hơn | Nhầm cùng thang điểm với tương đương; phá quy tắc phân bổ đã công bố | Không xếp chung nếu chưa có quy đổi được phê duyệt; trong v1 xét NL trước, rồi HB cho người chưa có NL |
| Lấy hai dòng đầu mỗi bảng và báo đủ bốn người | Chỉ đếm lựa chọn, không đối soát định danh; A chiếm hai suất trong ví dụ | Áp PB01, loại người đã có NL khỏi tập nhận HB rồi đếm người duy nhất; kỳ vọng A/B/C/D thay vì A/C/B/A |
| Điểm Tiếng Anh trống được thay 0 hoặc bỏ qua | Không có trạng thái thiếu minh chứng; gây loại sớm hoặc nhận sai | Trước hạn: chờ bổ sung với mã lý do; khi chốt vẫn thiếu: không đủ HB cho lần chạy, không tính điểm giả |
| Sửa điểm hay ngưỡng ngay trên bản đã công bố | Không khóa ảnh chụp và phiên bản; không giải thích được người bị thay thế sau phúc khảo | Giữ S01/R01 và nguồn cũ; xác minh bản đính chính, kiểm tra hiệu lực, lấy quyết định mở lại rồi tạo lần chạy liên kết, phê duyệt tác động toàn nhóm |

## Bài thực hành

Các bài dưới đây là **bốn bộ dữ liệu độc lập**, không cộng dồn hồ sơ hoặc chỉ tiêu. Dùng tiêu chí giả định An Hòa trong mục 5.3 trừ khi đề ghi rõ chính sách bổ sung. Mọi điều kiện chung, lựa chọn đúng hạn và minh chứng không nêu ngoại lệ đều đã xác minh; diện ưu tiên không nêu là không thuộc U1.

### Bài 1. Tách điều kiện và điểm xét

Ba người chỉ đăng ký HB của D1-2030: H có Toán/Ngữ văn/Tiếng Anh lần lượt 4,90/9,80/9,90 và U1 đã xác minh; I có 5,00/7,00/7,50; J có 6,49/6,50/6,50. Tất cả điểm hợp lệ thang 0–10.

**Đầu ra:** bảng cho từng người gồm trung bình chưa làm tròn, kết quả HB02, điểm xét nếu được phép tính và mã tiêu chí giải thích. Nêu vì sao màn hình hiển thị trung bình J là 6,50 không đủ để cho J qua ngưỡng.

### Bài 2. Thiếu minh chứng và bản đính chính sau chốt

K đã đăng ký HB đúng hạn nhưng chưa có điểm Tiếng Anh lúc 16:00 ngày 12/07/2030; sau đó vẫn thiếu tại 12:00 ngày 15/07/2030. L có kết quả NL hợp lệ 900 được dùng trong S01; ngày 18/07/2030 có bản đính chính chính thức lên 960, chưa có quyết định cho phép áp dụng hồi tố hay mở lại đợt. L không có U1.

**Đầu ra:** bốn dòng quyết định: K trước hạn bổ sung, K tại chốt, L trong R01, L khi nhận bản đính chính. Mỗi dòng ghi trạng thái, dữ liệu được dùng, hành động và điều không được tự làm; tính điểm NL tương ứng với cả hai bản của L nhưng phân biệt điểm đã dùng và điểm chỉ tính đối chiếu.

### Bài 3. Trùng phương thức và đồng mọi khóa xếp hạng

Trong một bộ kiểm thử độc lập của D1-2030 vẫn có NL=2/HB=2. P và Q đều đăng ký HB/NL; điểm ba môn HB của mỗi người đều là 9,00, tổng NL của P=1.100, Q=1.080. R, S, T chỉ đăng ký HB, điểm cả ba môn của cả ba người đều là 8,50. Không ai thuộc U1. Tất cả dữ liệu được chấp nhận ở mốc chốt. Khi cần thủ tục đồng hạng, biên bản hợp lệ theo `AH-DH-2030-v1` cho thứ tự S, R, T.

**Đầu ra:** lập bảng điểm và phân bổ **trước** khi có biên bản; ghi phần kết quả phải chờ. Sau đó lập bảng phân bổ **sau** biên bản, đối soát chỉ tiêu và người duy nhất. Nêu vì sao không dùng mã hồ sơ R/S/T làm khóa phụ tự phát.

### Bài 4. Đặc tả gọi bổ sung và bảo vệ suất cuối

Tình huống riêng: một suất NL của D1 được giải phóng hợp lệ. Danh sách gọi bổ sung đã được phê duyệt gồm U, V, W theo đúng thứ tự; cả ba đủ điều kiện NL, chưa giữ suất nào, không có đồng hạng. Phụ lục giả định `AH-BS-2030-v1` áp dụng cho tình huống này quy định: chỉ người đầu danh sách còn đủ điều kiện được mời; lời mời giữ một suất 24 giờ kể từ thời điểm phát hành; chỉ nhận xác nhận có thời điểm ghi nhận **trước** lúc hết hạn; đến hạn chưa xác nhận thì giải phóng, mới gọi người tiếp theo; không chuyển chỉ tiêu sang HB.

Hai cán bộ cùng yêu cầu mời U và V; yêu cầu cho U còn bị gửi lại do màn hình mất phản hồi. U không xác nhận trong 24 giờ. Sau khi hết hạn có bản điểm phúc khảo của W, nhưng chưa có quyết định mở lại danh sách.

**Đầu ra:** ít nhất bốn điều kiện Given–When–Then phủ đúng thứ tự, tranh suất cuối, gửi lại, quá hạn và bản điểm thay đổi; kèm các trường tối thiểu của bản ghi lời mời để tra cứu ai đang giữ suất và căn cứ gọi tiếp. Không đề xuất tự nâng W chỉ vì nhận được bản điểm mới.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

**Bài 1.**

| Người | Trung bình trước làm tròn | HB02 | Điểm xét được dùng | Giải thích |
|---|---:|---|---|---|
| H | 8,20 | Không đạt | Không tính để xếp hạng | Toán 4,90 < 5,00; U1 không bù điều kiện môn bắt buộc |
| I | 6,50 | Đạt | 65,00 | Từng môn đạt 5,00 và trung bình đúng ngưỡng bao gồm 6,50; ưu tiên 0,00 |
| J | 19,49 / 3 = 6,49666… | Không đạt | Không tính để xếp hạng | Trung bình thực < 6,50; không làm tròn trước để vượt HB02 |

Giá trị hiển thị không thay điều kiện tính. Với J, phải so sánh trước làm tròn hoặc đối chiếu tổng 19,49 < 19,50; không dùng hai chữ số trên màn hình làm dữ liệu quyết định.

**Bài 2.**

| Thời điểm/đối tượng | Trạng thái và dữ liệu | Hành động đúng và giới hạn |
|---|---|---|
| K lúc 16:00 ngày 12/07 | Chưa thể kết luận HB; thiếu Tiếng Anh, vẫn trước hạn 17:00 | Ghi yêu cầu bổ sung và mã HB01; không thay thiếu bằng 0, không coi đã đủ điều kiện |
| K tại chốt 15/07 | Không đủ điều kiện HB của R01 | Giữ lịch sử chờ và lý do thiếu tại chốt; không xếp vào nhóm chờ đủ điều kiện |
| L trong R01 | Dùng bản 900 ở S01; điểm NL 900 × 100 / 1.200 = 75,00 | Lưu bản nguồn và DX01; điểm hợp lệ không tự đảm bảo có suất |
| L ngày 18/07 | Bản chính thức mới là 960; điểm đối chiếu 80,00, chưa phải điểm thay thế trong R01 | Lưu quan hệ đính chính, xác định phạm vi tác động và xin xử lý theo thẩm quyền; chưa sửa S01/R01 hay phát thông báo thay thế |

Tính được điểm từ bản mới khác với được phép dùng điểm ấy cho đợt đã chốt. Nếu cho phép hồi tố, cần lần chạy mới và xử lý các quyết định bị ảnh hưởng, không chỉ sửa một dòng của L.

**Bài 3.**

| Người | Điểm HB | Điểm NL | Phân bổ trước biên bản | Phân bổ sau biên bản S, R, T |
|---|---:|---:|---|---|
| P | 90,00 | 91,67 | NL hạng 1, giữ 1 suất NL, không chiếm HB | Giữ nguyên NL |
| Q | 90,00 | 90,00 | NL hạng 2, giữ 1 suất NL, không chiếm HB | Giữ nguyên NL |
| R | 85,00 | Không đăng ký | Chờ xử lý nhóm đồng hạng tranh 2 suất HB | Nhận HB, thứ 2 theo biên bản |
| S | 85,00 | Không đăng ký | Chờ xử lý nhóm đồng hạng tranh 2 suất HB | Nhận HB, thứ 1 theo biên bản |
| T | 85,00 | Không đăng ký | Chờ xử lý nhóm đồng hạng tranh 2 suất HB | Đủ điều kiện nhưng ngoài 2 suất HB |

P có NL = 1.100 × 100 / 1.200, làm tròn cuối thành 91,67. R/S/T bằng nhau cả điểm xét lẫn ba khóa môn; trước biên bản, chưa được tự chọn hai người hoặc nhận cả ba, chưa phê duyệt cuối phần kết quả bị ảnh hưởng. Sau biên bản: tổng bốn người duy nhất P/Q/S/R, NL 2/2, HB 2/2. Mã hồ sơ không phải khóa đã công bố trong XH01 nên không được thay cho thủ tục đồng hạng; việc xử lý phải lưu tham chiếu biên bản để tái lập.

**Bài 4.** Có thể viết năm ca nghiệm thu:

| Ca | Given | When | Then |
|---|---|---|---|
| 4.1 | Một suất NL trống, U đứng đầu, chưa ai giữ suất | Hai yêu cầu mời U/V đến cùng lúc | Chỉ U được phép giữ suất; V không được cấp dù gửi trước, tổng giữ không vượt 1 |
| 4.2 | Yêu cầu mời U đã thành công, có mã yêu cầu gốc | Gửi lại cùng yêu cầu | Trả cùng kết quả/lời mời; không tạo lời mời, thời hạn mới hoặc suất giữ thứ hai |
| 4.3 | Lời mời U còn hiệu lực và chưa có phản hồi | Cán bộ yêu cầu mời V | Không cấp suất đang được U giữ; giải thích trạng thái và mốc hết hạn |
| 4.4 | U chưa xác nhận, thời điểm ghi nhận đã đến hạn 24 giờ | Xử lý hết hạn rồi xét gọi tiếp | U hết hạn, suất được giải phóng trước khi V được mời; xác nhận đến đúng hạn không hợp lệ theo phụ lục của bài này |
| 4.5 | Sau hết hạn có bản phúc khảo của W, chưa được mở lại | Tiếp nhận bản điểm mới | Lưu bản và yêu cầu xử lý; không tự đổi danh sách đã phê duyệt hay hủy lời mời V |

Bản ghi lời mời cần: mã lời mời và mã yêu cầu chống lặp; người dự tuyển; cơ sở/chương trình/khóa/đợt/nhóm NL; phiên bản chính sách và phụ lục; mã danh sách/lần chạy và vị trí căn cứ; mã suất giữ; thời điểm phát hành, hết hạn và múi giờ; trạng thái, thời điểm phản hồi; người thực hiện/phê duyệt và sự kiện giải phóng; tham chiếu thông báo. Những dữ liệu này cho phép phân biệt “còn một chỉ tiêu” với “suất đó đang được giữ”, đồng thời giải thích vì sao người tiếp theo được gọi.

</details>

## Câu hỏi tự kiểm tra

1. Một người không đủ HB có thể vẫn đủ NL không? Kết quả điều kiện nên gắn vào đối tượng nào?
2. Tại sao điểm HB 90,00 và NL 90,00 không tự chứng minh hai hồ sơ có năng lực tương đương?
3. Vì sao ảnh chụp lần chạy cần chứa cả trạng thái xác minh và chỉ tiêu, không chỉ điểm số?
4. Điều gì xảy ra với quyền nhận suất khi hai hồ sơ bằng toàn bộ khóa đã công bố ở ranh giới chỉ tiêu?
5. “Đang xin phúc khảo” và “có kết quả phúc khảo chính thức” khác nhau thế nào; bản chính thức có tự được dùng hồi tố không?
6. Vì sao chứng chỉ được chấp nhận lúc tuyển sinh không tự cho quyền bỏ học phần tiên quyết hay đăng ký lớp trùng lịch?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. **Có.** Mỗi phương thức có nguồn minh chứng và điều kiện riêng. Lưu kết luận theo lựa chọn chương trình–phương thức–đợt và phiên bản chính sách; không gắn nhãn “không đủ” chung cho con người rồi loại cả phương thức còn hợp lệ.
2. **Cùng thang chỉ là cùng cách biểu diễn.** Phân bố, độ khó và ý nghĩa đo lường có thể khác; muốn so sánh chung phải có căn cứ/quy đổi được phê duyệt. V1 dùng chỉ tiêu riêng và PB01, không lấy điểm cao hơn giữa hai loại để chọn tùy ý.
3. **Vì cùng điểm có thể dẫn đến quyết định khác nếu minh chứng chưa được chấp nhận hoặc chỉ tiêu khác.** Thiếu cấu hình, lựa chọn, ưu tiên và trạng thái xác minh sẽ không tái lập được ai đủ điều kiện và ai giữ suất trong lần chạy cũ.
4. **Chưa tự phát sinh quyền nhận suất cho toàn bộ nhóm.** Tạm chờ thủ tục đồng hạng đã công bố ở phần chỉ tiêu bị ảnh hưởng; không tăng chỉ tiêu, chọn ngẫu nhiên bằng hệ thống hay thêm khóa sắp xếp chưa được phép.
5. **Đang xin phúc khảo chỉ là trạng thái yêu cầu; bản chính thức mới là minh chứng kết quả thay thế có nguồn xác nhận.** Dù có bản chính thức, việc dùng hồi tố còn phụ thuộc chính sách, thẩm quyền và quyết định xử lý đợt; phải xem xét cả người khác bị thay đổi kết quả.
6. **Đây là các quyết định khác nhau.** Công nhận tín chỉ/tiên quyết dựa trên học phần, kết quả được công nhận và chương trình của khóa; trùng lịch dựa vào lớp học phần, kỳ học và lần đăng ký. Điểm hay chứng chỉ tuyển sinh không thay cho quyết định học vụ theo chính sách của cơ sở.

</details>

## Checklist nghiệm thu

- [ ] Mỗi phương thức chỉ rõ cơ sở, chương trình, khóa, đợt, phiên bản chính sách và chỉ tiêu áp dụng; không dùng nhãn chung “năm nay”.
- [ ] Mỗi điều kiện có nguồn minh chứng, thang/đơn vị, ngưỡng bao gồm hay không bao gồm, trạng thái thiếu và mã lý do kiểm tra được.
- [ ] Tách ngưỡng bắt buộc khỏi cộng điểm; ca môn dưới ngưỡng và ca trung bình đúng ngưỡng cho kết quả mong đợi.
- [ ] Công thức, trần, thời điểm làm tròn và khóa xếp hạng tái lập đúng điểm của bộ kiểm thử, gồm ca sát ngưỡng.
- [ ] Quy định nhiều lần dự thi và tổ hợp cấm ghép kết quả không tồn tại khi chính sách chỉ cho dùng một lần hoàn chỉnh.
- [ ] Chạy ca nhiều phương thức, đối soát người duy nhất và chỉ tiêu từng nhóm; không giữ trùng suất trái PB01.
- [ ] Ca đồng mọi khóa ở suất cuối dừng ở đúng phần ảnh hưởng, có thủ tục và biên bản thay vì tự thêm khóa sắp xếp.
- [ ] Ca tranh suất cuối và gửi lại chứng minh không vượt sức chứa, không nhân bản lời mời/quyết định và không bỏ qua thứ tự được duyệt.
- [ ] Danh sách chờ, hạn phản hồi, điều kiện giải phóng và quyền gọi tiếp được phê duyệt; hết hạn không tự chuyển suất giữa HB/NL.
- [ ] Bản điểm đính chính hoặc phúc khảo sau chốt không sửa đè lần cũ; lưu nguồn mới, phạm vi tác động và quyết định mở lại nếu có.
- [ ] Kết quả dự kiến, quyết định chính thức, xác nhận và nhập học tách trạng thái; công bố đúng quyền, không lộ toàn bộ minh chứng cá nhân.
- [ ] Bàn giao khóa/chương trình áp dụng sang đào tạo; không suy chứng chỉ tuyển sinh thành công nhận tín chỉ, quyền đăng ký hay miễn kiểm tra tiên quyết/trùng lịch.

## 11. Tóm tắt

Phương thức xét tuyển xác định căn cứ đánh giá; bộ tiêu chí biến căn cứ đó thành điều kiện, điểm và thứ tự có thể kiểm chứng. Muốn có kết quả đáng tin cậy, cần tách rõ hợp lệ, đủ điều kiện, xếp hạng, phân bổ, trúng tuyển và nhập học.

Mỗi kết quả phải gắn đúng cơ sở đào tạo, chương trình, khóa, đợt, minh chứng và phiên bản chính sách. Một bộ tiêu chí tốt giải thích được cả người được nhận lẫn người chưa được nhận, không đếm một người thành nhiều suất, không dùng dữ liệu thiếu như dữ liệu đã xác minh và không âm thầm đổi kết quả đã công bố.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu nguyên tắc và văn bản áp dụng, **không chứng thực các ngưỡng giả định của An Hòa**. Khi triển khai tại Việt Nam, phải kiểm tra văn bản còn hiệu lực và đề án/quyết định của đúng cơ sở, đúng đợt; không lấy hướng dẫn tuyển sinh của nước khác làm quy định trong nước. Dẫn trang gốc chính thức để tra theo tên tài liệu, không giả định đường dẫn trang con hoặc phiên bản mới nhất.

1. **Bộ Giáo dục và Đào tạo – Quy chế tuyển sinh đại học, tuyển sinh cao đẳng ngành Giáo dục Mầm non và các văn bản sửa đổi/hướng dẫn tuyển sinh:** [Cổng thông tin Bộ GDĐT](https://moet.gov.vn/).
   Tra cứu phạm vi phương thức, điều kiện, trách nhiệm cơ sở, công bố và xử lý kết quả theo văn bản áp dụng cho năm/đợt cần triển khai; đối chiếu thêm đề án tuyển sinh của cơ sở.
2. **UCAS – Undergraduate entry requirements:** [UCAS](https://www.ucas.com/).
   Tra cứu cách công bố yêu cầu đầu vào, loại văn bằng/minh chứng và điều kiện riêng của khóa học để đối chiếu cách đặc tả tiêu chí; không sao chép ngưỡng hoặc cơ chế phân bổ sang An Hòa.
3. **Quality Assurance Agency for Higher Education – UK Quality Code, Advice and Guidance: Admissions, Recruitment and Widening Access:** [QAA](https://www.qaa.ac.uk/).
   Tra cứu nguyên tắc minh bạch thông tin, công bằng và nhất quán trong tuyển chọn, trách nhiệm xét tuyển và xử lý phản ánh; dùng như khung đối chiếu chất lượng, không thay chính sách pháp lý tại cơ sở.
