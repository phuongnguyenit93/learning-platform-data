# Thực hành phỏng vấn tình huống khi yêu cầu thiếu dữ liệu hoặc xung đột lợi ích

## Mục tiêu bài học

Một câu trả lời phỏng vấn BA tốt không chỉ nêu “cần hỏi thêm” hay “cần thống nhất với các bên”. Người nghe cần thấy bạn biết thông tin nào có thể làm đổi quyết định, tìm bằng chứng nào, đưa ra đề xuất gì trong lúc còn thiếu dữ liệu và ai có quyền chấp nhận rủi ro.

Sau bài này, bạn có thể:

- Tách sự kiện đã kiểm chứng, thông tin còn thiếu và giả định đang dùng.
- Đặt câu hỏi theo mức ảnh hưởng đến quyết định, thay vì hỏi hết mọi thứ.
- Xử lý bất đồng giữa mục tiêu triển khai nhanh và yêu cầu kiểm soát dữ liệu.
- Bảo vệ một đề xuất bằng quy tắc nghiệp vụ, bằng chứng UAT, kết quả đối soát và giới hạn của số liệu.
- Phân biệt đóng góp cá nhân của BA với quyền cấu hình, duyệt chính sách và quyết định triển khai.

Toàn bộ dữ liệu, vai trò và đối thoại trong bài là giả lập. Bài thực hành không yêu cầu truy cập hồ sơ thật hoặc liên hệ bất kỳ ai.

## 1. Nhà tuyển dụng đang tìm điều gì trong câu trả lời?

Trong tình huống chưa đủ thông tin, đáp án không nhất thiết là một quyết định duy nhất. Điều quan trọng là cách đi đến đề xuất và điều kiện khiến bạn thay đổi đề xuất đó.

| Năng lực cần thể hiện | Biểu hiện có thể quan sát |
|---|---|
| Làm rõ vấn đề | Xác định quyết định đang cần đưa ra, phạm vi ảnh hưởng và hạn chót |
| Phân tích yêu cầu | Biến phát biểu chung thành quy tắc, điều kiện biên và tiêu chí nghiệm thu |
| Truy vết bằng chứng | Nối vấn đề với yêu cầu, ca UAT, kết quả và lỗi còn mở |
| Điều phối bất đồng | Làm rõ lợi ích và mối lo của từng bên, không quy lỗi hay chọn phe |
| Phán đoán trong bất định | Đưa ra đề xuất có điều kiện, chỉ rõ phần chưa thể kết luận |
| Nhận thức trách nhiệm | Biết BA đề xuất gì và quyết định nào thuộc người có thẩm quyền |

Câu “tôi sẽ tổ chức một buổi họp để thống nhất” mới nói về hoạt động. Câu trả lời đầy đủ cần thêm: họp để quyết định gì, mang bằng chứng nào, ai quyết định, ghi nhận kết quả ở đâu và khi nào xem xét lại.

## 2. Hồ sơ tình huống dùng trong phỏng vấn

### 2.1. Dự án và trách nhiệm

Một tổ chức muốn rút ngắn thời gian duyệt mua hàng. BA khảo sát quy trình, lập bảng quyết định và thiết kế ca kiểm thử chấp nhận của người dùng, gọi là UAT. Nhóm phát triển cấu hình luồng. Chủ quy trình duyệt chính sách. Hội đồng quyết định triển khai.

Không được suy ra rằng BA có quyền duyệt chính sách hoặc tự quyết định đưa hệ thống vào sử dụng chỉ vì BA viết yêu cầu hay tổng hợp kết quả UAT.

### 2.2. Quy tắc đã biết

Thứ tự kiểm tra là một phần của yêu cầu:

1. Kiểm tra số tiền là **số nguyên dương**. Giá trị bằng 0, âm, có phần lẻ hoặc không phải số nguyên không được đi tiếp vào luồng chọn cấp duyệt.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Với phiếu hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng: giám đốc duyệt.
4. Người đề nghị không được tự duyệt.

