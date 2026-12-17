# Điều chỉnh phí theo nghề nghiệp, vùng và lịch sử tổn thất

> **Trọng tâm bài học:** Đặc tả cách nghề thực tế, địa điểm rủi ro và lịch sử tổn thất đã xác minh được chuyển thành phí theo đúng sản phẩm và phiên bản biểu phí. **Nguyên tắc cốt lõi:** Mỗi yếu tố chỉ được áp dụng đúng phạm vi, đúng một lần theo mô hình đã duyệt; dữ liệu thiếu phải có điểm dừng, không tự suy thành hệ số mặc định. Điều chỉnh phí không tự thay quyền lợi, còn hồ sơ quyền lợi phải quay về hợp đồng có hiệu lực tại ngày xảy ra sự kiện.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt phân loại rủi ro, điều chỉnh phí, quyết định nhận bảo hiểm và xác định quyền lợi khi có sự kiện.
2. Xác định đúng đối tượng, phạm vi, bằng chứng và thời điểm của ba nhóm dữ liệu: nghề nghiệp, vùng rủi ro và lịch sử tổn thất.
3. Diễn giải một bảng tính phí có hệ số, phần cộng thêm, thứ tự tính, quy tắc làm tròn và phiên bản biểu phí rõ ràng.
4. Phát hiện dữ liệu thiếu, phân loại nhầm, hồ sơ trùng và hệ số bị áp dụng lặp ở nhiều cấp.
5. Thiết kế dấu vết giải trình cho báo giá, bao gồm dữ liệu đầu vào, kết quả, ngoại lệ và phê duyệt.
6. Kiểm tra việc dùng đúng phiên bản hợp đồng cho hồ sơ phát sinh trước khi báo giá mới có hiệu lực.

Một báo giá bảo hiểm có thể thay đổi dù số tiền bảo hiểm không đổi: công việc thực tế của người được bảo hiểm thay đổi, địa điểm rủi ro khác với địa chỉ đã khai, hoặc lịch sử tổn thất vừa được xác minh lại. Nhiệm vụ của người phân tích nghiệp vụ bảo hiểm không phải là tự chọn hệ số để tạo ra một mức phí “hợp lý”, mà là làm rõ dữ liệu nào được dùng, quy tắc nào được áp dụng và vì sao kết quả đó có thể được giải trình.

Bài học thuộc phần **Báo giá và minh họa**. Trọng tâm là đặc tả và kiểm chứng nghiệp vụ định phí theo yếu tố rủi ro, nối kết với thẩm định, hợp đồng và dữ liệu bồi thường. Kiến thức phân tích nghiệp vụ cơ bản được giả định đã có. Các biểu phí, doanh nghiệp, nhân vật, ngày hiệu lực và con số trong tình huống đều **giả định phục vụ học tập**, không phải biểu phí thực tế, quy định pháp luật hay lời khuyên lựa chọn bảo hiểm.

## 1. Bốn quyết định liên quan nhưng không được nhập làm một

| Quyết định | Câu hỏi nghiệp vụ | Kết quả điển hình |
|---|---|---|
| Phân loại rủi ro | Công việc, địa điểm và kinh nghiệm tổn thất thuộc nhóm nào? | Mã phân loại, độ tin cậy, bằng chứng |
| Tính phí | Với sản phẩm, phạm vi và kỳ bảo hiểm này, quy tắc nào chuyển dữ liệu thành tiền? | Phí theo đối tượng/quyền lợi, phụ phí, tổng phí |
| Thẩm định và chấp nhận | Doanh nghiệp có nhận rủi ro không, nhận với điều kiện nào và ai được duyệt? | Chấp nhận, yêu cầu làm rõ, đề xuất điều kiện, từ chối theo thẩm quyền |
| Giải quyết quyền lợi | Tại ngày xảy ra sự kiện, hợp đồng nào có hiệu lực và còn bao nhiêu quyền lợi? | Khoản được chi trả theo điều kiện, khấu trừ, giới hạn và hạn mức còn lại |

**Tính ra một con số không có nghĩa là rủi ro đã được chấp nhận.** Một nghề chưa có mã trong biểu phí có thể phải chuyển thẩm định; hệ thống không nên tự gán mã “khác” với hệ số 1,00 để hoàn thành báo giá. Tương tự, việc thu thêm phí trong kỳ tiếp theo không tự sửa điều kiện bảo hiểm của sự kiện đã xảy ra trong kỳ trước.