Nếu người được chọn theo cấp duyệt cũng là người đề nghị, phải làm rõ quy tắc thay thế hoặc ủy quyền đã được phê duyệt. BA không tự bịa người duyệt thay hoặc bỏ qua kiểm soát này.

### 2.3. Bằng chứng đang có

| Nhóm bằng chứng | Dữ liệu được cung cấp |
|---|---|
| Thời gian chờ trước thay đổi | 8, 12, 10, 14 giờ |
| Thời gian chờ sau thay đổi | 5, 7, 6, 6 giờ |
| Sai cấp duyệt | Mẫu trước có một phiếu 20 triệu đồng chuyển sai cấp; mẫu sau không ghi nhận sai cấp |
| Mục tiêu | Giảm ít nhất 30% thời gian chờ |
| Chuyển đổi dữ liệu | Chuyển 12 phiếu, số dòng nguồn và đích khớp nhưng C07 trùng, C09 thiếu |
| Bất đồng | Người quản lý muốn triển khai vì UAT đạt; kế toán phản đối vì danh sách chuyển đổi lệch |

Đề bài chưa xác nhận ranh giới đo thời gian chờ, tính tương đồng giữa hai mẫu, mẫu số dùng tính tỷ lệ sai cấp, người có quyền ký chấp nhận dữ liệu và quy trình khôi phục. Đây là những điểm cần hỏi, không phải khoảng trống được phép tự điền bằng suy đoán.

## 3. Phân loại vấn đề trước khi trả lời

Không phải mọi bất đồng đều là “xung đột yêu cầu”. Có ít nhất bốn loại cần xử lý khác nhau.

| Loại | Ví dụ trong tình huống | Cách xử lý phù hợp |
|---|---|---|
| Thiếu dữ liệu | Chưa biết bốn phiếu đo thời gian có đều đủ điều kiện được chọn cấp duyệt hay không | Hỏi để xác định mẫu số; giữ kết luận tỷ lệ ở dạng có điều kiện |
| Mâu thuẫn bằng chứng | Báo cáo nói “đối soát đạt” nhưng C07 trùng và C09 thiếu | Kiểm tra định nghĩa “đạt”; đối chiếu theo khóa và trường dữ liệu |
| Khác ưu tiên | Quản lý muốn sớm có lợi ích, kế toán muốn tránh sai dữ liệu | So sánh các phương án với lợi ích, rủi ro và điều kiện kiểm soát |
| Chưa rõ thẩm quyền | Ai được quyết định triển khai khi vẫn còn lỗi chuyển đổi? | Làm rõ người quyết định và trách nhiệm ký nhận, không lấy số đông thay thẩm quyền |

Quản lý và kế toán có thể cùng muốn dự án thành công. Một bên tập trung vào tiến độ, bên kia tập trung vào độ tin cậy của dữ liệu. Không nên mở đầu bằng “kế toán cản trở” hoặc “quản lý không quan tâm rủi ro”. Hãy chuyển ý kiến thành các điều kiện có thể kiểm chứng.

## 4. Khung trả lời: quyết định, bằng chứng, lựa chọn, cam kết

### 4.1. Xác định quyết định thực sự đang được hỏi

“Triển khai” có thể chỉ việc nghiệm thu luồng duyệt, chuyển dữ liệu hay đưa toàn bộ giải pháp vào vận hành. Hỏi rõ phạm vi này trước khi trả lời có hoặc không.

Một mở đầu phù hợp:

> Tôi hiểu quyết định cần đưa ra là có cho vận hành cùng dữ liệu đã chuyển hay không. Tôi sẽ tách kết quả UAT của luồng duyệt khỏi mức sẵn sàng của dữ liệu chuyển đổi trước khi đề xuất.

Đây là một cách diễn giải cần được xác nhận, không phải khẳng định đề bài đã cho phép tách hệ thống thành các phần độc lập.

### 4.2. Chia thông tin thành ba nhóm

| Nhóm | Cách trình bày |
|---|---|
| Đã biết | Có lỗi trùng C07 và thiếu C09; tổng số dòng vẫn bằng 12 |
| Chưa biết | Trường nào sai, các phiếu liên quan giá trị bao nhiêu, ai có quyền xác nhận dữ liệu |
| Giả định để phân tích | Có thể xem xét nghiệm thu riêng phần luồng duyệt nếu phạm vi và phụ thuộc cho phép |

Nói rõ giả định giúp người phỏng vấn bổ sung thông tin. Không trình bày giả định như một yêu cầu đã được chấp thuận.

### 4.3. Hỏi ít nhưng làm đổi được quyết định

Có thể ưu tiên câu hỏi theo ba tiêu chí: hậu quả nếu đoán sai, khả năng câu trả lời làm đổi phương án và thời gian cần để xác minh.

| Câu hỏi ưu tiên | Vì sao cần hỏi | Đầu ra mong đợi |
|---|---|---|
| UAT đạt cho những yêu cầu nào? Chuyển đổi dữ liệu có nằm trong phạm vi đó không? | Tránh dùng kết quả của một phần để kết luận toàn bộ sẵn sàng | Phạm vi nghiệm thu và danh sách ca, lỗi còn mở |
| Ai có quyền xác nhận dữ liệu và ai quyết định triển khai? | Tránh BA hoặc một bên tự nhận quyền chấp nhận rủi ro | Người/nhóm chịu trách nhiệm được chỉ định rõ |
| C07 và C09 ở nguồn, đích có khóa, đối tượng và giá trị nào? | Chứng minh ảnh hưởng thay vì chỉ nêu “dữ liệu lệch” | Bảng so sánh theo khóa và trường quan trọng |
| Nếu vận hành với bản chuyển này, quy trình nào bị ảnh hưởng? | Phân biệt rủi ro đã thấy với thiệt hại chỉ mới giả định | Phạm vi phụ thuộc cần kiểm tra |
| Có thể tách phần luồng duyệt khỏi chuyển đổi không? Phương án quay về đã kiểm tra chưa? | Xác định lựa chọn thực sự khả thi | Điều kiện tách phạm vi hoặc điều kiện dừng |
| Thời gian chờ được đo từ đâu đến đâu? Mẫu sai cấp gồm những phiếu nào? | Tránh diễn giải sai lợi ích và tỷ lệ lỗi | Định nghĩa chỉ số, mẫu số và giới hạn mẫu |

Không cần hỏi mọi trường dữ liệu hay mọi bên liên quan ngay phút đầu. Tuy vậy, thiếu thông tin về quyền quyết định, dữ liệu sai đã biết hoặc khả năng quay về không phải lý do để bỏ qua chúng vì sắp hết giờ phỏng vấn.

### 4.4. Đưa ra khuyến nghị ngay cả khi chưa có đủ câu trả lời

Một đề xuất có thể là:

> Với bằng chứng hiện tại, tôi đề xuất hoãn chuyển sang vận hành bằng bản dữ liệu đang lệch. Có thể xem xét nghiệm thu riêng luồng duyệt nếu bằng chứng UAT đủ và phần đó không phụ thuộc vào dữ liệu lỗi. Quyết định triển khai vẫn thuộc hội đồng theo thẩm quyền.

Cấu trúc này có đủ ba yếu tố: đề xuất hiện tại, điều kiện có thể thay đổi đề xuất và người quyết định cuối cùng.

## 5. Dùng số liệu để bảo vệ lập luận, không phóng đại kết quả

### 5.1. Tính phần có thể tính

Thời gian chờ trung bình trước thay đổi:

**(8 + 12 + 10 + 14) / 4 = 11 giờ**

Thời gian chờ trung bình sau thay đổi:

**(5 + 7 + 6 + 6) / 4 = 6 giờ**

Mức giảm quan sát được:

**(11 − 6) / 11 × 100% ≈ 45,45%**

Mục tiêu giảm 30% tương ứng mức trung bình không quá **11 × 70% = 7,7 giờ**, nếu dùng mẫu trước làm mốc và cùng định nghĩa đo. Mẫu sau đạt 6 giờ, tốt hơn ngưỡng đó.