NAIC phân biệt thẩm định rủi ro với việc xác định mức giá; tài liệu cũng lưu ý thông tin được kiểm chứng sau đó có thể làm báo giá thay đổi. Đây là tham chiếu về cách tách hai bước trong nghiệp vụ bảo hiểm ô tô tại Hoa Kỳ, không phải quy tắc mặc định cho mọi sản phẩm. [NAIC: Auto Insurance](https://content.naic.org/consumer/auto-insurance.htm)

### 1.1. Xác định đúng vai trò trước khi lấy dữ liệu

- **Bên mua bảo hiểm** giao kết hợp đồng, thực hiện các nghĩa vụ tương ứng và có thể đóng phí cho người khác.
- **Người được bảo hiểm** là người có tính mạng, sức khỏe hoặc quyền lợi được bảo hiểm theo hợp đồng liên quan. Với bảo hiểm tài sản, trách nhiệm, cần định danh thêm tài sản, cơ sở hoặc hoạt động được bảo hiểm.
- **Người thụ hưởng** nhận quyền lợi theo chỉ định và điều kiện của hợp đồng. Không được mặc định người thụ hưởng của quyền lợi tử vong cũng là người nhận mọi khoản thanh toán y tế.
- **Người chuyển tiền** hoặc đầu mối nhân sự không vì thực hiện thao tác thanh toán mà trở thành người được bảo hiểm.

Ví dụ: công ty mua bảo hiểm tai nạn cho nhân viên; công ty đặt trụ sở tại vùng A nhưng nhân viên làm việc tại công trường ở vùng B. Nếu biểu phí căn cứ địa điểm làm việc, dùng vùng A chỉ vì đó là địa chỉ bên mua sẽ làm sai dữ liệu tính phí.

## 2. Định nghĩa mô hình phí trước khi bàn về hệ số

### 2.1. Phí cơ sở, đơn vị tiếp xúc và phạm vi áp dụng

Một **mức phí/rate** thường gắn với một đơn vị tiếp xúc rủi ro: một người-năm, một đơn vị tiền lương, một đơn vị giá trị tài sản hoặc một đơn vị khác được sản phẩm quy định. **Phí/premium** là số tiền tính cho phạm vi bảo hiểm cụ thể. Không lấy một rate nhân trực tiếp với tổng tiền nếu chưa chuyển về đúng đơn vị.

Cơ quan bảo hiểm Texas giải thích sự khác nhau giữa rate và premium; các yếu tố ảnh hưởng giá còn tùy loại bảo hiểm và cách tính của từng doanh nghiệp. Vì vậy, một trường dữ liệu có mặt trong hệ thống không đồng nghĩa nó được phép tham gia mọi mô hình phí. [Texas Department of Insurance: Insurance costs](https://www.tdi.texas.gov/CONSUMER/how-are-your-auto-and-homeowners-insurance-costs-calculated.html)

Một đặc tả tính phí cần trả lời ít nhất:

| Thành phần | Cần chốt rõ |
|---|---|
| Phí cơ sở | Theo sản phẩm, quyền lợi, số tiền bảo hiểm, thời hạn và đơn vị tiếp xúc nào? |
| Đối tượng tính | Một người, tài sản, cơ sở, xe, nhóm hay toàn hợp đồng? |
| Hệ số | Điều kiện áp dụng, bảng tra, giá trị, ngày hiệu lực và quyền duyệt |
| Phụ phí/giảm phí | Là số tiền cố định hay tỷ lệ; tính trên khoản nào; có được cộng dồn không? |
| Ràng buộc | Phí tối thiểu/tối đa, trần giảm, yêu cầu chuyển thẩm định, ngoại lệ |
| Kỳ tính | Phí năm, phí cho thời hạn ngắn, tăng giảm giữa kỳ hay kỳ tái tục? |
| Làm tròn | Đơn vị tiền; làm tròn ở từng quyền lợi, từng người hay khi tổng hợp? |
| Thuế, phí khác | Khoản nào thuộc phạm vi sản phẩm và pháp luật áp dụng; trình bày tách biệt ra sao? |

Không đặt thuế hoặc phụ phí giả định thành khoản phải thu thật. Trong các phép tính minh họa của bài, tổng phí chỉ gồm các thành phần được nêu, **không gồm thuế hay chi phí khác**.

### 2.2. Mô hình nhân hệ số chỉ là một lựa chọn

Với một sản phẩm giả định áp dụng độc lập ba hệ số cho đối tượng `j`:

```text
P_j = Round(B_j × K_nghề_j × K_vùng_j × K_lịch_sử_s)
P_hợp_đồng = Tổng P_j
```

Trong đó:

- `B_j`: phí cơ sở cho đúng thời hạn và phạm vi bảo hiểm của đối tượng `j`.
- `s`: phạm vi lịch sử được quy định, có thể là từng người hoặc cả nhóm.
- `K_lịch_sử_s`: được đưa vào phí mỗi đối tượng đủ điều kiện đúng một lần; không nhân thêm ở tổng hợp đồng nếu đã dùng ở dòng chi tiết.
- `Round`: quy tắc làm tròn đã công bố trong mô hình.

Không phải sản phẩm nào cũng dùng cả ba hệ số hoặc nhân theo công thức này. Một biểu phí có thể dùng ma trận kết hợp nghề-vùng, cộng phụ phí cố định, định phí theo từng quyền lợi hoặc yêu cầu báo giá riêng. Nếu ma trận đã phản ánh tương tác nghề-vùng, nhân thêm hai hệ số riêng có thể tính lặp cùng một rủi ro.

**Cộng tỷ lệ không tương đương nhân hệ số.** Giả sử phí cơ sở 2.000.000 đồng:

- Quy tắc cộng hai khoản tăng 20% và 10% trên phí cơ sở: `2.000.000 × (1 + 0,20 + 0,10) = 2.600.000 đồng`.
- Quy tắc nhân lần lượt 1,20 và 1,10: `2.000.000 × 1,20 × 1,10 = 2.640.000 đồng`.

Hai kết quả đều đúng về số học nhưng chỉ một kết quả, hoặc không kết quả nào, đúng với biểu phí đang áp dụng. Đặc tả phải nói rõ mô hình, không chỉ ghi “cộng thêm 20% và 10%”.

### 2.3. Những quy tắc làm kết quả khác nhau dù đầu vào giống nhau

1. **Điểm đặt phí tối thiểu:** áp cho từng người hay toàn hợp đồng?
2. **Cấp làm tròn:** làm tròn từng dòng rồi cộng có thể khác cộng số chưa làm tròn rồi làm tròn tổng.
3. **Thứ tự giảm và cộng tiền cố định:** trừ giảm trước hay sau phụ phí cố định có thể làm thay đổi kết quả.
4. **Thời hạn ngắn:** dùng bảng phí ngắn hạn hay tỷ lệ thời gian? Không mặc định số tháng chia 12.
5. **Thay đổi giữa kỳ:** quy tắc tăng phí và hoàn phí có thể khác nhau; không suy ra quyền hoàn phí từ một phép tính chênh lệch âm.
6. **Phụ thuộc quyền lợi:** hệ số nghề có thể áp dụng cho tai nạn nhưng không cho một quyền lợi khác trong cùng gói.
7. **Phê duyệt ngoại lệ:** kết quả điều chỉnh thủ công phải giữ được giá gốc, giá điều chỉnh, lý do và người duyệt.

## 3. Nghề nghiệp: phân loại công việc thực tế, không đoán theo chức danh

### 3.1. Bộ thông tin cần lấy

Với sản phẩm có yếu tố nghề nghiệp, dữ liệu thường cần mô tả:

- Công việc thực tế và các nhiệm vụ có tiếp xúc rủi ro liên quan.
- Môi trường thực hiện công việc, như văn phòng, nhà máy, công trường hoặc di chuyển giữa địa điểm.
- Tỷ trọng hoặc tần suất thực hiện từng nhiệm vụ nếu biểu phí sử dụng tiêu chí đó.
- Thời gian bắt đầu, kết thúc hoặc thay đổi công việc trong kỳ.
- Nhiều công việc cùng lúc, nghề phụ hoặc hoạt động đặc thù nếu thuộc phạm vi khai báo.
- Tài liệu xác minh, người khai, thời điểm khai và kết quả thẩm định.

“Nhân viên kỹ thuật” có thể là người thiết kế tại văn phòng hoặc người trực tiếp lắp đặt thiết bị. Tên chức danh giống nhau không bảo đảm cùng mã nghề. Ngược lại, không được tự kết luận một nhóm nghề phải trả phí cao hơn nếu biểu phí chưa quy định.

### 3.2. Quy tắc cho nhiều nhiệm vụ phải được phê duyệt

Các phương án như dùng nhóm rủi ro cao nhất, phân bổ theo thời gian hoặc chuyển thẩm định đều là **lựa chọn nghiệp vụ cần xác nhận**, không phải chân lý áp dụng chung. Cần ghi:

| Tình huống | Nội dung cần đặc tả |
|---|---|
| Một chức danh, nhiều nhiệm vụ | Ngưỡng tỷ trọng, nhóm phân loại và bằng chứng cần có |
| Có nghề chính và nghề phụ | Cách xác định nghề dùng để tính phí, phạm vi khai báo |
| Thiếu mô tả nhiệm vụ | Tạm lưu nháp hay chuyển thẩm định; không tự mặc định nhóm thấp nhất |
| Nghề chưa có trong danh mục | Tuyến xử lý ngoại lệ và cấp được quyết định |
| Đổi nghề giữa kỳ | Ngày thông báo, ngày thay đổi được chấp nhận, phí và điều kiện có thay đổi hay không |

Một nguồn thực tế để tham khảo cấu trúc dữ liệu là bảo hiểm bồi thường cho người lao động tại Hoa Kỳ: Travelers mô tả việc sử dụng loại công việc, tiền lương, địa điểm và kinh nghiệm tổn thất trong tính phí; việc phân loại công việc có thể được kiểm chứng khi kiểm toán phí. Điều này minh họa nhu cầu dữ liệu, không cho phép sao chép mã nghề, công thức hoặc thủ tục của sản phẩm đó sang bảo hiểm tai nạn tại Việt Nam. [Travelers: Workers compensation cost](https://www.travelers.com/business-insurance/workers-compensation/workers-comp-cost)

### 3.3. Dấu vết phân loại cần giữ

Không chỉ lưu `occupationCode=G2`. Cần biết mã G2 thuộc danh mục phiên bản nào, được suy từ nhiệm vụ nào, có hiệu lực trong khoảng nào và ai xác nhận. Khi điều chỉnh báo giá, nên tạo phiên bản kết quả mới, giữ lại phân loại cũ thay vì sửa dữ liệu khiến báo giá cũ không còn tái lập được.

## 4. Vùng: địa chỉ nào thực sự đại diện cho rủi ro?

### 4.1. Không có một trường “vùng” dùng đúng cho mọi sản phẩm

| Dạng địa điểm | Có thể liên quan đến | Sai sót điển hình |
|---|---|---|
| Địa chỉ cư trú | Một số sản phẩm sức khỏe, tai nạn hoặc xe nếu quy tắc có dùng | Lấy địa chỉ bên mua thay cho người được bảo hiểm |
| Địa điểm làm việc | Rủi ro nghề nghiệp, hoạt động tại cơ sở | Dùng trụ sở quản lý thay cho nơi trực tiếp làm việc |
| Vị trí tài sản | Tài sản, cháy, thiên tai theo phạm vi sản phẩm | Dùng địa chỉ nhận thư của chủ tài sản |
| Khu vực sử dụng/hoạt động | Xe, vận tải hoặc hoạt động kinh doanh có phân vùng | Dùng nơi đăng ký thay cho vùng hoạt động được khai và chấp nhận |
| Nơi xảy ra sự kiện | Đánh giá điều kiện và phạm vi địa lý của hồ sơ quyền lợi | Tự dùng vùng báo giá mới để xử lý sự kiện cũ |

Đặc tả cần chỉ rõ trường địa chỉ nguồn, cách chuẩn hóa, bảng ánh xạ mã vùng, phiên bản địa giới hoặc danh mục được dùng, ngày hiệu lực và trường hợp nằm ngoài vùng cho phép. Nếu thay đổi địa giới hành chính làm đổi mã địa chỉ, hệ thống không nên tự coi đó là thay đổi rủi ro vật lý và tăng phí nếu quy tắc chưa cho phép.

### 4.2. Vùng tính phí và phạm vi địa lý bảo hiểm không đồng nhất

Một hệ số vùng tăng từ 1,00 lên 1,20 không tự mở rộng phạm vi địa lý được bảo hiểm. Một địa điểm được chấp nhận về phạm vi bảo hiểm cũng không mặc nhiên có hệ số 1,00. Cần quản lý riêng:

- Vùng dùng để định phí.
- Khu vực được bảo hiểm hoặc bị giới hạn theo hợp đồng.
- Điều kiện di chuyển, hoạt động tạm thời hoặc thay đổi địa điểm.
- Điểm cần thẩm định trước khi báo giá có thể được chấp nhận.

Nếu đối tượng hoạt động ở nhiều vùng, lựa chọn dùng vùng chính, vùng rủi ro cao nhất, phân bổ hay báo giá riêng phải đến từ sản phẩm. Không tự lấy trung bình số học các hệ số vùng.

## 5. Lịch sử tổn thất: xác định đúng cửa sổ, đơn vị đếm và cơ sở tiền

### 5.1. Chốt câu hỏi trước khi tổng hợp

Cụm từ “lịch sử ba năm” chưa đủ để xây quy tắc. Cần chỉ rõ:

1. Ba năm tính lùi từ ngày nào: ngày lập báo giá, ngày bắt đầu kỳ mới hay một mốc khóa dữ liệu?
2. Xếp hồ sơ vào cửa sổ theo ngày xảy ra sự kiện, ngày thông báo hay ngày ghi nhận thanh toán?
3. Đối tượng được tổng hợp là người, tài sản, địa điểm, pháp nhân, đội xe hay cả nhóm?
4. Quy tắc nhìn nhận hồ sơ đang chờ, bị từ chối, rút yêu cầu hoặc được mở lại là gì?
5. Đo tần suất sự kiện, số yêu cầu, số tiền đã trả, chi phí ước tính hay một chỉ tiêu khác?
6. Có sử dụng dữ liệu từ doanh nghiệp trước không, và điều kiện xác minh là gì?

Không lấy số hồ sơ trong màn hình tiếp nhận làm số lần tổn thất mà chưa xác định đơn vị đếm. Một sự kiện có thể có yêu cầu đầu tiên, bộ hồ sơ bổ sung, yêu cầu mở lại và nhiều lần thanh toán.

### 5.2. Tách sự kiện, yêu cầu, chứng từ và giao dịch tiền

```text
Một sự kiện được bảo hiểm
  └─ một hoặc nhiều yêu cầu liên quan theo thiết kế sản phẩm
       ├─ hồ sơ ban đầu
       ├─ hồ sơ bổ sung có chi phí mới
       ├─ bản gửi lại trùng chứng từ
       └─ một hoặc nhiều giao dịch chi trả/điều chỉnh
```

Việc gộp hay tách “sự kiện” cũng phụ thuộc điều khoản sản phẩm; không chỉ dựa vào việc cùng ngày. Mã liên kết sự kiện, đối tượng, hợp đồng, quyền lợi và chứng từ giúp kiểm tra trùng, nhưng trường hợp chưa chắc phải có tuyến xác minh thay vì tự xóa.

- **Bổ sung có chi phí hợp lệ mới:** có thể tăng chi phí của sự kiện; không tự tăng số sự kiện.
- **Bản gửi lại cùng chứng từ:** không làm phát sinh thêm chi phí, thêm quyền lợi hoặc thêm sự kiện.
- **Nhiều yêu cầu cho các quyền lợi khác nhau:** kiểm tra quy tắc cộng gộp, bù trừ hoặc dùng chung hạn mức theo đúng sản phẩm.
- **Cùng tên người nhưng khác người thật:** không được gộp chỉ bằng chuỗi họ tên.
- **Hồ sơ bị từ chối:** cách đưa vào thống kê định phí phải có quy tắc; không mặc định bằng một tổn thất đã được chấp nhận.

### 5.3. Cơ sở tiền cần được định nghĩa riêng

Nếu mô hình dựa trên số tiền, phải thống nhất liệu đó là:

- Số tiền đã chi trả tại mốc khóa dữ liệu.
- Tổng tổn thất ước tính theo định nghĩa sản phẩm, có thể bao gồm khoản đã trả và dự phòng hồ sơ còn mở.
- Số tiền trước hay sau khoản thu hồi, khấu trừ hoặc phần tái bảo hiểm.
- Chi phí bồi thường có hay không gồm chi phí xử lý.

Nếu dùng **tỷ lệ tổn thất**, tử số và mẫu số phải tương thích về kỳ, nhóm đối tượng và cơ sở ghi nhận. Chẳng hạn, không lấy tiền bồi thường của ba năm chia cho phí của riêng tháng gần nhất rồi tra hệ số.

**Dự phòng ước tính tổn thất** và **khoản giữ chỗ hạn mức chi trả** không phải cùng một khái niệm. Khoản giữ chỗ có thể giúp tránh hai hồ sơ cùng sử dụng phần hạn mức còn lại; không vì vậy mà được cộng trực tiếp vào mọi chỉ tiêu tổn thất dùng định phí. Định nghĩa chỉ tiêu phải nêu rõ nguồn nào được dùng.

### 5.4. Thiếu dữ liệu không có nghĩa là không có tổn thất

Các trạng thái “đã xác minh không có tổn thất”, “không tìm thấy dữ liệu”, “chưa nhận xác nhận” và “nguồn hiện chưa truy cập được” phải được phân biệt. Nếu sản phẩm chỉ cho hệ số giảm khi đã xác minh đầy đủ lịch sử, dữ liệu thiếu phải đi theo tuyến bổ sung hoặc thẩm định, không tự nhận ưu đãi.

Cũng không tự chuyển dữ liệu thiếu thành hệ số phạt cao nhất. Cả cách giảm lẫn tăng đều cần căn cứ quy tắc đã được duyệt. Thông điệp cho người dùng nên nói rõ thiếu bằng chứng nào và bước xử lý tiếp theo.

## 6. Thiết kế luồng báo giá có điểm dừng và dấu vết giải trình

```mermaid
flowchart TD
    A["Nhận yêu cầu và xác định đối tượng bảo hiểm"] --> B["Chọn sản phẩm, kỳ bảo hiểm và phiên bản biểu phí"]
    B --> C["Thu thập nhiệm vụ nghề, địa điểm và lịch sử tổn thất"]
    C --> D{"Đủ dữ liệu và đúng phạm vi?"}
    D -- Không --> E["Bổ sung hoặc chuyển thẩm định"]
    E --> C
    D -- Có --> F["Phân loại, tra hệ số và ghi bằng chứng"]
    F --> G{"Có điều kiện ngoài thẩm quyền tự động?"}
    G -- Có --> H["Thẩm định và phê duyệt ngoại lệ"]
    H --> I{"Được phép báo giá?"}
    I -- Không --> J["Lưu quyết định và lý do; không phát hành giá chấp nhận"]
    I -- Có --> K["Tính phí theo thứ tự và quy tắc làm tròn"]
    G -- Không --> K
    K --> L["Lưu phiên bản báo giá và các điều kiện còn treo"]
    L --> M["Kiểm tra hiệu lực báo giá trước khi chấp nhận"]
    M --> N["Chuyển bước giao kết hoặc phát hành theo quy trình"]
```

Đường quay lại “bổ sung” không có nghĩa hệ thống được lặp vô hạn. Cần có thời hạn, trạng thái đang chờ và người phụ trách. Báo giá nháp có thể cho phép lưu dữ liệu chưa đủ, nhưng phải khác rõ báo giá được phát hành ra ngoài và không được hiển thị giá nháp như cam kết bảo hiểm.

### 6.1. Bộ dữ liệu tối thiểu để tái lập kết quả

| Nhóm | Trường nghiệp vụ cần giữ |
|---|---|
| Định danh | Mã báo giá, phiên bản, bên mua, đối tượng/người được bảo hiểm, quyền lợi |
| Thời gian | Ngày lập, kỳ bảo hiểm dự kiến, thời điểm khóa dữ liệu, ngày hết hiệu lực báo giá |
| Quy tắc | Mã sản phẩm, phiên bản biểu phí, phiên bản danh mục nghề/vùng, quy tắc lịch sử |
| Bằng chứng | Nhiệm vụ thực tế, địa điểm nguồn, hồ sơ lịch sử, trạng thái xác minh và người xác nhận |
| Tính toán | Phí cơ sở, đơn vị tiếp xúc, hệ số theo từng phạm vi, phụ phí/giảm phí, làm tròn, tổng |
| Quyết định | Kết quả thẩm định, điều kiện còn treo, ngoại lệ, người duyệt và thời điểm duyệt |
| Giải trình | Lý do thay đổi so với bản trước, trường thay đổi, tác động phí và điều kiện |

Chỉ lưu hệ số cuối cùng là chưa đủ: sau khi bảng hệ số được cập nhật, báo giá cũ vẫn phải có thể giải thích bằng phiên bản đã dùng. Dữ liệu cá nhân và chứng từ chỉ nên hiện cho vai trò cần sử dụng; bản báo giá gửi ra ngoài không phải nơi đính kèm toàn bộ hồ sơ tổn thất.

### 6.2. Thay đổi đầu vào phải tạo kết quả có phiên bản

Khi khách hàng sửa nghề hoặc vùng, thao tác tính lại cần tạo kết quả nhất quán từ cùng một tập đầu vào. Tránh tình trạng màn hình dùng nghề mới nhưng dịch vụ tính phí vẫn dùng vùng và lịch sử từ một bản cũ không được chỉ định.

Một thông báo giải trình tốt có dạng:

> Phiên bản 02 dùng địa điểm làm việc B thay cho địa chỉ trụ sở A theo xác nhận ngày 28/09. Phân loại nghề được cập nhật theo nhiệm vụ lắp đặt. Tổng phí thay đổi từ 6.600.000 lên 8.448.000 đồng trong mô hình giả định; các quyền lợi chưa được thay đổi. Báo giá còn phụ thuộc việc hoàn tất các điều kiện được nêu.

Không ghi “phí tăng do rủi ro cao” khi không chỉ ra yếu tố hoặc căn cứ nào thay đổi. Nếu hệ số lịch sử thay đổi do sửa hồ sơ trùng, lý do phải phản ánh sửa dữ liệu, không mô tả sai thành khách hàng vừa phát sinh tổn thất mới.

## 7. Ví dụ hoàn chỉnh: báo giá nhóm có nghề và vùng khác nhau

### 7.1. Dữ kiện được cho

Công ty giả định **An Phú** là bên mua bảo hiểm tai nạn nhóm cho hai người được bảo hiểm **Minh** và **Hà**. **Lan** được chỉ định nhận quyền lợi tử vong của Minh; quyền lợi y tế trong tình huống được thanh toán cho Minh theo điều kiện giả định. Bộ phận tài chính của An Phú chuyển tiền phí, không phải vì vậy mà là người được bảo hiểm hay người nhận mọi quyền lợi.

Đây là bản tính thử cho kỳ dự kiến **01/01/2028–31/12/2028**, áp dụng biểu phí giả định `T-28`. Dữ liệu lịch sử được khóa hết ngày **30/09/2027**, xét sự kiện xảy ra trong khoảng **01/10/2025–30/09/2027**, bao gồm hai ngày đầu-cuối. Mọi yếu tố khác giữ nguyên.

Quy tắc của sản phẩm giả định:

- Phí cơ sở là **3.000.000 đồng/người/năm**, cho cùng gói quyền lợi đã xác định.
- Mã nghề `O1`: công việc văn phòng, hệ số **1,00**; mã `O2`: trực tiếp lắp đặt tại hiện trường theo nhiệm vụ đã xác minh, hệ số **1,30**. Nghề ngoài hai mã phải chuyển thẩm định, không tự gán mã.
- Vùng định phí là **địa điểm làm việc đã xác minh**, không phải địa chỉ trụ sở bên mua. Vùng A hệ số **1,00**, vùng B hệ số **1,20**.
- Hệ số lịch sử áp dụng cho **cả nhóm**, dựa trên số sự kiện đủ điều kiện đã được xác minh trong cửa sổ: 0 sự kiện là **0,95**; 1 sự kiện là **1,10**; từ 2 sự kiện là **1,25**. Chỉ dùng bảng khi lịch sử đầy đủ; hồ sơ chưa rõ phải chuyển kiểm tra.
- Hệ số lịch sử được nhân tại **từng dòng phí cá nhân một lần**. Tổng hợp đồng chỉ cộng các dòng, không nhân lịch sử lần nữa.
- Tính nhân ba hệ số; làm tròn đến đồng ở từng dòng, rồi cộng. Các số trong ca này không phát sinh phần lẻ đồng. Không có thuế, phụ phí hoặc giảm phí khác trong bài tính.
- Phát hiện thay đổi trọng yếu hoặc dữ liệu mới trước giao kết phải đi theo quy trình cập nhật/thẩm định của sản phẩm. Mốc khóa trên không phải quyền bỏ qua thông tin phát sinh sau đó.

Thông tin đã kiểm chứng:

| Người | Công việc thực tế | Địa điểm làm việc | Kết quả lịch sử nhóm |
|---|---|---|---|
| Minh | Trực tiếp lắp đặt, thuộc O2 | B | Một sự kiện hợp lệ trong cửa sổ |
| Hà | Văn phòng, thuộc O1 | A | Cùng phạm vi lịch sử nhóm |

Hồ sơ lịch sử có hai lần gửi tài liệu cho **cùng một sự kiện**: bản ban đầu và bộ bổ sung liên kết đúng mã sự kiện. Không có sự kiện khác thuộc cửa sổ; dữ liệu đã được xác nhận đầy đủ. Vì vậy hệ số lịch sử nhóm là **1,10**, không phải 1,25.

### 7.2. Bảng phí đúng

| Người | Phí cơ sở | Hệ số nghề | Hệ số vùng | Hệ số lịch sử | Phí sau điều chỉnh |
|---|---:|---:|---:|---:|---:|
| Minh | 3.000.000 | 1,30 | 1,20 | 1,10 | 5.148.000 |
| Hà | 3.000.000 | 1,00 | 1,00 | 1,10 | 3.300.000 |
| **Tổng** | | | | | **8.448.000 đồng** |

```text
Minh = 3.000.000 × 1,30 × 1,20 × 1,10 = 5.148.000
Hà   = 3.000.000 × 1,00 × 1,00 × 1,10 = 3.300.000
Tổng = 5.148.000 + 3.300.000 = 8.448.000 đồng
```

Hệ số nhóm không nhất thiết phải nhân ở tổng hợp đồng. Trong mô hình này, nó được dùng ở từng dòng để truy được phí của mỗi người; vì vậy không được tính `8.448.000 × 1,10` thêm lần nữa.

### 7.3. Hai lỗi độc lập và cách giải trình

**Lỗi A: chức danh và địa chỉ sai nguồn.** Bản trước ghi Minh là nhân viên văn phòng tại vùng A chỉ vì chức danh “kỹ thuật viên” và địa chỉ công ty nằm ở A. Khi đó phí Minh bị tính thành 3.300.000 đồng; cộng Hà thành 6.600.000 đồng. Sửa đúng nghề và vùng đưa tổng lên 8.448.000 đồng, chênh **1.848.000 đồng**. Chênh lệch này do sửa hai dữ liệu đầu vào, không phải hệ số lịch sử tăng.

**Lỗi B: đếm bộ hồ sơ bổ sung thành sự kiện thứ hai.** Giữ đúng nghề và vùng nhưng gán hệ số lịch sử 1,25 sẽ tạo kết quả:

```text
Minh = 3.000.000 × 1,30 × 1,20 × 1,25 = 5.850.000
Hà   = 3.000.000 × 1,00 × 1,00 × 1,25 = 3.750.000
Tổng sai = 9.600.000 đồng
Chênh so với tổng đúng = 9.600.000 − 8.448.000 = 1.152.000 đồng
```

Hai lỗi là hai phép đối chiếu **độc lập**, không cộng các chênh lệch để tạo thành một khoản thu hoặc hoàn phí. Nếu một bản báo giá thực tế chứa cả hai lỗi, phải tái tính từ tập đầu vào chuẩn và so sánh trực tiếp đúng hai phiên bản đó.

### 7.4. Những gì kết quả chưa cho phép kết luận

- Chưa thể kết luận hợp đồng đã được phát hành hoặc có hiệu lực.
- Không được suy ra nghề O2 bị loại trừ, khấu trừ tăng hoặc quyền lợi y tế giảm chỉ từ hệ số 1,30.
- Không tự dùng biểu phí mới hơn chỉ vì nó vừa được tải lên; phải kiểm tra điều kiện áp dụng cho kỳ và giao dịch.
- Không gán lịch sử riêng cho Minh chỉ vì một sự kiện liên quan Minh nếu sản phẩm giả định đã định phạm vi lịch sử là cả nhóm.
- Sự kiện phát sinh sau 30/09/2027 không được lén đưa vào bản tính mang dấu vết khóa ngày 30/09. Nếu cần cập nhật trước giao kết, tạo phiên bản với mốc dữ liệu và quy tắc cập nhật rõ ràng.

### 7.5. Sản phẩm bàn giao: bản ghi kết quả tính và quy tắc chuyển bước

Bản ghi dưới đây là đầu ra nội bộ hoàn chỉnh cho bước tính thử, không phải xác nhận phát hành. Mã `Q-AP-2028`, phiên bản `02` và các trạng thái trong bảng là quy ước giả định của ví dụ; khi triển khai phải ánh xạ sang trạng thái thực của sản phẩm.

| Thành phần bản ghi | Giá trị của phiên bản 02 |
|---|---|
| Định danh và phạm vi | `Q-AP-2028/02`; bên mua An Phú; gói tai nạn nhóm cho Minh và Hà; kỳ dự kiến 01/01/2028–31/12/2028 |
| Nguồn nghề và vùng | Minh: nhiệm vụ lắp đặt đã xác minh, O2, nơi làm việc B; Hà: văn phòng đã xác minh, O1, nơi làm việc A |
| Quy tắc và mốc dữ liệu | T-28; cửa sổ ngày sự kiện 01/10/2025–30/09/2027, gồm hai đầu; khóa hết 30/09/2027 |
| Lịch sử dùng định phí | Phạm vi cả nhóm; đầy đủ, đã xác minh; một sự kiện; hai lần gửi tài liệu cùng liên kết sự kiện; hệ số 1,10 |
| Kết quả từng dòng | Minh: 3.000.000 × 1,30 × 1,20 × 1,10 = 5.148.000 đồng; Hà: 3.000.000 × 1,00 × 1,00 × 1,10 = 3.300.000 đồng |
| Tổng và làm tròn | 8.448.000 đồng; làm tròn đến đồng từng dòng rồi cộng; không có thành phần phí khác trong mô hình |
| Giải trình so với bản trước | Bản trước dùng O1 và A cho Minh: tổng 6.600.000 đồng. Bản 02 sửa đúng nhiệm vụ và nơi làm việc: tăng 1.848.000 đồng; lịch sử vẫn là 1,10 |
| Trạng thái và quyền hạn | `CALCULATED_DRAFT`: tính xong, chờ rà soát trước phát hành; chưa xác nhận chấp nhận bảo hiểm, chưa đổi quyền lợi |
| Điều kiện chuyển bước | Người có thẩm quyền kiểm tra căn cứ phân loại, điều kiện thẩm định, thời hạn hiệu lực báo giá và thông tin mới trước giao kết; chỉ chuyển sang phát hành báo giá khi các điều kiện của sản phẩm đã hoàn tất |

Quy tắc chuyển bước phải xử lý được cả đường chuẩn lẫn đường chặn:

| Điều kiện đầu vào | Kết quả tính/phân loại | Hành động được phép |
|---|---|---|
| Đủ dữ liệu, nghề O1/O2, vùng A/B, không có ngoại lệ còn treo | Tính theo T-28 và lưu bản ghi nêu trên | Rà soát nội bộ; phát hành báo giá chỉ sau khi đủ điều kiện chuyển bước |
| Nghề ngoài O1/O2 hoặc có nhiều nhiệm vụ nhưng chưa có quy tắc | `PENDING_UNDERWRITING`; chưa có mức phí được chấp nhận | Lưu nháp, giao thẩm định quyết định; không tự lấy hệ số 1,00 hoặc trung bình |
| Lịch sử chưa đầy đủ hoặc quan hệ giữa hai hồ sơ chưa xác minh | `PENDING_HISTORY_VERIFICATION`; không chốt hệ số lịch sử | Giao kiểm chứng sự kiện/chứng từ; không coi trống là 0 hay mặc định 1,25 |
| Phát hiện nơi làm việc của Minh thay đổi sau bản 02 | Bản 02 được giữ nguyên; cần bản tính mới từ tập đầu vào được xác nhận | Tạo phiên bản tiếp theo, đánh giá lại vùng và thẩm định; không ghi đè bản cũ hoặc tự phát hành lại |

Đường ngoại lệ kết thúc bằng trạng thái và người xử lý cụ thể, không bằng một tổng phí 0 đồng dễ bị hiểu nhầm là miễn phí. Sau khi có bằng chứng hoặc phê duyệt, hệ thống tính lại từ một tập đầu vào nhất quán và lưu căn cứ chuyển trạng thái.

### 7.6. Vì sao chọn thiết kế này?

1. **Tách dòng cá nhân với lịch sử nhóm:** nghề và vùng thuộc từng người, còn số sự kiện thuộc nhóm. Ghi rõ cấp áp dụng giúp giải thích phí mỗi người mà không nhân lịch sử lần hai ở tổng.
2. **Liên kết sự kiện thay vì đếm số lần gửi:** bộ bổ sung có thể thêm tiền hợp lệ nhưng không tạo sự kiện mới; điều này ngăn thay hệ số 1,10 thành 1,25 chỉ vì thêm tài liệu.
3. **Đóng băng đầu vào theo phiên bản:** giữ T-28, mốc khóa và bản trước-sau giúp tái lập đúng chênh lệch 1.848.000 đồng. Một cập nhật danh mục hoặc địa chỉ mới không làm báo giá đã lưu tự thay đổi.
4. **Tách tính xong khỏi được phát hành:** bản nháp có đủ phép tính vẫn có thể thiếu điều kiện chấp nhận hoặc thời hạn hiệu lực báo giá. Điểm chặn bảo vệ quy trình thẩm định, đồng thời tránh trình giá như một hợp đồng đã có hiệu lực.

## 8. Phí mới không thay thế hợp đồng có hiệu lực tại ngày sự kiện

### 8.1. Hai trục phiên bản cần quản lý tách biệt

**Định phí giao dịch:** chọn phiên bản biểu phí theo quy tắc cho báo giá mới, tái tục hoặc thay đổi giữa kỳ. Ngày lập, ngày chấp nhận và ngày hiệu lực dự kiến có thể khác nhau; sản phẩm phải quy định mốc quyết định phiên bản.

**Xác định quyền lợi:** dùng hợp đồng và sửa đổi/bổ sung có hiệu lực tại **ngày xảy ra sự kiện**, theo điều kiện thực tế của sản phẩm. Không lấy quyền lợi của bản tái tục để xử lý sự kiện kỳ trước chỉ vì ngày nộp hoặc ngày thanh toán rơi vào kỳ mới. Nếu điều khoản dùng cơ chế kích hoạt khác, chẳng hạn dựa thêm vào thời điểm yêu cầu, phải kiểm tra đầy đủ điều kiện đó, không chỉ thay mốc trong dữ liệu một cách tùy tiện.

Hệ thống cần cho phép truy lại thời gian hiệu lực của điều khoản, chứ không chỉ biết “bản hợp đồng mới nhất”. Một sửa đổi có ngày ghi nhận hôm nay nhưng ngày hiệu lực khác phải được kiểm tra và phê duyệt theo thẩm quyền; không tự hồi tố để đạt kết quả chi trả mong muốn.

### 8.2. Tiểu ca quyền lợi: bổ sung, trùng và hạn mức chung

Tiểu ca này kiểm tra dữ liệu bồi thường gắn với bảo hiểm, **không phải thành phần cộng vào phí 8.448.000 đồng**. Các sự kiện dưới đây nằm sau cửa sổ khóa lịch sử của bản tính ở mục 7, nên không tự sửa bản tính đó. Việc cập nhật báo giá trước giao kết vẫn phải tuân theo quy tắc sản phẩm.

Giả định hợp đồng `G-27` của Minh có hiệu lực trong năm 2027 và quy định:

- Quyền lợi y tế và phẫu thuật cùng sử dụng một hạn mức **50 triệu đồng/người/năm bảo hiểm**.
- Mỗi sự kiện tối đa **20 triệu đồng** sau khấu trừ **2 triệu đồng/sự kiện**; không có đồng chi trả trong ca này.
- Các chi phí được nêu đã được xác minh thuộc phạm vi; không có giới hạn khác.
- Những hồ sơ khác trong cùng năm đã chi **30 triệu đồng**. Khoản này phát sinh ngoài cửa sổ lịch sử của mục 7 và không được hiểu là một sự kiện duy nhất để định phí.
- Một sự kiện của Minh ngày **20/11/2027** có hồ sơ ban đầu gồm **16 triệu đồng** chi phí hợp lệ. Lan là người thụ hưởng tử vong, không phải vì vậy mà nhận khoản y tế này.

Với nhánh không có hồ sơ nào đang giữ chỗ hạn mức:

```text
Hạn mức năm còn trước sự kiện = 50 − 30 = 20 triệu
Quyền lợi ban đầu = min(max(16 − 2, 0), 20, 20) = 14 triệu
Hạn mức năm còn sau khi chi ban đầu = 50 − 30 − 14 = 6 triệu
```

Minh bổ sung **10 triệu đồng chi phí hợp lệ mới của cùng sự kiện**, không phải bản sao của 16 triệu ban đầu. Phải tính lại tổng quyền lợi sự kiện rồi trừ khoản đã chi:

```text
Tổng chi phí sự kiện = 16 + 10 = 26 triệu
Quyền lợi lũy kế được hưởng = min(max(26 − 2, 0), 20, 50 − 30) = 20 triệu
Khoản bổ sung có thể chi = max(20 − 14, 0) = 6 triệu
```

Không trừ thêm 2 triệu như một sự kiện mới. Không lấy `10 − 2 = 8 triệu` để chi thêm. Nếu tài liệu bổ sung chỉ là bản sao chứng từ đã tính, tổng chi phí vẫn là 16 triệu và khoản chi thêm là **0**.

**Nhánh cạnh tranh hạn mức, độc lập với nhánh trên:** sau khi sự kiện của Minh đã nhận 14 triệu, một hồ sơ khác cùng dùng hạn mức năm giữ chỗ hợp lệ **4 triệu đồng**. Giả định sản phẩm quy định khoản giữ chỗ phải được tính khi xác nhận khả năng chi thêm. Khi đó, trước bổ sung, tiền còn khả dụng là `50 − 30 − 14 − 4 = 2 triệu`; khoản tăng quyền lợi của sự kiện tối đa chỉ có thể chi thêm **2 triệu tại thời điểm này**, không phải 6 triệu. Nếu hồ sơ kia được xác nhận không chi và giải phóng toàn bộ 4 triệu, hồ sơ bổ sung phải được đánh giá lại; không tự thanh toán do chỉ nhận một thông báo giải phóng.

Đây là quy tắc giữ chỗ **giả định**. Với sản phẩm có cơ chế phân bổ khác, phải đặc tả cơ chế đó. Hai yêu cầu được xử lý đồng thời cần kiểm tra/cập nhật cùng khóa hạn mức một cách nhất quán, tránh mỗi yêu cầu nhìn thấy cùng một số dư rồi cùng sử dụng. Khóa hạn mức trong ca này gồm người Minh, năm bảo hiểm và nhóm quyền lợi chung, không phải toàn bộ nhóm An Phú.

Nếu bản tái tục `G-28` có hạn mức hoặc khấu trừ khác, các giá trị đó **không áp dụng** cho sự kiện ngày 20/11/2027 của `G-27`. Nộp bổ sung vào tháng 01/2028 cũng không biến sự kiện thành sự kiện năm 2028.

## 9. Điều kiện nghiệm thu theo các nhóm rủi ro nghiệp vụ

Không cần kiểm thử mọi tổ hợp một cách mù quáng. Chọn trường hợp làm lộ sai nguồn, sai phạm vi, sai thời điểm hoặc sai thứ tự tính.

| Nhóm kiểm tra | Dữ kiện kiểm tra | Kỳ vọng cần quan sát |
|---|---|---|
| Nghề thực tế | Cùng chức danh nhưng nhiệm vụ văn phòng và lắp đặt khác nhau | Phân loại theo nhiệm vụ và bằng chứng; giữ lý do |
| Nghề không có mã | Mô tả chưa ánh xạ được | Chuyển thẩm định; không tự gán hệ số 1,00 |
| Nhiều nghề | Có hai nhiệm vụ với tỷ trọng khác nhau | Đúng quy tắc đã duyệt hoặc dừng khi thiếu quy tắc |
| Địa chỉ nguồn | Trụ sở A, địa điểm làm việc B | Dùng trường nguồn sản phẩm quy định |
| Vùng không xác định | Mã địa chỉ không tra được ở phiên bản hiện hành | Yêu cầu làm rõ; không đoán vùng |
| Ranh giới lịch sử | Sự kiện ngay đầu/cuối cửa sổ và ngay ngoài cửa sổ | Bao gồm/loại đúng theo mốc đã đặc tả |
| Hồ sơ bổ sung | Hai bộ tài liệu cùng sự kiện, có chi phí mới | Không tăng số sự kiện; cộng tiền đúng chỉ tiêu nếu có |
| Hồ sơ trùng | Cùng chứng từ gửi hai lần | Không đếm hoặc chi lặp; giữ dấu vết xác minh |
| Lịch sử chưa đủ | Nguồn dữ liệu chưa xác nhận | Không coi là 0 và không tự gán hệ số phạt |
| Hệ số nhóm | Hệ số đã dùng từng dòng | Tổng chỉ cộng; không nhân lại |
| Làm tròn/trần sàn | Dữ liệu sát ngưỡng và có số lẻ | Đúng cấp áp dụng, đơn vị tiền và thứ tự |
| Hiệu lực | Cùng đầu vào nhưng giao dịch ở hai kỳ biểu phí | Chọn đúng phiên bản; tái lập được bản cũ |
| Ngoại lệ thủ công | Người dùng sửa hệ số hoặc phí | Kiểm tra thẩm quyền, lý do, phiên bản trước-sau |
| Quyền lợi sự kiện cũ | Bổ sung sau tái tục | Dùng hợp đồng tại sự kiện; không dùng hạn mức kỳ mới |
| Hạn mức dùng chung | Hai hồ sơ cùng đòi phần số dư | Không vượt mức theo cơ chế giữ chỗ/phân bổ của sản phẩm |

### 9.1. AC-01 — Một tiêu chí có thể chuyển thành kiểm thử

```text
Cho trước:
- Báo giá dùng đúng T-28, dữ liệu đã xác minh đầy đủ.
- Minh: phí cơ sở 3.000.000; O2=1,30; vùng B=1,20.
- Hà: phí cơ sở 3.000.000; O1=1,00; vùng A=1,00.
- Nhóm có một sự kiện đủ điều kiện; hệ số lịch sử 1,10.
- Không có thành phần phí khác.

Khi:
- Tính phí và lưu phiên bản báo giá.

Thì:
- Minh: 5.148.000 đồng; Hà: 3.300.000 đồng.
- Tổng: 8.448.000 đồng; không nhân hệ số nhóm lần hai.
- Có dấu vết T-28, nguồn dữ liệu, thời điểm khóa lịch sử và từng hệ số.
- Không tự thay quyền lợi, khấu trừ, giới hạn hoặc trạng thái phát hành hợp đồng.
```

Với đầu vào thiếu, tiêu chí nghiệm thu không nên chỉ ghi “báo lỗi”. Cần nói rõ trạng thái, dữ liệu còn thiếu, ai xử lý tiếp và liệu báo giá có được phát hành hay chỉ lưu nháp.

### 9.2. Các tiêu chí Given–When–Then cho nhánh biên

Mỗi dòng là một ca độc lập, bắt đầu lại từ dữ kiện của mục 7 hoặc tiểu ca mục 8 được chỉ rõ, không cộng dồn thay đổi giữa các dòng. Cùng tiêu chí đường chuẩn ở trên, bảy dòng này tạo thành tám tiêu chí có đầu vào và kết quả quan sát được.

| Mã | Given — Cho trước | When — Khi | Then — Thì |
|---|---|---|---|
| AC-02 | Dữ kiện mục 7, riêng nhiệm vụ của Minh chưa ánh xạ được O1/O2 | Yêu cầu tính và phát hành | Lưu nháp `PENDING_UNDERWRITING`, giao thẩm định; không gán 1,00, không phát hành giá chấp nhận |
| AC-03 | Dữ kiện mục 7, một sự kiện đã xác minh nhưng lịch sử nhóm chưa được xác nhận đầy đủ | Chốt hệ số lịch sử | Chuyển `PENDING_HISTORY_VERIFICATION`; không tự chốt 1,10, 0,95 hoặc 1,25 |
| AC-04 | Dữ kiện mục 7; cùng bộ chứng từ của sự kiện duy nhất bị gửi lại thêm một lần | Kiểm chứng trùng và tính lại | Số sự kiện vẫn là 1, hệ số 1,10, tổng 8.448.000 đồng; lưu quan hệ bản trùng, không tạo chi phí mới |
| AC-05 | Dữ kiện mục 7; sự kiện duy nhất nằm đúng ngày 01/10/2025 hoặc 30/09/2027, các bằng chứng vẫn đầy đủ | Lọc theo cửa sổ đã chốt | Mỗi biến thể đều đếm 1 sự kiện, tổng 8.448.000 đồng vì cả hai ngày biên được bao gồm |
| AC-06 | Dữ kiện mục 7; thay ngày của sự kiện duy nhất thành 30/09/2025; xác nhận không còn sự kiện nào trong cửa sổ | Tính lại từ đầu | Đếm 0, hệ số 0,95; Minh 4.446.000, Hà 2.850.000, tổng 7.296.000 đồng; giữ lý do loại ngoài cửa sổ |
| AC-07 | Nhánh không giữ chỗ ở mục 8.2; đã chi 14 triệu cho sự kiện 20/11/2027, bổ sung 10 triệu hợp lệ mới vào 01/2028 | Đánh giá bổ sung | Dùng G-27; quyền lợi lũy kế 20 triệu, chi thêm 6 triệu; không trừ khấu trừ lần hai và không dùng G-28 |
| AC-08 | Nhánh cạnh tranh độc lập ở mục 8.2; đã chi 14 triệu và hồ sơ khác giữ chỗ hợp lệ 4 triệu | Xác nhận khoản bổ sung tại thời điểm này | Chỉ còn 2 triệu khả dụng; kiểm tra/cập nhật cùng khóa hạn mức, không cho hai hồ sơ dùng trùng số dư |

## 10. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Sao chép hệ số nghề/vùng từ sản phẩm khác vì nhãn giống nhau | Cơ sở rủi ro, quyền lợi và mô hình định phí khác; giá có thể đúng số học nhưng sai sản phẩm | Tra đúng biểu phí đã duyệt cho sản phẩm và kỳ áp dụng; mã chưa ánh xạ phải chuyển thẩm định |
| Dùng danh mục hiện tại để giải thích báo giá cũ | Hệ số hoặc cách phân vùng đã đổi khiến kết quả quá khứ không tái lập được | Giữ phiên bản danh mục và đầu vào của từng báo giá; chỉ dùng phiên bản mới khi quy tắc giao dịch cho phép |
| Lấy nghề/địa chỉ bên mua hoặc người đóng phí thay dữ liệu người được bảo hiểm | Nhầm vai trò giao kết/thanh toán với đối tượng chịu rủi ro; Minh bị tính theo trụ sở A thay nơi làm B | Gắn dữ liệu với đúng đối tượng, trường địa điểm nguồn và bằng chứng nhiệm vụ thực tế |
| Đếm mỗi bộ bổ sung hoặc lần thanh toán thành một tổn thất | Cùng sự kiện bị đếm nhiều lần, như đổi nhầm 1,10 thành 1,25 | Kiểm chứng mã liên kết sự kiện, yêu cầu và chứng từ; tách chi phí mới khỏi bản gửi trùng |
| Đồng nhất dữ liệu trống với không có tổn thất | Chưa nhận/chưa xác minh bị hiểu thành kết quả kiểm chứng; tạo giảm hoặc tăng phí không có căn cứ | Dùng trạng thái riêng cho thiếu dữ liệu, đang xác minh và xác nhận không tổn thất; chỉ tra bảng khi đủ điều kiện |
| Nhân hệ số nhóm tại từng người rồi nhân lại ở tổng | Phạm vi áp dụng không được đặc tả; tổng bị điều chỉnh hai lần | Ghi cấp áp dụng cho từng thành phần; ở ví dụ này tổng chỉ cộng 5.148.000 và 3.300.000 đồng |
| Coi mọi điều chỉnh là phép nhân | Bỏ qua ma trận kết hợp, khoản cộng cố định, trần/sàn và thứ tự; có thể tính lặp tương tác nghề-vùng | Mô tả công thức, cơ sở tính, thứ tự và cấp làm tròn; kiểm tra với bảng quyết định của đúng sản phẩm |
| Lẫn dự phòng tổn thất với giữ chỗ hạn mức chi trả | Hai khoản có mục đích và cơ sở khác nhau; làm sai chỉ tiêu định phí lẫn tiền còn khả dụng | Chốt nguồn/cơ sở tiền cho chỉ tiêu lịch sử; quản lý riêng sổ hạn mức, khoản đã chi và giữ chỗ theo sản phẩm |
| Xem tăng phí là tự động thay quyền lợi hoặc loại trừ | Một kết quả định phí bị hiểu thành sửa điều khoản, dù chưa có chấp nhận tương ứng | Tách kết quả giá khỏi quyết định thẩm định và phiên bản điều khoản; chỉ cập nhật quyền lợi theo thay đổi được chấp thuận |
| Ghi đè đầu vào hoặc giá cũ khi sửa dữ liệu | Không còn chứng minh được khách hàng đã nhận bản nào và chênh lệch do đâu | Tạo phiên bản mới, giữ bản trước, căn cứ thay đổi và người duyệt; đối chiếu trực tiếp hai tập đầu vào |
| Dùng quyền lợi kỳ tái tục cho sự kiện cũ vì hồ sơ bổ sung đến muộn | Sai ngày hiệu lực; có thể dùng nhầm trần, khấu trừ và số dư của năm mới | Truy hợp đồng/sửa đổi tại ngày sự kiện; tính quyền lợi lũy kế rồi trừ phần đã chi và kiểm tra hạn mức chung |
| Đính kèm toàn bộ hồ sơ tổn thất vào báo giá gửi ra ngoài | Giải trình giá trở thành chia sẻ dữ liệu cá nhân vượt nhu cầu của người nhận | Chỉ nêu yếu tố và lý do đổi phí cần thiết; phân quyền chứng từ chi tiết trong hồ sơ nội bộ |

## 11. Bài thực hành

Hãy tự giải trước khi mở phần đối chiếu. Mỗi bài dùng đúng dữ kiện riêng, không cộng kết quả các bài thành một báo giá chung.

### Bài 1. Nhận diện hệ số bị nhân lặp

Biểu phí giả định quy định phí cơ sở 2.000.000 đồng/người/năm, hệ số nghề 1,25, vùng 1,10 và lịch sử 0,90. Nhân các hệ số đúng một lần tại từng người; không có thành phần khác; làm tròn đến đồng. Nhóm chỉ có một người. Nhân viên đã có kết quả 2.475.000 đồng nhưng tiếp tục nhân 0,90 ở tổng hợp đồng.

**Yêu cầu:** tính giá đúng, giá sai và chênh lệch; nêu sửa quy tắc tổng hợp thế nào.

<details>
<summary>Đáp án gợi ý bài 1</summary>

```text
Giá đúng = 2.000.000 × 1,25 × 1,10 × 0,90 = 2.475.000 đồng
Giá sai = 2.475.000 × 0,90 = 2.227.500 đồng
Chênh lệch thiếu = 247.500 đồng
```

Tổng hợp đồng chỉ cộng các dòng đã tính, không nhân lịch sử lần hai. Cần lưu phạm vi áp dụng của từng thành phần trong mô hình, không chữa bằng cách bỏ hệ số khỏi một dòng ngẫu nhiên.

</details>

### Bài 2. Chức danh chưa đủ để gán nghề

Một sản phẩm giả định chỉ tự động tính phí cho O1 là công việc văn phòng hoàn toàn; O2 là trực tiếp lắp đặt tại hiện trường. Hồ sơ ghi “kỹ thuật viên”, có xác nhận người này làm tại văn phòng khoảng 60% thời gian và tham gia lắp đặt khoảng 40%. Chưa có quy tắc cho người làm hai nhóm nhiệm vụ.

**Yêu cầu:** có thể tự chọn O1 vì chiếm đa số thời gian không? Cần bổ sung hoặc xác nhận điều gì trước khi phát hành giá?

<details>
<summary>Đáp án gợi ý bài 2</summary>

Không thể tự chọn O1 hoặc tự tính trung bình hệ số. Cần quy tắc phân loại người có nhiều nhiệm vụ do sản phẩm/thẩm định phê duyệt, đồng thời xác minh nội dung lắp đặt và điều kiện liên quan. Có thể lưu nháp với trạng thái chờ thẩm định nếu quy trình cho phép; không trình giá như mức đã được chấp nhận. Kết quả phải giữ được căn cứ và người quyết định mã nghề.

</details>

### Bài 3. Lịch sử chưa thể chốt hệ số

Một biểu phí giả định xét ngày sự kiện trong năm 2026, chỉ đếm sự kiện được xác minh thuộc phạm vi. Hệ số: 0 sự kiện là 0,95; 1 sự kiện là 1,10; từ 2 là 1,25. Quy tắc yêu cầu chuyển kiểm tra nếu có hồ sơ chưa đủ thông tin để xác định điều kiện đếm.

Dữ liệu khóa ngày 15/01/2027:

| Dòng dữ liệu | Nội dung |
|---|---|
| E1-A | Sự kiện E1 ngày 03/02/2026, đã xác minh đủ điều kiện |
| E1-B | Bộ bổ sung của E1, liên kết đã xác minh, không phải sự kiện mới |
| E2-A | Sự kiện E2 ngày 20/11/2026, đang xác minh phạm vi |
| E3-A | Sự kiện E3 ngày 31/12/2025, đã xác minh |

**Yêu cầu:** được chốt ngay 1,10 hay 1,25 không? Nếu sau đó E2 được xác nhận không thuộc điều kiện đếm, kết quả là gì?

<details>
<summary>Đáp án gợi ý bài 3</summary>

Chưa chốt hệ số: E2 còn thiếu điều kiện để xác định có được đếm hay không. E1-A và E1-B chỉ là một sự kiện; E3 nằm ngoài cửa sổ dù dữ liệu được biết tại mốc khóa. Sau khi xác nhận E2 không thuộc điều kiện đếm và toàn bộ lịch sử đã đầy đủ, số sự kiện đủ điều kiện là 1, hệ số 1,10. Lưu căn cứ loại E2 và phiên bản dữ liệu, không xóa hồ sơ để ép số đếm về 1.

</details>

### Bài 4. Phí thay đổi giữa kỳ không phải phí cả năm

Một hợp đồng giả định cho phép thu thêm phí theo chênh lệch phí năm nhân tỷ lệ thời gian còn lại. Quy ước riêng của bài là **90/360**, không có phí tối thiểu, thuế hoặc thành phần khác. Phí năm trước thay đổi là 6.600.000 đồng; phí năm sau thay đổi là 8.448.000 đồng. Thay đổi đã được chấp thuận đúng thẩm quyền và có hiệu lực từ ngày được quy định.

**Yêu cầu:** tính phần phí thu thêm và nêu vì sao không được áp dụng cách này cho mọi hợp đồng.

<details>
<summary>Đáp án gợi ý bài 4</summary>

```text
Chênh lệch phí năm = 8.448.000 − 6.600.000 = 1.848.000 đồng
Phí thu thêm = 1.848.000 × 90/360 = 462.000 đồng
```

Đây là kết quả theo quy ước giả định đã cho. Sản phẩm khác có thể dùng cơ sở ngày khác, bảng phí ngắn hạn, phí tối thiểu hoặc điều kiện hoàn phí riêng. Không suy ra thay đổi hồi tố và không sửa quyền lợi của sự kiện trước ngày hiệu lực thay đổi.

</details>

### Bài 5. Hồ sơ bổ sung sau tái tục

Sự kiện xảy ra trong kỳ cũ. Hợp đồng kỳ cũ quy định khấu trừ 1 triệu/sự kiện, trần 10 triệu/sự kiện, và còn 8 triệu hạn mức năm **trước khi chi bất kỳ khoản nào cho sự kiện này**. Chi phí hợp lệ ban đầu 7 triệu, đã chi 6 triệu. Trong kỳ mới, người được bảo hiểm nộp thêm 5 triệu chi phí hợp lệ mới của cùng sự kiện. Không có hồ sơ khác sử dụng hoặc giữ chỗ hạn mức. Hợp đồng kỳ mới có trần sự kiện 20 triệu.

**Yêu cầu:** tính khoản chi bổ sung và nêu có dùng trần 20 triệu không.

<details>
<summary>Đáp án gợi ý bài 5</summary>

```text
Tổng chi phí sự kiện = 7 + 5 = 12 triệu
Quyền lợi lũy kế theo kỳ cũ = min(max(12 − 1, 0), 10, 8) = 8 triệu
Chi bổ sung = max(8 − 6, 0) = 2 triệu
```

Không dùng trần 20 triệu của kỳ mới. Không trừ khấu trừ thêm lần nữa và không nhầm 8 triệu là hạn mức còn sau khoản đã chi 6 triệu. Cần kiểm tra ngày sự kiện, phiên bản hợp đồng, liên kết hồ sơ, chứng từ mới và trạng thái hạn mức trước khi quyết định chi.

</details>

## 12. Câu hỏi tự kiểm tra

1. Vì sao hai người cùng chức danh vẫn có thể cần hai mã nghề khác nhau?
2. Dữ liệu lịch sử trống khác gì xác nhận không có tổn thất?
3. Một hệ số lịch sử áp dụng cho nhóm có nhất thiết phải nhân ở cấp tổng hợp đồng không?
4. Thay hệ số vùng có tự đổi phạm vi địa lý được bảo hiểm không?
5. Vì sao không được lấy số tiền dự phòng bất kỳ làm số tiền đã chi trả?
6. Hồ sơ bổ sung nộp trong kỳ mới phải kiểm tra hợp đồng nào?
7. Hai hồ sơ cùng sử dụng một hạn mức cần kiểm tra điều gì ngoài quyền lợi riêng của từng hồ sơ?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–7</summary>

1. Nhiệm vụ thực tế và tiếp xúc rủi ro có thể khác; phân loại phải theo danh mục và bằng chứng của sản phẩm.
2. Trống có thể là chưa khai, chưa nhận hoặc chưa xác minh; xác nhận không có tổn thất là một kết quả kiểm chứng theo phạm vi và cửa sổ cụ thể.
3. Không. Mô hình quyết định cấp áp dụng; đã dùng ở từng dòng thì không nhân lại ở tổng.
4. Không. Định phí và điều kiện bảo hiểm là các thành phần khác nhau, cần quy tắc và chấp nhận tương ứng.
5. Cơ sở tiền, mục đích và mốc ghi nhận khác nhau; phải dùng đúng chỉ tiêu mà biểu phí quy định.
6. Hợp đồng và sửa đổi có hiệu lực tại ngày xảy ra sự kiện, cùng các điều kiện kích hoạt liên quan của sản phẩm, không chỉ bản mới nhất.
7. Hạn mức chung còn khả dụng, khoản đã chi/giữ chỗ theo quy tắc, khóa phân bổ và xử lý đồng thời; không cho cả hai sử dụng cùng một số dư.

</details>

## 13. Checklist trước khi phát hành kết quả báo giá

- [ ] Đã định danh đúng bên mua, người/đối tượng được bảo hiểm và vai trò người thụ hưởng.
- [ ] Đã chốt sản phẩm, quyền lợi, đơn vị tiếp xúc, kỳ bảo hiểm và phiên bản biểu phí.
- [ ] Nghề phản ánh nhiệm vụ thực tế; trường hợp nhiều nghề hoặc chưa có mã được xử lý đúng thẩm quyền.
- [ ] Vùng lấy từ đúng loại địa điểm; bảng ánh xạ và ngày hiệu lực rõ ràng.
- [ ] Cửa sổ lịch sử, mốc khóa, phạm vi tổng hợp và đơn vị đếm đã được xác nhận.
- [ ] Bổ sung, gửi trùng và nhiều yêu cầu của cùng sự kiện được liên kết và kiểm chứng.
- [ ] Chỉ tiêu tiền dùng định phí đúng cơ sở, không lẫn với số dư hạn mức hay khoản giữ chỗ.
- [ ] Dữ liệu thiếu được phân biệt với không có tổn thất; không tự gán hệ số.
- [ ] Hệ số/phụ phí/giảm phí áp dụng đúng cấp, không nhân hoặc cộng lặp.
- [ ] Thứ tự tính, phí tối thiểu/tối đa, thời hạn và làm tròn có thể tái lập.
- [ ] Ngoại lệ có lý do, phê duyệt và dấu vết giá trước-sau; không ghi đè bản đã gửi.
- [ ] Điều kiện còn treo, hiệu lực báo giá và yêu cầu cập nhật trước giao kết được thể hiện rõ.
- [ ] Không trình báo giá như xác nhận đã phát hành hoặc tự thay đổi điều khoản bảo hiểm.
- [ ] Hồ sơ quyền lợi dùng đúng hợp đồng tại sự kiện, kiểm tra khấu trừ, trần, phần đã chi và hạn mức chung.
- [ ] Thông tin giải trình đủ dùng nhưng không công khai dữ liệu tổn thất cá nhân vượt nhu cầu.

**Điểm cần nhớ:** Một khoản phí có thể đúng phép tính nhưng sai nghiệp vụ nếu dùng sai người, sai địa điểm, sai cửa sổ tổn thất hoặc sai phiên bản biểu phí. Tính đúng phải đi cùng khả năng giải trình và điểm dừng khi dữ liệu chưa đủ. Khi chuyển sang bồi thường, phải quay về hợp đồng có hiệu lực tại sự kiện và hạn mức thực còn khả dụng, không lấy báo giá mới làm căn cứ thay thế.

## Tài liệu tham khảo

Các nguồn sau được đối chiếu ngày **17/12/2026**. Đây là nguồn tham khảo chính thức về cách tổ chức yếu tố định phí trong những thị trường và sản phẩm cụ thể; bài học không xem chúng là quy định áp dụng tại Việt Nam. Mọi hệ số và phép tính tình huống ở trên đều do bài học giả định.

1. [Texas Department of Insurance — How are your auto and homeowners insurance costs calculated?](https://www.tdi.texas.gov/CONSUMER/how-are-your-auto-and-homeowners-insurance-costs-calculated.html): phân biệt rate/premium và minh họa yếu tố giá theo loại bảo hiểm.
2. [Travelers — Workers compensation cost](https://www.travelers.com/business-insurance/workers-compensation/workers-comp-cost): tham khảo vai trò loại công việc, tiền lương, địa điểm và lịch sử tổn thất trong sản phẩm bồi thường cho người lao động tại Hoa Kỳ.
3. [NAIC — Auto Insurance](https://content.naic.org/consumer/auto-insurance.htm): tham khảo việc phân biệt thẩm định rủi ro và xác định mức giá, cùng nhu cầu kiểm chứng thông tin báo giá.