Cách diễn đạt phù hợp trong phỏng vấn:

> Trên hai mẫu, mỗi mẫu bốn phiếu được cung cấp, thời gian chờ trung bình giảm từ 11 xuống 6 giờ, khoảng 45,45%. Kết quả quan sát đạt mục tiêu giảm ít nhất 30%, nhưng chưa đủ để suy rộng cho toàn bộ vận hành.

Không nói đã tiết kiệm 5 giờ công mỗi phiếu. Thời gian chờ có thể là thời gian nằm trong hàng đợi, không phải thời gian nhân viên thực sự thao tác. Cũng chưa đủ căn cứ quy toàn bộ thay đổi cho giải pháp, vì chưa biết hai mẫu có tương đồng về loại phiếu, tải công việc và cách đo hay không.

### 5.2. Định nghĩa tỷ lệ sai cấp trước khi tính

Một định nghĩa làm việc phù hợp cho bài là:

**Tỷ lệ sai cấp = số phiếu bị giao sai cấp / tổng số phiếu đủ điều kiện chọn cấp trong mẫu × 100%.**

Theo định nghĩa này:

- Phiếu số tiền không hợp lệ chưa thuộc tập đủ điều kiện chọn cấp.
- Phiếu thiếu chứng từ phải trả bổ sung, chưa chọn cấp.
- Phiếu hợp lệ, đủ chứng từ, đúng 20 triệu đồng phải đến giám đốc.
- Có thể theo dõi riêng tỷ lệ phiếu bị chuyển tiếp khi đáng lẽ phải chặn hoặc trả bổ sung; không giấu lỗi này bằng cách loại nó khỏi mọi báo cáo.

Nếu xác nhận cả bốn phiếu mẫu trước đều hợp lệ và đủ chứng từ, một phiếu sai cấp tương ứng **1/4 = 25%**. Nếu cả bốn phiếu mẫu sau cũng thuộc cùng tập đo, không có sai cấp tương ứng **0/4 = 0% trong mẫu**. Khi chưa xác nhận điều kiện đó, chỉ nêu số phiếu sai cấp đã biết và hỏi rõ mẫu số. Không dùng số 12 phiếu chuyển đổi làm mẫu số cho chỉ số sai cấp.

### 5.3. Đủ dòng không đồng nghĩa đủ đúng dữ liệu

Tổng số dòng có thể khớp khi một khóa bị lặp bù cho một khóa bị thiếu. Vì vậy, báo cáo “12 dòng ở cả hai phía” không bác bỏ lỗi C07/C09.

Cần đối soát tối thiểu:

- Khóa nào ở nguồn nhưng thiếu tại đích, trong đó có C09.
- Khóa nào xuất hiện nhiều lần tại đích, trong đó có C07.
- Khóa có trỏ đến đúng đối tượng hay không.
- Các trường quan trọng và số liệu của từng phiếu có khớp không.
- Sau sửa, có đủ **12 khóa duy nhất**, đúng đối tượng và số liệu không.

Không tự kết luận thiệt hại bằng tiền khi chưa có giá trị của C07/C09. Có thể nêu rủi ro xử lý trùng, bỏ sót hoặc gắn sai hồ sơ để yêu cầu kiểm tra ảnh hưởng.

## 6. So sánh phương án khi lợi ích của các bên khác nhau

| Phương án | Lợi ích | Hạn chế hoặc rủi ro | Điều kiện xem xét |
|---|---|---|---|
| Triển khai toàn bộ bằng bản chuyển hiện tại | Sớm sử dụng giải pháp | Đã biết có trùng và thiếu phiếu; UAT không tự xóa rủi ro dữ liệu | Chưa đủ điều kiện với bằng chứng hiện tại |
| Nghiệm thu riêng phần luồng duyệt, hoãn chuyển đổi | Giữ được phần bằng chứng đã đạt, không đánh đồng mọi hạng mục | Có thể không tách được do phụ thuộc dữ liệu hoặc phạm vi ký nhận | Phải xác nhận phạm vi, phụ thuộc và người ký có thẩm quyền |
| Hoãn toàn bộ đến khi sửa và kiểm tra lại | Giữ một mốc đưa vào vận hành đồng bộ | Chậm thời điểm nhận lợi ích, cần kế hoạch sửa và xét lại | Phù hợp nếu phần lỗi không thể tách khỏi vận hành an toàn |

Trong tình huống này, đề xuất cốt lõi là **không sử dụng bản chuyển đổi đang lệch để vận hành**. Khả năng nghiệm thu riêng phần duyệt cần được xác minh, không phải lối tắt mặc định.

Một quyết định có điều kiện cần kèm:

1. **Người sửa:** người phụ trách chuyển đổi được chỉ định, không ghi chung “nhóm sẽ xử lý”.
2. **Người xác minh:** người chịu trách nhiệm dữ liệu hoặc đại diện nghiệp vụ có quyền xác nhận; làm rõ vai trò kế toán trong việc ký nhận.
3. **Điều kiện kiểm tra lại:** hết trùng C07, có C09, đủ 12 khóa duy nhất, đúng đối tượng và số liệu; kiểm tra các phụ thuộc và ca UAT bị ảnh hưởng.
4. **Mốc xem xét lại:** một thời điểm cụ thể được các bên thống nhất sau khi có ước lượng sửa và kiểm thử. Không tự hứa “xong trong hôm nay” khi chưa biết khối lượng.
5. **Phương án quay về:** xác nhận điểm khôi phục, người thực hiện, điều kiện kích hoạt, cách xử lý giao dịch phát sinh và cách kiểm tra dữ liệu sau quay về.

BA có thể điều phối việc làm rõ và truy vết các điều kiện này. Nhóm kỹ thuật xác minh cách thực hiện khôi phục; người có thẩm quyền quyết định chấp nhận hoặc dừng triển khai. Nếu chưa có phương án quay về khả thi, phải ghi đây là khoảng trống, không nói “cứ rollback” như một bảo đảm.

## 7. Minh họa đối thoại phỏng vấn

**Người phỏng vấn đóng vai quản lý:** UAT đạt hết rồi. Vì sao bạn còn đề xuất hoãn?

**Ứng viên BA:** Tôi muốn xác nhận “đạt” đang bao phủ luồng duyệt hay cả chuyển đổi dữ liệu. Với dữ kiện hiện có, tôi thấy có thể giữ kết quả UAT hợp lệ của luồng duyệt, nhưng chưa thể suy ra bản dữ liệu chuyển đổi sẵn sàng. C07 trùng và C09 thiếu là hai lỗi phải giải quyết trước khi dùng bản chuyển đó để vận hành.

**Người phỏng vấn đóng vai kế toán:** Hai bên đều có 12 dòng. Có cần làm chậm cả dự án không?

**Ứng viên BA:** Số dòng khớp chưa chứng minh đủ khóa. Tôi sẽ đối chiếu theo mã phiếu, chỉ ra bản ghi trùng C07, bản ghi thiếu C09 và trường dữ liệu bị ảnh hưởng. Tôi chưa có căn cứ để nói thiệt hại bao nhiêu tiền. Đề xuất là hoãn phần chuyển đổi; việc nghiệm thu riêng phần duyệt phụ thuộc vào khả năng tách phạm vi và người có thẩm quyền ký nhận.

**Người phỏng vấn:** Bạn có phải người quyết định hoãn không?

**Ứng viên BA:** Không. Trong hồ sơ này, tôi khảo sát, lập bảng quyết định, thiết kế ca UAT và đưa ra khuyến nghị dựa trên bằng chứng. Nhóm phát triển cấu hình; chủ quy trình duyệt chính sách; hội đồng quyết định triển khai. Tôi cần làm rõ thêm ai ký xác nhận dữ liệu chuyển đổi và ghi nhận trách nhiệm đó trước mốc xem xét lại.

**Người phỏng vấn:** Phiếu đúng 20 triệu nhưng thiếu chứng từ đến ai duyệt?

**Ứng viên BA:** Trước hết phải kiểm tra số tiền là số nguyên dương. Với 20 triệu hợp lệ nhưng thiếu chứng từ, trả bổ sung, chưa giao cấp duyệt. Chỉ khi đủ chứng từ mới chọn giám đốc, đồng thời không để người đề nghị tự duyệt.

**Người phỏng vấn:** Bạn đã chứng minh lợi ích gì?

**Ứng viên BA:** Trên hai mẫu nhỏ, thời gian chờ trung bình giảm 11 xuống 6 giờ, khoảng 45,45%, đạt mục tiêu quan sát. Tôi không gọi đó là số giờ công tiết kiệm hay kết luận toàn bộ vận hành đã cải thiện tương ứng. Tôi sẽ xác nhận định nghĩa đo, mẫu số sai cấp và theo dõi thêm trước khi kết luận rộng hơn.

Đối thoại tốt không nhất thiết dài như ví dụ. Điểm cần giữ là nói có căn cứ, biết giới hạn và không né đề xuất.

## 8. Bài thực hành phỏng vấn 15 phút

### Đề bài

Dùng đúng hồ sơ ở mục 2. Một người đóng vai ứng viên BA; một người lần lượt đóng vai quản lý và kế toán. Không bổ sung ngầm quyền phê duyệt, thiệt hại bằng tiền hoặc khả năng khôi phục chưa được cho.

| Thời lượng | Nhiệm vụ của ứng viên |
|---|---|
| Phút 0–2 | Tóm tắt quyết định cần đưa ra; tách dữ kiện, khoảng trống và giả định |
| Phút 2–5 | Chọn tối đa năm câu hỏi ưu tiên; giải thích câu trả lời có thể đổi đề xuất thế nào |
| Phút 5–9 | So sánh ít nhất hai phương án; dùng số liệu thời gian chờ và lỗi chuyển đổi |
| Phút 9–12 | Xử lý phản đối; nêu thẩm quyền, điều kiện xét lại và phương án quay về cần xác minh |
| Phút 12–15 | Chốt đề xuất trong 60–90 giây; ghi lại việc còn mở và người cần chịu trách nhiệm |

Nếu người đóng vai phỏng vấn chưa có câu trả lời, ứng viên ghi “chưa biết” và tiếp tục bằng khuyến nghị có điều kiện. Không tự biến khoảng trống thành dữ kiện.

### Sản phẩm cần nộp

- Một bảng gồm sự kiện, thông tin còn thiếu, giả định và bằng chứng cần tìm.
- Một bảng so sánh ít nhất hai phương án.
- Một ghi nhận quyết định dự kiến: đề xuất, người quyết định, điều kiện kiểm tra lại, người xử lý, mốc xem xét và điều kiện quay về còn cần xác nhận.
- Một đoạn trình bày đóng góp cá nhân: phần nào BA làm, phần nào do nhóm phát triển, chủ quy trình hoặc hội đồng thực hiện.

### Câu hỏi tăng độ khó

1. Quản lý yêu cầu bỏ kiểm tra chứng từ để duyệt nhanh hơn. Bạn phân biệt thay đổi chính sách và thay đổi cấu hình như thế nào?
2. Phiếu có số tiền âm nhưng đã đủ chứng từ. Có được tiếp tục chọn cấp duyệt không?
3. Người đề nghị đồng thời là giám đốc, phiếu đủ chứng từ và đúng 20 triệu đồng. Thông tin nào còn thiếu để chọn người duyệt?
4. Người phỏng vấn yêu cầu bạn nói dự án “tiết kiệm gần một nửa chi phí nhân sự”. Bạn phản hồi thế nào?
5. Nhóm nói đã thêm C09 nhưng chưa kiểm tra lại C07. Có đủ điều kiện đóng lỗi chuyển đổi không?

## 9. Tự đối chiếu sau khi làm bài

Không dùng phần này thay cho việc tự lập luận trước.

### 9.1. Những điểm phải xuất hiện

- Kiểm tra số tiền nguyên dương trước, chứng từ sau, rồi mới chọn cấp. Phiếu 20 triệu thiếu chứng từ phải trả bổ sung, chưa đến giám đốc.
- Không cho người đề nghị tự duyệt. Nếu thiếu quy tắc người thay thế, ghi nhận yêu cầu cần chủ quy trình làm rõ và phê duyệt.
- Trung bình trước là 11 giờ, sau là 6 giờ, mức giảm khoảng 45,45%; không đồng nhất thời gian chờ với công lao động.
- Tỷ lệ sai cấp cần mẫu số phù hợp. Chỉ dùng 25% và 0% khi xác nhận các mẫu bốn phiếu đều đủ điều kiện chọn cấp.
- Khớp 12 dòng chưa đủ: phải sửa C07 trùng và C09 thiếu, rồi đối soát đủ 12 khóa duy nhất, đúng đối tượng và số liệu.
- UAT đạt trong một phạm vi không tự động cho phép triển khai mọi hạng mục.
- BA đưa ra khuyến nghị và điều phối bằng chứng; không tự nhận quyền duyệt chính sách hoặc quyết định triển khai.
- Có đề xuất hiện tại, điều kiện thay đổi đề xuất, mốc xét lại cần thống nhất và phương án quay về cần được kiểm chứng.

### 9.2. Thang chấm luyện tập 0–2 điểm

| Tiêu chí | 0 điểm | 1 điểm | 2 điểm |
|---|---|---|---|
| Xác định vai trò | Nhận quyền quyết định không có trong hồ sơ hoặc không nói rõ vai trò | Có phân biệt nhưng thiếu người chịu trách nhiệm cho điểm còn mở | Phân biệt BA, phát triển, chủ quy trình, hội đồng và nêu thẩm quyền cần làm rõ |
| Truy vết bằng chứng | Chỉ dựa vào “UAT đạt”, bỏ lỗi C07/C09 | Nêu lỗi hoặc quy tắc nhưng chưa nối đến điều kiện kiểm tra lại | Nối quy tắc, ca biên, kết quả UAT và đối soát theo khóa |
| Phân tích đánh đổi | Chọn phe hoặc chỉ có một khẩu hiệu | Có nhiều phương án nhưng thiếu điều kiện khả thi | So sánh lợi ích, rủi ro, phụ thuộc và khuyến nghị có điều kiện |
| Giải thích tác động | Tính sai hoặc phóng đại thành tiết kiệm lương | Tính đúng nhưng thiếu giới hạn kết luận | Tính đúng, làm rõ mẫu số và phân biệt thời gian chờ với công thao tác |

Tổng điểm tối đa là 8, dùng để so sánh các lần luyện tập, không phải chuẩn cấp bậc BA hay điều kiện tuyển dụng. Dù tổng điểm khá, vẫn cần sửa câu trả lời nếu bỏ qua kiểm tra chứng từ, chấp nhận tự duyệt hoặc cho rằng đủ dòng là đủ dữ liệu.

### 9.3. Cách cải thiện lượt tiếp theo

Chọn một điểm yếu quan sát được, không ghi chung “cần giao tiếp tốt hơn”. Ví dụ:

- “Tôi hỏi về deadline trước khi làm rõ ai có quyền xác nhận dữ liệu. Lượt sau tôi đưa câu hỏi thẩm quyền vào nhóm đầu.”
- “Tôi nêu lỗi C07/C09 nhưng chưa có điều kiện đóng lỗi. Lượt sau tôi ghi rõ khóa duy nhất, đúng đối tượng và số liệu.”
- “Tôi tính 45,45% đúng nhưng gọi là tiết kiệm công. Lượt sau tôi mô tả đúng chỉ số thời gian chờ.”

Khi đưa trải nghiệm này vào hồ sơ năng lực, chỉ dùng dữ liệu giả lập hoặc đã được phép ẩn danh, nêu rõ vai trò cá nhân và giữ giới hạn kết luận. Giá trị của câu trả lời không nằm ở việc tỏ ra biết hết, mà ở khả năng đưa một quyết định đang mơ hồ về trạng thái có thể kiểm chứng và có người chịu trách nhiệm.
