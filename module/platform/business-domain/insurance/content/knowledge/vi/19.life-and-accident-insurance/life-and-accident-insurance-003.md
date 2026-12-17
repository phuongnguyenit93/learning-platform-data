# Tử vong do tai nạn và quyền lợi tăng thêm theo nguyên nhân

> **Trọng tâm:** Cùng một sự kiện tử vong có thể làm phát sinh quyền lợi nhân thọ và một khoản bảo vệ tai nạn, nhưng không có nghĩa mọi tỷ lệ xuất hiện trên bảng quyền lợi đều được cộng lại. BA bảo hiểm phải nối được bằng chứng về nguyên nhân, hoàn cảnh, thời gian và phiên bản điều khoản với từng lớp quyền lợi, rồi chỉ trả phần còn được hưởng sau những khoản đã ghi nhận đúng phạm vi.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt xác nhận tử vong, xác nhận tử vong do tai nạn và xác nhận hoàn cảnh đủ điều kiện cho mức tăng thêm.
2. Nhận diện một tỷ lệ là mức của cả quyền lợi hay khoản bổ sung ngoài quyền lợi khác, đồng thời xác định các nhóm được cộng hoặc chỉ chọn một.
3. Chọn đúng ngày tham chiếu cho hiệu lực, số tiền bảo hiểm, quan hệ nhân quả, người thụ hưởng và giới hạn của từng quyền lợi.
4. Lập ma trận bằng chứng, trạng thái đánh giá và hành động tiếp theo mà không biến thiếu thông tin thành kết luận từ chối.
5. Tính quyền lợi tai nạn theo nguyên nhân, khoản điều chỉnh lũy kế và số còn phải chi mà không trừ khoản đã trả hai lần.
6. Kiểm soát hồ sơ bổ sung, yêu cầu trùng, nhiều quyết định cùng sử dụng một giới hạn và lệnh chi chưa rõ kết quả.
7. Đặc tả đầu ra bàn giao, tiêu chí nghiệm thu và thông báo giúp người xử lý giải thích được từng thành phần của số tiền cuối cùng.

## 1. Phạm vi: một cái chết, nhiều câu hỏi nghiệp vụ khác nhau

Bài học tập trung vào việc phân tích **quyền lợi tử vong do tai nạn và mức tăng theo nguyên nhân hoặc hoàn cảnh của tai nạn**. Đây không phải hướng dẫn giám định y khoa, kết luận điều tra hay tư vấn về một hợp đồng thực tế. Những quyết định chuyên môn phải do bộ phận có thẩm quyền thực hiện trên bằng chứng phù hợp; nhiệm vụ của BA là làm rõ câu hỏi cần trả lời, dữ liệu cần có, quy tắc áp dụng và cách các quyết định nối với nhau.

Một yêu cầu “xin nhận quyền lợi tử vong tai nạn” ít nhất chứa sáu câu hỏi:

| Câu hỏi | Kết luận cần có | Không được suy ra chỉ từ |
|---|---|---|
| Người nào tử vong? | Đúng người được bảo hiểm của phạm vi đang xét | Người nộp có cùng họ hoặc cùng địa chỉ |
| Quyền lợi nào đang bảo vệ? | Đúng sản phẩm, phiên bản và khoảng hiệu lực | Hợp đồng chính đang hiển thị một nhãn duy nhất |
| Tai nạn có dẫn đến tử vong theo định nghĩa? | Kết luận nguyên nhân và điều kiện thời gian | Giấy tờ có từ “tai nạn” ở một trường ghi chú |
| Hoàn cảnh tăng mức có được chứng minh? | Đúng nhóm nguyên nhân hoặc hoàn cảnh đủ điều kiện | Có vé, hóa đơn hoặc địa điểm quen thuộc riêng lẻ |
| Có thể trả đồng thời những thành phần nào? | Quy tắc cộng, chọn nhóm, giới hạn và khấu trừ | Dòng quảng bá có nhiều tỷ lệ phần trăm |
| Trả thêm cho ai, bao nhiêu và khi nào? | Quyền nhận, số còn phải chi, trạng thái thanh toán | Người nộp cung cấp được tài khoản ngân hàng |

“Tử vong do tai nạn” mô tả quan hệ giữa sự kiện và hậu quả. “Đang là hành khách trên phương tiện thuộc định nghĩa” hoặc “tai nạn trong hoàn cảnh đặc biệt” lại là điều kiện để chọn một nhánh chi trả. Một hồ sơ có thể đủ căn cứ cho câu hỏi thứ nhất nhưng chưa đủ cho câu hỏi thứ hai. Vì vậy, mô hình chỉ có ô `Nguyên nhân = Tai nạn` sẽ không đủ cho bài toán tăng thêm.

**Căn cứ pháp luật cần đọc:** Điều 17–19 Luật Kinh doanh bảo hiểm đặt nền về nội dung hợp đồng, bằng chứng giao kết và việc thể hiện, giải thích điều khoản loại trừ. Điều 40–41 cần được đọc khi xác định trường hợp không trả và quyền của người thụ hưởng. Không thể tự bổ sung một loại trừ hoặc chuyển quyền nhận chỉ bằng quy trình nội bộ. [Luật Kinh doanh bảo hiểm, bản hợp nhất 31/VBHN-VPQH năm 2026](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf#page=11).

Các bảng và ca số học bên dưới là **mô hình học tập giả lập**. Mọi tỷ lệ, mốc thời gian, cách thanh toán phần không tranh chấp và cách dùng chung giới hạn trong ca phải được hiểu trong đúng bộ quy tắc đã công bố cho ca đó, không gán cho sản phẩm dẫn nguồn.

## 2. Đọc đúng cấu trúc quyền lợi trước khi nhân tỷ lệ

### 2.1. Ba cấu trúc có thể trông giống nhau trên màn hình

Một câu “tử vong do tai nạn giao thông: 200% số tiền bảo hiểm” chưa cho biết tổng tiền phải trả. Cần xác định 200% nằm trong cấu trúc nào:

| Cấu trúc | Ý nghĩa của tỷ lệ | Cách mô hình hóa |
|---|---|---|
| Quyền lợi tai nạn độc lập | Tỷ lệ tính ra toàn bộ mức của quyền lợi tai nạn đó | Một kết quả cho nhóm tai nạn, chưa mặc định có tử vong nhân thọ |
| Tai nạn là khoản bổ sung | Mức tính theo tai nạn được thêm vào một quyền lợi tử vong khác nếu cả hai đủ điều kiện | Hai dòng quyền lợi với căn cứ và giới hạn riêng |
| Bảng tổng quyền lợi theo nguyên nhân | Tỷ lệ đã đại diện cho tổng được hưởng trong phạm vi bảng | Không cộng lại dòng tử vong đã nằm trong tổng |

Ví dụ độc lập, đều dùng số tiền bảo hiểm 300 triệu đồng:

- Bảng A quy định tổng tai nạn thông thường 100%, nhóm đặc biệt 200% và chỉ chọn một nhóm. Kết quả nhóm đặc biệt là **600 triệu**, không phải 300 + 600 triệu.
- Bảng B có tử vong chính 900 triệu và quyền lợi tai nạn bổ sung bằng 200% của 300 triệu. Nếu đều đạt điều kiện và không có khoản điều chỉnh, hai dòng cộng thành **1,5 tỷ**.
- Bảng C nói tổng chi trả đã bao gồm quyền lợi chính là 200% của 300 triệu. Cộng thêm 900 triệu từ một dòng đã nằm trong tổng là đếm lại; phải đọc rõ quan hệ giữa bảng và quyền lợi chính trước khi tính.

Không thể chọn B chỉ vì cho ra số cao hơn. Tên cột, chú thích, phần định nghĩa và điều khoản liên quan mới quyết định cấu trúc. Khi tài liệu mâu thuẫn, đầu ra phân tích phải là yêu cầu làm rõ có thẩm quyền, không phải một phép tính “có lợi” hoặc “an toàn” do BA tự đặt.

### 2.2. Hai minh họa từ điều khoản thực, không trộn công thức

Điều 3.2 của bộ điều khoản Manulife liên kết chung đóng phí linh hoạt **phiên bản 2 – Tăng cường bảo vệ**, công bố trong bộ tài liệu Khởi Đầu Hạnh Phúc, thiết kế khoản tai nạn bổ sung bên cạnh quyền lợi tử vong. Bảng chia các nhánh, có điều kiện tuổi và quy định điều chỉnh đối với quyền lợi đã trả trước. Đây là ví dụ cần mô hình hóa quan hệ giữa các quyền lợi, không chỉ lưu một hệ số. [Manulife, Điều 3.1–3.3](https://www.manulife.com.vn/content/dam/insurance/vn/documents/khoi-dau-hanh-phuc/kdhp-quy-tac-dieu-khoan.pdf#page=7).

Trong khi đó, **SUN–Vững Bước**, bản điều chỉnh ngày 22/04/2026, Điều 1.2 quy định mức của quyền lợi tử vong tai nạn: nhánh chuyến bay thương mại phù hợp là 300%, một số hoàn cảnh khác là 200%, còn nhánh thông thường là 100%. Nếu một tai nạn cùng đáp ứng nhiều nhánh, chỉ dùng tỷ lệ lớn nhất. Điều 23 còn ràng buộc định nghĩa tai nạn và quan hệ tử vong trong 180 ngày; phương tiện công cộng có tiêu chí riêng, không bao gồm taxi hoặc xe công nghệ. Không mang các tiêu chí này sang mọi hợp đồng. [Sun Life, Điều 1.2](https://www.sunlife.com.vn/content/dam/sunlife/regional/vietnam/documents/quy-tac-va-dieu-khoan-sun-vung-buoc-22042026.pdf#page=2), [Điều 23](https://www.sunlife.com.vn/content/dam/sunlife/regional/vietnam/documents/quy-tac-va-dieu-khoan-sun-vung-buoc-22042026.pdf#page=16).

Hai ví dụ không phải hai lựa chọn tính cho cùng khách hàng. BA phải ghi nhận sản phẩm, thế hệ điều khoản, phạm vi hợp đồng và quy tắc đã giao kết. Một hợp đồng mới hơn xuất hiện trên website không tự thay điều khoản của hợp đồng đang xử lý.

### 2.3. Hồ sơ quy tắc tối thiểu

Trước khi tính, một dòng quyền lợi cần khóa được các thông tin sau:

```text
Mã hợp đồng và người được bảo hiểm
Mã quyền lợi / phạm vi bảo vệ
Phiên bản quy tắc và xác nhận thay đổi có liên quan
Ngày hoặc sự kiện dùng để chọn số tiền bảo hiểm
Định nghĩa tai nạn và điều kiện liên hệ với tử vong
Nhóm tăng mức và bằng chứng cần có
Quan hệ với các quyền lợi khác: cộng / chọn một / bao gồm sẵn
Giới hạn và các khoản chi trước phải điều chỉnh
Người có quyền nhận và căn cứ xác định
Quy tắc thanh toán từng phần và xem xét lại
```

Nếu chưa biết “300%” là toàn bộ mức hay khoản bổ sung, chưa được ghi một số tạm tính vào trường mang tên “được duyệt”. Có thể lưu kịch bản tính để phục vụ xử lý, nhưng phải gắn điều kiện chưa được xác nhận và không phát lệnh chi từ kịch bản đó.

## 3. Tách người mua, người được bảo hiểm và người hưởng

Bảo vệ tai nạn gắn với **người được bảo hiểm của quyền lợi đó**. Người này có thể không phải bên mua và cũng không trùng người được bảo hiểm chính của một sản phẩm khác trong cùng bộ hợp đồng. Việc một người đóng phí hoặc xuất hiện trong quan hệ gia đình không đủ để biến họ thành đối tượng của quyền lợi tai nạn đang xét.

| Vai trò | Câu hỏi phải làm rõ | Ranh giới kiểm soát |
|---|---|---|
| Bên mua | Ai giao kết, thực hiện quyền hợp đồng và đề nghị thay đổi? | Không tự trở thành người nhận tử vong |
| Người được bảo hiểm | Tai nạn và tử vong của ai làm phát sinh yêu cầu? | Phải khớp đúng dòng quyền lợi, không chỉ mã gia đình |
| Người thụ hưởng | Ai có quyền hưởng theo chỉ định hoặc căn cứ áp dụng? | Xem phạm vi, tỷ lệ, thứ tự và lịch sử hiệu lực |
| Người nộp hồ sơ | Ai chuyển tài liệu và nhận yêu cầu bổ sung? | Nộp hồ sơ không đồng nghĩa được hưởng toàn bộ |
| Người đại diện / nhận thay | Ai được thực hiện hành động thay, bằng căn cứ nào? | Quyền đại diện không làm thay đổi chủ thể được hưởng |
| Đơn vị xác minh | Ai xác nhận y khoa, vận tải hoặc hoàn cảnh? | Kết luận phải nằm trong thẩm quyền và phạm vi của nguồn |

Một người nộp có thể đủ quyền bổ sung tài liệu về tai nạn nhưng không được xem toàn bộ thông tin định danh hoặc nhận tiền của những người thụ hưởng khác. Đặc tả cần nêu ai được nhìn trạng thái tổng, ai được nhìn số tiền của từng phần và ai được đổi phương thức nhận. Không gửi danh sách tài khoản ngân hàng của mọi người hưởng trong một thư thông báo chung.

Khi tỷ lệ thụ hưởng được thay đổi trước hoặc sau tai nạn, BA phải hỏi mốc nào quyết định quyền nhận của quyền lợi tử vong tương ứng. Không tự dùng ngày tai nạn cho tất cả các chỉ định, cũng không dùng danh sách hiện tại nếu nó không có hiệu lực tại mốc cần xét. Bộ phận có thẩm quyền phải chốt căn cứ; hệ thống giữ cả lịch sử chỉ định và bằng chứng quyết định.

## 4. Nguyên nhân khác hoàn cảnh, bằng chứng khác kết luận

### 4.1. Cấu trúc ba lớp chứng minh

Để tránh “có giấy tử vong là đủ” hoặc “có vé là được tăng mức”, nên tách ba lớp:

1. **Hậu quả:** đúng người đã tử vong, ngày và nơi ghi nhận, tài liệu nhận diện liên quan.
2. **Quan hệ nguyên nhân:** sự kiện tai nạn nào, diễn biến liên quan và kết luận chuyên môn về quan hệ với tử vong theo định nghĩa áp dụng.
3. **Điều kiện tăng mức:** tư cách hành khách, loại dịch vụ vận chuyển, hoàn cảnh công việc hoặc điều kiện cụ thể khác mà sản phẩm thực sự bảo vệ.

Ba lớp có thể dùng chung một số tài liệu nhưng không thay thế nhau. Hồ sơ y tế có thể giúp nối tai nạn với hậu quả; nó không nhất thiết xác nhận phương tiện hoạt động tuyến cố định. Một xác nhận có vé hợp lệ không thay kết luận về nguyên nhân tử vong. Số hồ sơ điều tra không phải tự thân kết luận mọi điều kiện đã đạt.

### 4.2. Ma trận bằng chứng theo câu hỏi

| Vấn đề cần quyết định | Bằng chứng có thể liên quan | Cần kiểm tra thêm | Điều không được tự suy |
|---|---|---|---|
| Đúng người | Giấy tờ hộ tịch, định danh, dữ liệu hợp đồng | Chênh lệch tên, số giấy tờ cũ/mới, ngày sinh | Khác số giấy tờ luôn là người khác |
| Tai nạn nào | Tường trình, biên bản, hồ sơ cơ quan có thẩm quyền | Mã sự kiện, thời gian, địa điểm, người liên quan | Một người nộp lại thành một tai nạn mới |
| Tai nạn dẫn đến tử vong | Hồ sơ điều trị, kết luận nguyên nhân, xác nhận chuyên môn phù hợp | Chuỗi diễn biến và điểm chưa thống nhất | Tử vong sau tai nạn luôn là do tai nạn |
| Đúng loại phương tiện | Dữ liệu dịch vụ, tuyến, giấy phép, xác nhận đơn vị vận tải | Định nghĩa sản phẩm và ngày dịch vụ | Mọi xe có thu tiền đều là phương tiện công cộng |
| Đúng tư cách hành khách | Vé, danh sách khách, xác nhận sử dụng dịch vụ | Khớp người, chuyến và thời điểm sự kiện | Mua vé nhưng không đi vẫn thỏa tư cách |
| Đúng phiên bản bảo vệ | Trang hợp đồng, phụ lục, quyết định khôi phục, lịch sử phí | Mốc có hiệu lực từng phần | Bản phát hành sau luôn áp cho sự kiện trước |
| Đúng người nhận | Chỉ định, văn bản đại diện, căn cứ pháp lý liên quan | Phạm vi và hiệu lực của từng quyền | Người đứng tên tài khoản được quyền nhận |

Danh mục trên là thiết kế câu hỏi, không phải danh sách bắt buộc phải thu toàn bộ cho mọi hồ sơ. Nếu bằng chứng hiện có đã trả lời đủ câu hỏi, không yêu cầu thêm chỉ vì mẫu chuẩn có ô tương ứng. Ngược lại, nếu thiếu chính một điều kiện quyết định mức tăng, phải nêu rõ điều kiện đó và loại thông tin có thể làm rõ, thay vì gửi yêu cầu “bổ sung đầy đủ hồ sơ” không có mục tiêu.

### 4.3. Không dùng một cờ “đã đủ chứng từ” cho mọi kết luận

Một bản đánh giá có thể ghi:

| Thành phần | Kết luận | Lý do | Việc tiếp theo |
|---|---|---|---|
| Tử vong chính | Đủ điều kiện theo phạm vi đã xác nhận | Bằng chứng tử vong và hiệu lực đã rõ | Chuyển duyệt đúng quyền nhận |
| Tai nạn thông thường | Đủ căn cứ | Quan hệ tai nạn–tử vong đã được chốt | Tính mức tối thiểu được xác nhận theo ca |
| Nhánh phương tiện công cộng | Chưa đủ căn cứ | Thiếu xác nhận chuyến và tư cách hành khách | Xác minh có mục tiêu |
| Nhánh chuyến bay | Không thuộc dữ kiện đang xét | Sự kiện không phải chuyến bay | Không đưa vào phép chọn mức |

“Chưa đủ căn cứ” không phải “đã bị loại trừ”. “Không thuộc nhánh chuyến bay” cũng không phải “không phải tai nạn”. Trạng thái phải bám vào câu hỏi cụ thể và phạm vi tiền bị ảnh hưởng.

Nếu có mâu thuẫn nguyên nhân giữa hai nguồn, hệ thống phải lưu cả hai, nguồn gốc và người giải quyết mâu thuẫn. Không được chọn tài liệu cho ra mức thấp nhất rồi xóa tài liệu còn lại; cũng không được gộp các nhận định chưa thống nhất thành câu khẳng định chắc chắn.

## 5. Thời gian và phiên bản: không có một ngày sự kiện cho mọi việc

### 5.1. Tám mốc nên giữ riêng

| Mốc | Công dụng | Nhầm lẫn cần tránh |
|---|---|---|
| Ngày tai nạn | Xét sự kiện gốc, hoàn cảnh, một số điều kiện bảo vệ | Lấy ngày nhập hồ sơ thay thế |
| Ngày tử vong | Xét hậu quả, quan hệ thời gian, quyền lợi tử vong | Luôn dùng ngày tai nạn cho dòng tử vong chính |
| Ngày phát sinh / áp dụng phiên bản | Xét số tiền và điều kiện theo đúng quy tắc | Lấy ngày in phụ lục làm ngày áp dụng |
| Ngày kết luận chuyên môn | Biết khi nào có đủ căn cứ về nguyên nhân | Cho rằng nguyên nhân chỉ phát sinh từ ngày kết luận |
| Ngày thông báo / nộp yêu cầu | Vận hành tiếp nhận và kiểm tra thời hạn | Dùng làm ngày phát sinh quyền lợi |
| Ngày nhận bằng chứng bổ sung | Theo dõi thông tin mới và hạn xử lý liên quan | Tạo quyền lợi mới chỉ vì tài liệu đến sau |
| Ngày phê duyệt / điều chỉnh | Chốt phiên bản kết quả và số được cam kết | Đồng nhất với ngày người hưởng nhận tiền |
| Ngày thanh toán được đối soát | Xác nhận phần nghĩa vụ đã hoàn thành bằng tiền | Coi lệnh gửi đi là đã trả xong |

Ngày tai nạn, ngày tử vong và ngày bắt đầu hiệu lực có thể ở hai năm hợp đồng khác nhau. Cần đọc điều kiện của từng dòng: có sản phẩm ràng buộc sự kiện tai nạn trong thời hạn và hậu quả trong một khoảng xác định; điều kiện hiệu lực tại lúc tử vong, tuổi hoặc số tiền tham chiếu có thể được quy định riêng. Không giải bài thật bằng cách chọn một mốc quen thuộc rồi áp cho tất cả.

**Đối chiếu thực:** Với kế hoạch giảm dần, Điều 1.1 SUN–Vững Bước chọn số tiền tại năm hợp đồng có tử vong, không mặc định năm tai nạn. [Sun Life, Điều 1.1](https://www.sunlife.com.vn/content/dam/sunlife/regional/vietnam/documents/quy-tac-va-dieu-khoan-sun-vung-buoc-22042026.pdf#page=2).

### 5.2. Cách đếm phải là một phần của quy tắc

Nếu mô hình giả lập nói “không quá 90 ngày”, phải nêu ngày tai nạn có được tính là ngày 1, dùng ngày lịch hay số giờ, ngày kết thúc có được tính và nguồn múi giờ nào được dùng. Nếu điều khoản chưa rõ, đây là câu hỏi cần được làm rõ bởi người có thẩm quyền; không giấu một quyết định diễn giải trong công thức.

Bộ kiểm thử nên chứa trường hợp đúng biên, ngay trước biên và ngay sau biên. Chỉ kiểm tra một ca cách xa mốc sẽ không phát hiện lỗi tính ngày. Đối với chứng từ khác múi giờ, lưu cả thời gian gốc và thời gian chuẩn hóa cùng quy tắc chuyển đổi; không để việc đổi ngày tùy tiện tạo hoặc xóa điều kiện tăng mức.

### 5.3. Một yêu cầu có thể dùng nhiều phiên bản theo phạm vi

Ví dụ độc lập: tai nạn xảy ra ngày 20/09, phụ lục tăng số tiền có hiệu lực từ 01/10, tử vong ngày 05/10. Nếu quyền lợi tai nạn khóa số tiền theo ngày tai nạn thì phần tăng sau đó không tự áp cho tai nạn cũ. Nếu một quyền lợi tử vong chính có quy tắc khác, chẳng hạn chọn số tiền có hiệu lực tại ngày tử vong, phải đánh giá riêng theo quy tắc đó.

Không ghi một trường “phiên bản hợp đồng của hồ sơ” rồi buộc mọi dòng kế thừa nó. Nên có ảnh chụp căn cứ theo từng dòng: phạm vi, mốc tham chiếu, bản điều khoản, phụ lục liên quan, dữ liệu số tiền và lý do chọn. Khi mở lại hồ sơ, người xử lý phải tái lập được vì sao dòng A dùng phiên bản cũ còn dòng B dùng phiên bản mới.

## 6. Ma trận tăng mức: chọn, cộng và giới hạn theo đúng thứ tự

### 6.1. Một hàng cho một nhánh đủ điều kiện

Một ma trận xử lý cần có ít nhất các cột:

| Nhánh | Điều kiện vào | Mốc tham chiếu | Tỷ lệ và cơ sở | Quan hệ với nhánh khác | Kết quả thiếu căn cứ |
|---|---|---|---|---|---|
| Tai nạn thông thường | Định nghĩa tai nạn và hậu quả đạt | Theo quyền lợi | Tỷ lệ × số tiền đúng phiên bản | Có thể là nhánh dự phòng | Xác minh nguyên nhân |
| Hoàn cảnh đặc biệt A | Điều kiện bổ sung được chứng minh | Theo định nghĩa hoàn cảnh | Tỷ lệ riêng | Chọn cao nhất trong nhóm hoặc theo điều khoản | Giữ chưa kết luận nhánh A |
| Hoàn cảnh đặc biệt B | Điều kiện B được chứng minh | Theo định nghĩa B | Tỷ lệ riêng | Có thể loại trừ A hoặc độc lập | Không tự cộng A và B |
| Tử vong chính | Điều kiện riêng của quyền lợi chính | Theo dòng chính | Công thức riêng | Chỉ cộng với tai nạn nếu cho phép | Không lấy kết quả tai nạn thay thế |

Các nhãn A/B không nên được lưu thay cho định nghĩa thực. Hồ sơ quy tắc phải chỉ ra đầy đủ dấu hiệu quyết định và câu chữ nguồn. Một lựa chọn “giao thông” trên giao diện chỉ là mô tả ban đầu, chưa phải mã nhánh tăng mức đã được xác nhận.

### 6.2. Công thức khung cho một nhóm chọn cao nhất

Giả sử điều khoản của nhóm X thực sự quy định chỉ dùng tỷ lệ cao nhất và giới hạn C áp sau khi tính:

```text
Tập nhánh đủ căn cứ = các nhánh đã đạt mọi điều kiện áp dụng
Tỷ lệ chọn = lớn nhất trong tập nhánh đủ căn cứ
Quyền lợi tính trước điều chỉnh = Tỷ lệ chọn × Cơ sở tính đúng phiên bản
Quyền lợi sau giới hạn = min(Quyền lợi tính trước điều chỉnh, C)
```

Đây chưa phải số chuyển khoản. Còn phải xác định khoản đã trả nào được tính vào cùng nhóm, khoản nào đã nằm trong công thức, nợ nào thực sự đủ căn cứ đối trừ và nghĩa vụ nào đã được cam kết. Không có một thứ tự “trừ hết mọi khoản” dùng chung cho các sản phẩm.

Nếu không có nhánh nào đủ căn cứ vì còn thiếu thông tin, kết quả không nên là số 0 mang nghĩa từ chối cuối. Đặc tả cần phân biệt `CHƯA_TÍNH_ĐƯỢC`, `KHÔNG_THUỘC_PHẠM_VI` và `ĐẠT_ĐIỀU_KIỆN_VỚI_MỨC_0_SAU_ĐIỀU_CHỈNH`. Ba kết quả này dẫn tới hành động và thông báo khác nhau.

### 6.3. Trần không phải quyền được dùng toàn bộ

Một nhóm có trần 1,2 tỷ nhưng quyền lợi theo nhánh đã xác nhận chỉ là 400 triệu thì không được trả 1,2 tỷ. Sau khi đã dùng 400 triệu, trần còn 800 triệu chỉ là **khả năng tối đa chưa sử dụng của giới hạn**, không chứng minh khách có thêm quyền lợi 800 triệu.

Cần tách ba số:

1. **Trần theo điều khoản:** biên tối đa cho phạm vi xác định.
2. **Mức đủ điều kiện theo dữ kiện hiện tại:** số được tính từ nhánh và các điều kiện đã chốt.
3. **Số còn được cam kết hoặc phải thanh toán:** mức đủ điều kiện trừ các khoản đã dùng đúng phạm vi, tùy trạng thái.

Trường “số dư quyền lợi” không có định nghĩa sẽ làm lẫn cả ba. Báo cáo có thể cần hiển thị chúng cạnh nhau, nhưng mỗi số phải có tên và công thức riêng.

## 7. Khoản đã trả, khoản được duyệt và khoản còn phải chi

### 7.1. Cùng một tai nạn, không nhất thiết cùng một yêu cầu

Một người có thể đã nhận quyền lợi thương tật trước khi tử vong; sau đó có một yêu cầu tử vong chính, một yêu cầu tai nạn bổ sung và tài liệu làm rõ mức tăng. Việc các khoản có mã hồ sơ khác nhau không chứng minh chúng dùng các giới hạn khác nhau.

Ngược lại, trùng người và trùng hợp đồng không có nghĩa mọi khoản đều phải trừ lẫn nhau. Phải xác định **nhóm tương tác quyền lợi**: những dòng nào làm giảm mức tử vong tai nạn, những dòng nào độc lập và những dòng nào chỉ là tiền trả trước trong cùng nghĩa vụ.

| Loại khoản | Cần hỏi | Cách xử lý có kiểm soát |
|---|---|---|
| Thương tật đã trả trước | Có được tính vào nhóm tai nạn đang xét không? | Trừ đúng một lần nếu điều khoản yêu cầu |
| Khoản trả trước cho tử vong | Đã là phần thực hiện nghĩa vụ nào? | Không coi là quyền lợi mới khi quyết toán |
| Tai nạn mức thông thường đã trả | Bằng chứng mới chỉ nâng nhóm hay tạo quyền độc lập? | Tính lại lũy kế rồi lấy phần tăng đủ điều kiện |
| Quyền lợi tử vong chính | Có nằm trong tổng bảng tai nạn không? | Chỉ cộng khi cấu trúc cho phép |
| Chi phí y tế đã trả | Hoàn trả chi phí hay khoản thuộc nhóm giảm trừ? | Không tự trừ khỏi tai nạn cố định |
| Tiền đã gửi nhưng chưa rõ kết quả | Đã hoàn thành nghĩa vụ chưa? | Giữ quyền thực hiện, tra soát trước khi thay thế |

### 7.2. Tính phần bổ sung từ mức lũy kế

Với mô hình giả lập dùng quyền lợi tai nạn tổng theo nhánh và các khoản chi trước cùng tính vào nhóm:

```text
Mức lũy kế đủ điều kiện mới
  = min(Tỷ lệ mới × Cơ sở tính, Trần nhóm)

Phần tăng cần quyết định
  = Mức lũy kế đủ điều kiện mới
    − Khoản trước đây đã được dùng hợp lệ trong cùng nhóm
    − Khoản mới đã cam kết nhưng chưa nằm trong số trên
```

Phải định nghĩa tập khoản ở hai dòng trừ **không giao nhau**. Nếu số “đã dùng” đã gồm khoản cam kết thì không trừ cam kết thêm lần nữa. Khi chuyển một khoản giữ chỗ sang khoản đã duyệt, đó là chuyển trạng thái trên cùng quyền sử dụng, không phải một lần sử dụng mới.

Kết quả âm không được ép về 0 rồi bỏ qua. Nó có thể phản ánh quyết định mới thấp hơn, khoản trả sai, nhóm tương tác gán nhầm hoặc dữ liệu được đếm hai lần. Cần mở tuyến đối chiếu và quyết định điều chỉnh riêng; không tự phát lệnh thu hồi hoặc trừ sang phần của người hưởng khác.

### 7.3. Phân biệt quyền được hưởng với tiền đã nhận

Một khoản bổ sung được duyệt 400 triệu, trong đó 240 triệu đã chuyển thành công và 160 triệu chưa rõ kết quả, vẫn còn nghĩa vụ cần theo dõi. Không được nói “đã chi 400 triệu” chỉ vì đã gửi hai lệnh; cũng không được gửi lại 160 triệu ngay khi mất phản hồi.

Sổ quyền lợi trả lời **được hưởng và đã cam kết bao nhiêu**. Sổ thanh toán trả lời **đã hoàn thành bằng tiền bao nhiêu**. Hai sổ phải liên kết nhưng không cùng ý nghĩa. Tiền bị hoàn về không tự tạo thêm quyền lợi; nó mở lại phần nghĩa vụ tiền tương ứng sau khi xác minh và xử lý đúng căn cứ.

## 8. Luồng nghiệp vụ có điểm chặn

Sơ đồ dưới đây là mô hình xử lý của bài học, không phải quy trình bắt buộc của một doanh nghiệp cụ thể. Tuyến tử vong chính có thể được đánh giá độc lập; việc thanh toán phần không tranh chấp phải có quy tắc và phê duyệt phù hợp, không được tự suy từ sơ đồ.

```mermaid
flowchart TD
    A["Tiếp nhận yêu cầu và định danh sự kiện"] --> B{"Đúng người và đúng phạm vi hợp đồng?"}
    B -- "Chưa đủ" --> C["Xác minh có mục tiêu, giao người và lịch xem lại"]
    C --> B
    B -- "Có" --> D["Khóa căn cứ theo từng quyền lợi và mốc tham chiếu"]
    D --> E{"Tử vong và quan hệ tai nạn đã đủ căn cứ?"}
    E -- "Chưa" --> F["Làm rõ bằng chứng nguyên nhân, không kết luận nhánh tăng"]
    F --> E
    E -- "Không đạt" --> G["Kết luận có lý do cho phần tai nạn, đánh giá phần độc lập"]
    E -- "Đạt" --> H["Kiểm tra hoàn cảnh và từng nhánh tăng mức"]
    H --> I{"Còn thiếu căn cứ cho nhánh đặc biệt?"}
    I -- "Có" --> J["Giữ phần chưa kết luận, xử lý phần đã rõ nếu được phép"]
    J --> H
    I -- "Không" --> K["Chọn hoặc cộng đúng nhóm, áp giới hạn đúng thứ tự"]
    K --> L["Đối chiếu khoản đã dùng, hồ sơ trùng và cam kết đang mở"]
    L --> M{"Kết quả và quyền nhận đủ điều kiện chốt?"}
    M -- "Thiếu quyền nhận" --> N["Xác minh người hưởng hoặc đại diện trong phạm vi bị ảnh hưởng"]
    N --> M
    M -- "Lệch số hoặc trùng" --> O["Đối chiếu đúng nhóm và phiên bản quyết định"]
    O --> L
    M -- "Có" --> P["Phê duyệt phần tăng và giữ quyền thực hiện đúng một lần"]
    P --> Q["Thực hiện lệnh chi theo từng người hưởng"]
    Q --> R{"Kết quả tiền đã được xác minh cuối?"}
    R -- "Chưa rõ" --> S["Tra soát, không cấp lệnh thay thế khi còn nguy cơ trả trùng"]
    S --> R
    R -- "Thất bại cuối" --> T["Duyệt lại cách nhận và chỉ thay thế phần còn thiếu"]
    T --> Q
    R -- "Thành công" --> U["Đối chiếu hai sổ, thông báo và bàn giao việc còn mở"]
    G --> U
```

Nhánh J quay lại H chỉ khi có bằng chứng hoặc quyết định mới liên quan đến hoàn cảnh tăng mức. Không cần làm lại định danh, chi trả phần đã rõ hoặc toàn bộ đánh giá nguyên nhân nếu những căn cứ đó không bị thay đổi. Nếu thông tin mới làm nghi ngờ kết luận nguyên nhân trước đó, phải có tuyến mở lại đúng phạm vi và thẩm quyền, lưu phiên bản cũ thay vì lặng lẽ sửa.

Kết thúc một nhánh không có nghĩa hồ sơ đã đóng toàn bộ. Có thể kết luận phần tai nạn không đủ điều kiện nhưng tử vong chính còn chờ người nhận; hoặc tiền của một người hưởng đã xong trong khi phần của người khác đang tra soát. Trạng thái tổng phải phản ánh những phần chưa xong và người đang chịu trách nhiệm.

## 9. Ví dụ hoàn chỉnh: nâng nhóm nguyên nhân sau khi đã trả mức thông thường

### 9.1. Bộ quy tắc giả lập và phạm vi tính

Ca **TN-903** hoàn toàn giả lập, không tái hiện sản phẩm của Manulife hoặc Sun Life. Số tiền trong các bảng ca tính bằng **triệu đồng**, trừ khi nói khác. Những điều kiện dưới đây là dữ kiện bắt buộc của bài toán:

| Thành phần | Quy tắc giả lập đã được chấp thuận cho ca |
|---|---|
| Hợp đồng | `HD-TN903`, bên mua là bà Hà, người được bảo hiểm là ông Minh |
| Tử vong chính `MAIN` | Trả cố định 1.000; mốc chọn số tiền và chỉ định là ngày tử vong; không bị ảnh hưởng bởi mức đã trả của nhóm tai nạn |
| Tai nạn `ACC` | Là khoản thêm ngoài MAIN; số tiền cơ sở B chọn tại ngày tai nạn |
| Phiên bản ACC-26.1 | Có hiệu lực từ 01/01/2026 đến trước 01/10/2026; B = 400 |
| Phiên bản ACC-26.2 | Có hiệu lực từ 01/10/2026; B = 600 cho tai nạn từ mốc này, không hồi tố |
| Hiệu lực cần kiểm tra | Trong ca, MAIN và ACC liên quan đều bảo vệ hợp lệ tại các mốc bắt buộc; việc tử vong làm kết thúc bảo vệ tương lai không xóa nghĩa vụ đã phát sinh |
| Quan hệ thời gian | Tử vong do hậu quả tai nạn trong không quá 90 ngày; dùng chênh lệch ngày lịch, ngày tai nạn là mốc 0 |
| Nhánh thông thường | 100% B |
| Nhánh hành khách công cộng | 200% B, khi đủ bằng chứng người được bảo hiểm thực sự là hành khách có vé của dịch vụ vận tải hành khách hợp pháp theo tuyến/lịch cố định |
| Nhánh chuyến bay | 300% B khi đủ điều kiện của chuyến bay thương mại trong quy tắc giả lập |
| Tương tác nhánh | Chỉ chọn một tỷ lệ cao nhất trong ACC; không cộng 100% + 200% hoặc cộng tiếp nhánh chuyến bay |
| Giới hạn nhóm ACC | Tổng sử dụng cho cùng sự kiện, gồm thương tật đã trả và tử vong tai nạn, không quá 1.200 |
| Khoản trả trước | Thương tật 40 đã trả hợp lệ cho ông Minh từ chính sự kiện này; tính vào ACC một lần, không trừ MAIN |
| Người hưởng tử vong | Bà Hà 60%, bà Lan 40%; hồ sơ quyền nhận của cả hai đã xác minh và không thay đổi trong ca |
| Đối trừ khác | Không có nợ hoặc khoản khấu trừ khác trong ca |
| Phần chưa tranh chấp | Quy trình giả lập cho phép phê duyệt và trả MAIN cùng phần tai nạn thông thường đã đủ căn cứ; phần tăng chưa rõ để mở, không yêu cầu ký từ bỏ quyền yêu cầu bổ sung |

Bộ quy tắc còn xác nhận mọi điều kiện khác và kiểm tra loại trừ liên quan đã được bộ phận có thẩm quyền xử lý trước khi chốt số ở ca chính. Không dùng dòng này để bỏ qua bước kiểm tra trong một hồ sơ thật.

### 9.2. Dòng thời gian và ảnh chụp căn cứ

| Mốc | Dữ kiện | Ý nghĩa nghiệp vụ |
|---|---|---|
| 20/09/2026 | Ông Minh gặp tai nạn khi đang đi xe; sự kiện mang mã `EV-903` | Khóa B của ACC theo phiên bản 26.1, bằng 400 |
| 27/09/2026 | Khoản thương tật 40 từ EV-903 được đối soát đã chi | Nhóm ACC đã sử dụng 40; đây không phải tiền tử vong đã trả cho người hưởng |
| 01/10/2026 | ACC-26.2 bắt đầu áp dụng cho tai nạn mới | Không nâng B của EV-903 lên 600 |
| 05/10/2026 | Ông Minh tử vong; kết luận chuyên môn nối hậu quả với EV-903 | Chênh lệch 15 ngày, trong cửa sổ 90 ngày giả lập |
| 08/10/2026 | Hồ sơ tử vong được tiếp nhận | Không dùng ngày này để chọn B hoặc khởi tạo một tai nạn mới |
| 15/10/2026 | MAIN và tai nạn thông thường đủ căn cứ; tư cách công cộng còn thiếu xác nhận | Phê duyệt phần đã rõ theo đúng quy trình giả lập |
| 22/10/2026 | Toàn bộ 1.360 của đợt đầu đã trả thành công | Sổ tiền và sổ quyền lợi đối chiếu được |
| 02/11/2026 | Nhận xác nhận chuyến, danh sách khách và vé khớp ông Minh | Bằng chứng bổ sung làm rõ điều kiện 200%, không đổi ngày tai nạn |
| 05/11/2026 | Người có thẩm quyền chốt nhánh công cộng và duyệt phần tăng | Tạo phiên bản quyết định mới liên kết đợt đầu |

Trong ca chính, chứng từ mới chứng minh đủ cả dịch vụ vận tải và tư cách của ông Minh trên chuyến liên quan. Nó không chỉ là một ảnh chụp vé đặt trước. Nhánh chuyến bay không thuộc dữ kiện nên không nằm trong tập chọn tỷ lệ.

### 9.3. Tính đợt đầu và phần tăng sau xác minh

**Đợt đầu:** mức tai nạn thông thường được xác nhận là 100% × 400 = 400. Khoản thương tật 40 đã sử dụng cùng nhóm, nên phần tử vong tai nạn còn phải thực hiện lúc đó là 360. MAIN được đánh giá độc lập là 1.000.

| Dòng tính đợt đầu | Số tiền | Cách hiểu |
|---|---:|---|
| MAIN đủ điều kiện | 1.000 | Không trừ thương tật 40 |
| ACC theo nhánh thông thường | 400 | Mức lũy kế nhóm được xác nhận lúc đó |
| Thương tật cùng nhóm đã trả | 40 | Trừ một lần khỏi ACC |
| Tử vong ACC cần trả đợt đầu | 360 | 400 − 40 |
| Tổng tiền tử vong cần trả đợt đầu | **1.360** | 1.000 + 360 |
| Bà Hà 60% | 816 | 600 từ MAIN và 216 từ ACC |
| Bà Lan 40% | 544 | 400 từ MAIN và 144 từ ACC |

**Sau chứng từ bổ sung:** nhánh được xác nhận đổi thành 200%, nhưng cơ sở vẫn B = 400. Không dùng B = 600 của phiên bản hiện tại, không cộng thêm 100% vào 200%, không trả lại cả mức 800 như một yêu cầu mới độc lập.

```text
ACC lũy kế sau xác minh = min(200% × 400, 1.200) = 800
Đã sử dụng cùng nhóm = thương tật 40 + tử vong ACC đợt đầu 360 = 400
Phần tăng cần duyệt = 800 − 400 = 400
Bà Hà được thêm = 400 × 60% = 240
Bà Lan được thêm = 400 × 40% = 160
```

| Đối chiếu cuối quyền lợi | MAIN | ACC | Tổng |
|---|---:|---:|---:|
| Thương tật đã trả trước tử vong | 0 | 40 | 40 |
| Tử vong đã trả đợt đầu | 1.000 | 360 | 1.360 |
| Tử vong được duyệt bổ sung | 0 | 400 | 400 |
| Tổng sử dụng sau quyết định mới | **1.000** | **800** | **1.800** |

Tổng tiền của **các quyền lợi tử vong** là 1.760; cộng khoản thương tật trước đó 40 mới bằng 1.800. Không chia lại khoản thương tật 40 cho hai người hưởng tử vong trong ca này. Cũng không gọi 1.800 là tiền tử vong còn phải chuyển, vì 1.360 đã được thực hiện ở đợt đầu và 40 đã trả cho ông Minh trước đó.

Trần ACC còn 400 sau tổng sử dụng 800 không làm phát sinh thêm quyền được nhận. Tại mức 200% đã chốt, nhóm ACC của EV-903 đã được quyết định đủ 800. Số 400 “còn trần” khác số 400 “phần tử vong bổ sung phải thanh toán”; sự trùng giá trị trong ca chỉ là ngẫu nhiên.

### 9.4. Thanh toán bổ sung và xử lý một lệnh chưa rõ kết quả

Hai khoản bổ sung được cam kết đúng một lần. Giả sử lệnh của bà Hà thành công nhưng lệnh của bà Lan mất phản hồi:

| Trạng thái đợt bổ sung | Đã duyệt bổ sung | Đã trả thành công | Phần chưa hoàn thành | Trong đó chưa rõ kết quả |
|---|---:|---:|---:|---:|
| Sau phê duyệt, chưa gửi | 400 | 0 | 400 | 0 |
| Hà nhận 240, Lan chưa rõ 160 | 400 | 240 | 160 | 160 |
| Lan xác nhận thất bại cuối; chưa thay thế | 400 | 240 | 160 | 0 |
| Thay thế đúng phần 160 và đối soát thành công | 400 | 400 | 0 | 0 |

Bản tin chấp nhận gửi lệnh không đủ để chuyển dòng 160 sang “đã nhận”. Trong thời gian chưa rõ, quyền thực hiện 160 vẫn bị giữ cho lệnh đang tra soát; một nhân viên khác không được tạo lệnh thứ hai dùng lại phần đó. Sau khi xác minh thất bại cuối và có phê duyệt phù hợp, chỉ thay thế khoản còn thiếu của bà Lan, không trả lại cả 400 cho hai người.

Nếu phản hồi thành công của lệnh cũ đến sau khi đã có báo thất bại, phải dừng và đối chiếu mâu thuẫn trước khi tiếp tục. Không thể coi mọi bản tin mới hơn là đúng hơn nếu nguồn hoặc trạng thái cuối không thống nhất.

### 9.5. Ba quyết định thiết kế và lý do

1. **Định danh một sự kiện, nhiều dòng quyền lợi và nhiều phiên bản quyết định.** Cách này giữ EV-903 là một sự kiện xuyên suốt, nhưng MAIN, ACC và các lệnh tiền vẫn có phạm vi riêng. Nếu mỗi chứng từ bổ sung sinh một sự kiện mới, hệ thống dễ cho dùng lại trần và trả lại 800.
2. **Khóa cơ sở tính theo đúng mốc của từng dòng, không theo màn hình hiện tại.** ACC dùng B = 400 của ngày tai nạn; MAIN có căn cứ riêng tại ngày tử vong. Nhờ vậy phụ lục từ 01/10 không vô tình tăng quyền lợi cho tai nạn 20/09, đồng thời không làm mất khả năng xử lý một quyền lợi có mốc khác.
3. **Điều chỉnh lũy kế và liên kết riêng với thanh toán.** Quyết định mới nâng ACC từ 400 lên 800, chỉ phát sinh phần tăng 400. Sổ tiền theo dõi 240 đã thành công và 160 chưa xong mà không làm tăng quyền lợi gộp hoặc mở lại khoản 40 đã sử dụng trước đó.

### 9.6. Ba ngoại lệ độc lập, không cộng vào kết quả ca chính

**Ngoại lệ A — Có vé nhưng dịch vụ không thuộc định nghĩa công cộng của ca.** Thay đúng một dữ kiện: xác minh cho thấy đây là xe thuê riêng, không phải dịch vụ tuyến/lịch cố định theo bộ quy tắc giả lập. Quan hệ tai nạn–tử vong vẫn được chấp nhận. ACC giữ mức 400, thương tật 40 và tử vong đã trả 360 đã dùng đủ mức đó; không có phần tăng 400. MAIN 1.000 không bị từ chối chỉ vì không đạt nhánh công cộng.

**Ngoại lệ B — Hậu quả xảy ra sau cửa sổ tai nạn của ca.** Đây là nhánh thay thế được đánh giá trước khi trả tử vong: tử vong ở ngày 91 sau tai nạn theo cách đếm của bộ quy tắc. Điều kiện 90 ngày của ACC không đạt, nên không tự tính 200% dù dịch vụ công cộng đã rõ. MAIN phải được đánh giá theo điều kiện riêng, không dùng kết quả ACC để từ chối toàn bộ. Khoản thương tật 40 đã trả hợp lệ có căn cứ độc lập được bộ quy tắc ca xác nhận; việc không đạt điều kiện tử vong ACC không tự làm nó thành khoản thu hồi.

**Ngoại lệ C — Quyền lợi chính có phụ lục riêng.** Giữ tai nạn 20/09 và tử vong 05/10, nhưng giả sử MAIN được tăng hợp lệ lên 1.200 từ 01/10 theo quy tắc chọn số tiền tại ngày tử vong; phụ lục này không phải thay đổi ACC. Khi mọi điều kiện MAIN đạt, MAIN dùng 1.200; ACC vẫn B = 400 và mức lũy kế 800, trừ các khoản cùng nhóm đúng một lần. Không dùng quy tắc “luôn lấy bản cũ” để tước phần MAIN hợp lệ, cũng không dùng MAIN mới để nâng B của ACC.

## 10. Chứng từ bổ sung, hồ sơ trùng và nhiều nơi cùng dùng một giới hạn

### 10.1. Bổ sung không phải một quyền lợi hoàn toàn mới

Một tài liệu mới có thể thay đổi:

- Mức độ chắc chắn về một điều kiện đã được nêu từ trước.
- Nhánh nguyên nhân được chấp nhận.
- Số tiền đủ điều kiện, nhưng không đổi sự kiện gốc.
- Người có quyền nhận trong phạm vi được xem xét lại theo căn cứ hợp lệ.
- Hoặc không thay đổi kết quả nào vì tài liệu chỉ là bản sao đã có.

Đặc tả cần buộc người xử lý nêu **tài liệu mới làm đổi kết luận nào**. Nếu chỉ đổi nhánh từ 100% lên 200%, không tự phát lại MAIN hoặc dùng tỷ lệ nhân vào toàn bộ số đã trả. Nếu tài liệu liên quan đúng một người hưởng, không tự mở lại quyền của mọi người khác nếu không có căn cứ.

Khi bổ sung làm giảm mức từng được chấp nhận, không chạy cùng một luồng “phát lệnh chi chênh lệch”. Cần quyết định về điều chỉnh, thông báo và xử lý tiền riêng theo thẩm quyền. Số âm có ý nghĩa nghiệp vụ, không phải lỗi hiển thị có thể che bằng việc đặt về 0.

### 10.2. Khóa chống trùng theo bản chất

Khóa nghiệp vụ nên nối được ít nhất: người được bảo hiểm, hợp đồng/phạm vi, sự kiện gốc, nhóm quyền lợi và quyết định đang được thực hiện. Không chỉ dùng số hồ sơ mới nhất hoặc số điện thoại người nộp.

| Tình huống | Có phải cùng nghĩa vụ? | Hành động phù hợp |
|---|---|---|
| Bà Hà gửi lại cùng bộ vé qua kênh khác | Có, nếu cùng sự kiện và cùng mục đích | Gắn vào hồ sơ hiện hữu, không sinh phần tăng mới |
| Bà Lan nộp yêu cầu riêng về EV-903 | Có thể cùng nhóm tiền nhưng khác quyền nhận | Liên kết quyền nhận, không cho dùng trần ACC thêm một lần |
| Hồ sơ thương tật cũ cùng EV-903 | Có tương tác trong ca | Đối chiếu khoản 40 đã trả trước khi chốt tử vong ACC |
| Một tai nạn khác của cùng người | Không mặc định cùng sự kiện | Kiểm tra riêng, rồi xét phạm vi giới hạn có dùng chung hay không |
| Bản sao quyết định từ hệ thống cũ | Không phải chi trả mới | Nối mã gốc, đối chiếu đã cam kết/đã chi và trạng thái di chuyển dữ liệu |

Một cờ “đã xử lý” theo tài liệu là chưa đủ. Cùng một tài liệu có thể hợp lệ cho nhiều câu hỏi; hai tài liệu khác nhau có thể chứng minh cùng một quyền đã được trả. Chống trùng phải dựa cả vào kết quả và phạm vi tiền, không chỉ dấu vân tay của tệp.

### 10.3. Điểm chốt đồng thời

Trước phê duyệt phần tăng, phải đọc lại tập khoản đã sử dụng và cam kết có liên quan. Nếu hai người cùng mở ảnh chụp cũ, cả hai đều có thể thấy “còn thêm 400”. Chỉ một quyết định được quyền cam kết phần 400 ấy; quyết định còn lại phải nhận biết phiên bản đã đổi và đánh giá lại.

Có thể mô tả yêu cầu nghiệp vụ mà không chọn một công nghệ cụ thể:

1. Chốt trên đúng phiên bản quyết định và sổ sử dụng.
2. Không cho cùng một phần quyền lợi được cấp cho hai nghĩa vụ mới.
3. Nếu phiên bản đã đổi, giữ bản tính để giải thích nhưng không thực hiện tiền từ bản cũ.
4. Ghi lại lý do bị chặn, quyết định thay thế và người xử lý tiếp.
5. Khi trả lại một hành động do mất kết nối, trước hết tra cứu kết quả đã chốt bằng mã nghiệp vụ cũ.

### 10.4. Không kéo quỹ y tế vào phép nhân tử vong

Trong cùng bộ hợp đồng có thể có bổ trợ y tế dùng hạn mức năm, mức khấu trừ và hồ sơ điều trị riêng. Việc tử vong được xác nhận là tai nạn không tự làm mọi hóa đơn y tế đủ điều kiện; việc ACC tăng từ 400 lên 800 cũng không tăng gấp đôi quỹ y tế năm.

Ví dụ độc lập: bổ trợ y tế Y26 có trần 100 triệu, đã sử dụng hợp lệ 60 triệu và đang giữ 25 triệu cho một hồ sơ đã kiểm tra điều kiện. Một hồ sơ khác đề nghị dùng 30 triệu. Nếu cả hai thực sự cùng dùng trần Y26 và giữ chỗ 25 còn hiệu lực, khả năng chưa cam kết chỉ còn 15 triệu, không phải 40 triệu hay 100 triệu mới sau tử vong.

Một chứng từ bổ sung vào hồ sơ y tế cũ phải được tính trên chi phí đủ điều kiện lũy kế và khấu trừ đã đáp ứng theo đúng quy tắc. Không trừ lại toàn bộ mức khấu trừ ở mỗi lần bổ sung, cũng không dùng số ròng đã chuyển sau đối trừ nợ để đo mức hạn mức y tế đã dùng.

## 11. Ngoại lệ nguyên nhân, phạm vi và quyết định chưa hoàn chỉnh

### 11.1. Nhiều nguyên nhân hoặc bằng chứng chưa thống nhất

BA không kết luận một quan hệ y khoa bằng cách đếm số tài liệu ủng hộ mỗi bên. Cần xác định điều kiện của sản phẩm và câu hỏi còn thiếu: nguyên nhân trực tiếp là gì, có yếu tố khác ảnh hưởng theo định nghĩa không, tài liệu nào có thẩm quyền trả lời và ai là người quyết định chuyên môn.

Mẫu bàn giao không nên chỉ có “nghi ngờ bệnh”. Nên ghi nhận trung tính: điều kiện chưa kết luận, hai nguồn đang khác nhau, phạm vi tiền bị ảnh hưởng, người được giao xác minh và mốc xem lại. Chỉ kết luận áp dụng hoặc không áp dụng loại trừ khi có căn cứ và phê duyệt đúng, không dùng một từ khóa trong bệnh án để từ chối tự động.

### 11.2. Quyền lợi hết hạn giữa tai nạn và tử vong

Không có một đáp án đúng cho mọi sản phẩm nếu chỉ biết tai nạn xảy ra trước ngày kết thúc. Phải đọc điều kiện liên quan đến cả sự kiện gốc, hậu quả và thời hạn được bảo vệ. Có thể cần kiểm tra điều khoản duy trì trách nhiệm cho hậu quả của sự kiện đã xảy ra; cũng có thể có điều kiện khác được giao kết.

Khi chưa rõ, kết quả là “cần diễn giải điều kiện trách nhiệm sau mốc kết thúc”, không tự đổi ngày tử vong thành ngày tai nạn hoặc coi mọi hậu quả sau hết hạn đều không được xem xét. Nếu có quyền lợi độc lập đã đủ căn cứ, xử lý nó theo tuyến riêng trong giới hạn được phép.

### 11.3. Tăng mức được quảng bá nhưng không có trong hợp đồng áp dụng

Thông tin giới thiệu sản phẩm có thể dùng để phát hiện câu hỏi cần kiểm tra, không thay chứng nhận và điều khoản của hợp đồng. Cần nhận diện đúng thế hệ sản phẩm, kế hoạch đã chọn, bổ trợ đã được chấp thuận và mọi điều kiện riêng. Không lấy mức “tối đa” trên trang quảng bá làm số tiền khách mặc nhiên được nhận.

Nếu phát hiện tài liệu bán hàng và hợp đồng có khác biệt, lưu bằng chứng và chuyển xử lý khiếu nại hoặc giải thích đúng thẩm quyền. Không sửa công thức của một hồ sơ chi trả để tự giải quyết toàn bộ tranh chấp về tư vấn.

### 11.4. Không đồng nhất thiếu bằng chứng nhận tiền với thiếu quyền hưởng

Một người đã được xác định quyền hưởng nhưng chưa có phương thức nhận hợp lệ khác người chưa được xác định quyền hưởng. Trường hợp đầu có thể là nghĩa vụ đã duyệt chờ thanh toán; trường hợp sau chưa được chốt tiền cho sai chủ thể. Hai tuyến cần bộ phận và thông báo khác nhau.

Không chuyển phần của người chưa hoàn tất phương thức nhận cho người nộp “nhận hộ tạm” nếu chưa có căn cứ. Không yêu cầu mọi người hưởng cùng ký một giấy mới để giải quyết lỗi tài khoản của một người, trừ khi quy trình và căn cứ thực sự đòi hỏi phạm vi đó.

## 12. Gói bàn giao và thông báo kết quả

### 12.1. Một quyết định phải đọc lại được mà không ghép trí nhớ

Gói bàn giao cho trường hợp như TN-903 nên có:

| Nhóm thông tin | Nội dung tối thiểu |
|---|---|
| Định danh | Người, hợp đồng, quyền lợi, sự kiện gốc, các hồ sơ liên kết |
| Căn cứ bảo vệ | Phiên bản điều khoản, phụ lục, hiệu lực và mốc chọn số tiền từng dòng |
| Nguyên nhân | Kết luận tai nạn–tử vong, người kết luận, bằng chứng và điều kiện thời gian |
| Nhánh tăng | Nhánh đã đạt, nhánh chưa kết luận hoặc không đạt và lý do riêng |
| Công thức | Cơ sở, tỷ lệ, quy tắc chọn/cộng, thứ tự áp trần và điều chỉnh |
| Đối chiếu lịch sử | Khoản trước đã dùng, cam kết hiện hữu, khoản không được trừ và lý do |
| Quyền nhận | Người hưởng, phần được hưởng, đại diện nếu có, phạm vi xác minh |
| Quyết định | Mức lũy kế cũ/mới, phần tăng, phiên bản và thẩm quyền phê duyệt |
| Thanh toán | Lệnh tiền liên kết, số thành công, chưa rõ, thất bại hoặc hoàn về |
| Việc còn mở | Điều kiện chưa rõ, chủ trì, hạn xử lý, cách thông báo và tiêu chí đóng |

Bảng tính cần hiển thị cả dòng không được cộng hoặc không bị trừ nếu đó là điểm dễ nhầm. Ví dụ “MAIN không trừ thương tật 40” là một kết luận có căn cứ của ca, không phải dữ liệu bị bỏ sót. Tương tự, phải thấy lý do ACC không dùng B = 600, thay vì chỉ hiển thị số 400 mà không có mốc.

### 12.2. Thông báo bằng những con số đúng nghĩa

Thông báo mẫu cho **ca giả lập**, chỉ gửi trong phạm vi thông tin người nhận được quyền biết:

> Hồ sơ EV-903 đã được xem xét bổ sung về điều kiện hành khách công cộng. Quyền lợi tai nạn lũy kế được xác nhận là 800 triệu đồng; nhóm này đã sử dụng 400 triệu đồng qua các khoản chi hợp lệ trước đó, nên phần bổ sung là 400 triệu đồng. Phần bổ sung của bà Hà theo tỷ lệ đã xác minh là 240 triệu đồng. Quyết định này không thay đổi khoản tử vong chính đã được giải quyết trước đó.

Thông báo về tiền cần tách tiếp: “240 triệu đồng đã được đối soát thanh toán thành công” khác “đã tạo lệnh chi 240 triệu đồng”. Nếu còn tra soát, chỉ nói phạm vi đang tra soát, bước tiếp theo và kênh cập nhật; không hứa ngày nhận tiền chưa được xác minh.

Không gửi cho bà Hà toàn bộ chi tiết tài khoản hoặc trạng thái định danh của bà Lan chỉ vì hai người cùng hưởng. Một thông báo tổng hợp về kết quả quyền lợi và thông báo cá nhân về phương thức nhận có thể cần được tách riêng.

## 13. Tiêu chí nghiệm thu minh họa

Các tiêu chí dưới đây thuộc mô hình của bài; tên trạng thái có thể khác trong hệ thống thực tế nhưng ý nghĩa phải tương đương.

**AC1 — Đúng đối tượng của quyền lợi.** Given người nộp là bên mua nhưng tai nạn liên quan người khác trong gia đình; When lập yêu cầu ACC; Then phải khớp đúng người được bảo hiểm của ACC, không cấp quyền chỉ dựa trên quan hệ gia đình.

**AC2 — Tách cấu trúc bổ sung và tổng mức.** Given bộ quy tắc đánh dấu một tỷ lệ là tổng của nhóm; When tính số chi; Then không tự cộng lại một thành phần đã nằm trong tổng, và lưu căn cứ cấu trúc.

**AC3 — Chọn cao nhất trong đúng nhóm.** Given một sự kiện đạt cả hai nhánh loại trừ lẫn nhau theo quy tắc; When chốt hệ số; Then dùng nhánh được ưu tiên hoặc tỷ lệ cao nhất theo chính quy tắc, không cộng các tỷ lệ.

**AC4 — Thiếu hoàn cảnh không phủ định nguyên nhân đã chốt.** Given tai nạn–tử vong đã đủ căn cứ nhưng tư cách hành khách còn thiếu; When đánh giá; Then phần đặc biệt ở trạng thái cần xác minh, không tự từ chối MAIN hoặc toàn bộ ACC.

**AC5 — Giữ cơ sở theo ngày tai nạn của ca.** Given EV-903 ngày 20/09 và B mới từ 01/10; When chứng từ bổ sung đến tháng 11; Then ACC vẫn dùng B = 400, không dùng 600 theo màn hình hiện tại.

**AC6 — Kiểm thử đúng biên thời gian.** Given quy tắc ca dùng chênh lệch ngày lịch tối đa 90; When so hậu quả ở ngày 90 và ngày 91; Then điều kiện thời gian cho kết quả khác nhau, độc lập với các điều kiện còn lại.

**AC7 — Trừ khoản trước đúng một lần.** Given thương tật 40 đã được tính vào ACC; When nâng mức lũy kế từ 400 lên 800; Then phần tăng sau cả khoản tử vong 360 là 400, không phải 760 hoặc 360.

**AC8 — Không trả lại MAIN khi bổ sung nhánh.** Given MAIN 1.000 đã trả; When xác nhận nhánh công cộng của EV-903; Then chỉ điều chỉnh ACC trong phạm vi mới, không tạo nghĩa vụ MAIN lần hai.

**AC9 — Hai hồ sơ cùng nhóm không tạo hai trần.** Given hai người hưởng gửi hai mã yêu cầu cho EV-903; When tính ACC; Then liên kết cùng nhóm sử dụng, còn quyền nhận của mỗi người được quản lý riêng.

**AC10 — Chặn hai cam kết trên ảnh chụp cũ.** Given hai nhân viên cùng nhìn phần tăng 400 chưa cam kết; When một quyết định đã chốt; Then quyết định còn lại phải đánh giá lại trên phiên bản mới, không được cấp thêm 400.

**AC11 — Mất phản hồi chưa cho phép trả thay thế.** Given phần 160 của bà Lan chưa rõ kết quả; When mở lại màn hình; Then tra cứu lệnh gốc và giữ phạm vi 160, không phát thêm một lệnh mới cho cùng nghĩa vụ.

**AC12 — Tiền hoàn về không mở quyền lợi mới.** Given một khoản chi thành công bị ngân hàng hoàn về và được xác minh; When xử lý lại; Then chỉ mở nghĩa vụ tiền còn thiếu đúng số, không tăng mức lũy kế ACC đã phê duyệt.

**AC13 — Không reset quỹ y tế.** Given Y26 trần 100, đã dùng 60 và giữ 25; When phát sinh yêu cầu khác 30 cùng quỹ; Then phần có thể cam kết tối đa theo dữ kiện đó là 15, không đổi vì ACC được tăng mức.

**AC14 — Giữ lịch sử và giải thích phần chưa xong.** Given quyết định bổ sung và một lệnh tiền còn tra soát; When xem kết quả hồ sơ; Then thấy mức cũ/mới, phần tăng, tiền đã thành công và người xử lý phần còn mở; không gắn nhãn hoàn tất toàn bộ.

## 14. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa trong đặc tả |
|---|---|---|
| Dùng giấy xác nhận tử vong để kết luận luôn tai nạn và mức đặc biệt | Trả theo nguyên nhân chưa chứng minh | Tách hậu quả, quan hệ nguyên nhân và hoàn cảnh tăng mức |
| Có vé là chọn ngay nhánh công cộng | Trả cho người không thực sự là hành khách hoặc sai loại dịch vụ | Khớp người/chuyến/thời điểm và định nghĩa của sản phẩm |
| Cộng 100% + 200% trong nhóm chọn một | Tăng tiền vượt quyền được hưởng | Khai báo quan hệ nhánh và kiểm thử nhiều nhánh cùng đạt |
| Hiểu tỷ lệ tổng là khoản thêm ngoài | Cộng lại quyền lợi chính đã nằm trong bảng | Bắt buộc xác định cơ sở và loại quan hệ trước tính |
| Dùng số tiền hiện tại sau phụ lục | Hồi tố phần tăng vào tai nạn cũ | Khóa mốc và phiên bản trên từng dòng quyền lợi |
| Dùng một ngày cho mọi mục đích | Sai số tiền, chỉ định hoặc cửa sổ nguyên nhân | Giữ riêng ngày tai nạn, tử vong, hiệu lực, quyết định và thanh toán |
| Thiếu chứng từ tăng mức thì từ chối mọi quyền lợi | Chặn cả phần độc lập đã đủ căn cứ | Ghi trạng thái theo thành phần và tuyến xử lý được phép |
| Trừ thương tật trước khỏi cả MAIN lẫn ACC | Giảm quyền lợi hai lần | Lập nhóm tương tác và danh sách khoản được trừ đúng phạm vi |
| Trả lại toàn bộ mức mới khi xem xét bổ sung | Trả trùng mức đã thực hiện | Tính lũy kế mới rồi đối chiếu khoản đã dùng/cam kết không giao nhau |
| Mỗi người hưởng hoặc mỗi kênh nộp có một trần riêng | Dùng lại giới hạn cùng sự kiện | Liên kết cùng nhóm nghĩa vụ, tách quyền nhận khỏi quyền lợi gộp |
| Có trần còn lại thì coi là được nhận | Trả tiền chưa có căn cứ quyền lợi | Hiển thị riêng trần, mức đủ điều kiện và nghĩa vụ còn phải thực hiện |
| Lệnh chưa rõ kết quả được gửi lại ngay | Hai lần thanh toán cùng một khoản | Tra soát theo mã gốc, chỉ thay thế phần xác nhận thất bại cuối |
| Tăng ACC làm tăng quỹ y tế hoặc đặt lại khấu trừ | Lấn hạn mức và tính sai hồ sơ bổ sung | Tách sổ theo sản phẩm/người/kỳ/nhóm giới hạn đúng điều khoản |
| Người nộp nhận mọi thông tin và mọi khoản tiền | Sai chủ thể nhận và lộ dữ liệu người khác | Xác minh quyền xem, quyền hưởng và quyền nhận thay riêng |

## 15. Bài thực hành

Mỗi bài dưới đây là **một ca độc lập**, không cộng số liệu với TN-903 hoặc với nhau. Đơn vị là triệu đồng; những quy tắc đã nêu là toàn bộ giả định số học cần dùng, còn điều kiện khác được xem là đã được người có thẩm quyền xác nhận.

### Bài 1 — Đọc “trả thêm” trước khi lấy tỷ lệ

Hợp đồng giả lập P1 có MAIN tử vong 900 và ACC cơ sở 300. ACC là khoản bổ sung ngoài MAIN. Trong ACC chỉ chọn mức cao nhất: thông thường 100%, hành khách công cộng 200%. Tai nạn thỏa nhánh công cộng; trần ACC là 900. Thương tật 60 đã trả trước và được tính vào cùng ACC; chưa có khoản tử vong nào được duyệt hoặc trả, không có nợ. Người hưởng và thời gian đã đủ điều kiện.

Hãy tính: mức ACC lũy kế, phần tử vong ACC còn phải trả, tổng tiền tử vong cần trả, tổng sử dụng gồm cả thương tật trước đó. Giải thích vì sao không cộng 100% + 200%.

<details>
<summary>Đáp án và cách đối chiếu</summary>

ACC lũy kế = min(200% × 300, 900) = **600**. Phần ACC tử vong còn phải trả = 600 − 60 = **540**. Tổng tiền tử vong = MAIN 900 + ACC 540 = **1.440**. Tổng sử dụng tất cả thành phần, kể cả thương tật 60 đã trả, là **1.500**.

Nhánh thông thường và công cộng là hai cách định mức trong cùng nhóm chọn một; 200% đã thay cho 100%, không thêm một mức 100% nữa. Khoản 60 chỉ làm giảm ACC theo quy tắc bài, không giảm MAIN lần thứ hai. Nếu người xử lý báo “còn phải trả 1.500”, họ đã đưa lại 60 đã thực hiện vào lệnh tiền.

</details>

### Bài 2 — Nhiều nhánh cùng đạt và một trần thấp hơn phép nhân

Quyền lợi tai nạn độc lập P2 có B = 250. Các nhánh chỉ chọn cao nhất: thông thường 100%, nhóm công cộng 200%, một hoàn cảnh đặc biệt khác 200%, chuyến bay thương mại phù hợp 300%. Hồ sơ đủ căn cứ cho ba nhánh sau cùng. Điều khoản giả lập áp trần 700 cho tổng nhóm sau khi chọn tỷ lệ; khoản cùng nhóm đã trả trước là 100, không có cam kết khác. Bài này không có MAIN bổ sung.

Hãy xác định tỷ lệ, số sau giới hạn và số còn có thể phê duyệt. Nếu xuất hiện yêu cầu mới cùng sự kiện qua kênh khác, số “còn trần” có được khởi tạo lại không?

<details>
<summary>Đáp án và cách đối chiếu</summary>

Tỷ lệ chọn là **300%**, không phải 200% + 200% + 300%. Mức trước trần = 750; sau trần = min(750, 700) = **700**. Đã trả cùng nhóm 100 nên phần còn có thể duyệt là **600**, nếu các điều kiện chốt khác đạt.

Sau khi cam kết đủ 600, tổng nhóm đã dùng/cam kết là 700 và không còn phần được cấp thêm. Một mã yêu cầu hoặc một kênh nộp mới không làm đổi sự kiện gốc, nhóm sử dụng hay trần. Trường hợp nhiều người có quyền hưởng phải chia hoặc xác định phần theo căn cứ áp dụng, không nhân số lần trần theo số người.

</details>

### Bài 3 — Tai nạn trước phụ lục, tử vong sau phụ lục

P3 quy định ACC chọn B tại ngày tai nạn; hậu quả tử vong phải trong 60 ngày tính bằng chênh lệch ngày lịch, ngày tai nạn là mốc 0. B = 200 đến hết 30/06/2026 và 350 từ 01/07/2026. MAIN chọn số tiền tại ngày tử vong: 700 đến hết tháng 6, 800 từ đầu tháng 7. Tai nạn ngày 19/06, tử vong ngày 21/07; nhánh công cộng 200% được xác nhận, không có khoản trước, trần ACC 1.000. MAIN và ACC đủ hiệu lực, được cộng độc lập.

Hãy xác định chênh lệch ngày, cơ sở mỗi dòng và tổng tiền. Nếu chứng từ xác nhận công cộng chỉ đến tháng 8, có đổi số tiền không?

<details>
<summary>Đáp án và cách đối chiếu</summary>

Từ 19/06 đến 21/07 là **32 ngày**, đạt điều kiện thời gian 60 ngày của bài. ACC dùng B = **200** tại tai nạn, nên mức = 200% × 200 = **400**, chưa chạm trần. MAIN dùng **800** tại tử vong. Tổng là **1.200**.

Tài liệu đến tháng 8 chỉ làm rõ điều kiện; không chuyển ngày tai nạn hoặc ngày tử vong. Không dùng B = 350 vì đó là phiên bản sau sự kiện gốc theo quy tắc ACC, cũng không ép MAIN về 700 chỉ vì ACC dùng bản cũ. Không mang thời hạn 180 ngày của một sản phẩm dẫn nguồn vào ca giả lập 60 ngày này.

</details>

### Bài 4 — Chỉ trả phần tăng sau một lần đã giải quyết

P4 có ACC B = 200, nhánh thông thường 100%, nhánh công cộng 200%, chọn một mức và trần nhóm 800. Cùng sự kiện đã trả thương tật 30 và tử vong tai nạn đợt đầu 170. Không có MAIN trong bài. Bằng chứng mới đủ để đổi sang công cộng; hai người hưởng mỗi người 50%, quyền nhận đã rõ. Một ngày sau, cùng bằng chứng được nộp lại qua tài khoản của người hưởng thứ hai.

Tính phần bổ sung và phần của mỗi người. Nêu kết quả lần nộp lại sau khi phần bổ sung đã được cam kết đầy đủ nhưng chưa chuyển tiền.

<details>
<summary>Đáp án và cách đối chiếu</summary>

Mức lũy kế mới = min(200% × 200, 800) = **400**. Đã dùng trước = 30 + 170 = **200**. Phần tăng = **200**, mỗi người **100**.

Khi 200 đã được cam kết đúng một lần, lần nộp lại không tạo thêm 200 để cam kết. Trạng thái tiền chưa chi không làm quyền lợi trở lại chưa dùng. Hệ thống phải nối tài liệu vào sự kiện/quyết định hiện hữu, thông báo tình trạng đúng phạm vi và theo dõi hai khoản tiền 100. Nếu công thức “đã dùng” chỉ tính tiền đã thực chuyển mà bỏ cam kết, nó sẽ cho phép trả trùng.

</details>

### Bài 5 — Tách quyền lợi, thanh toán và quỹ y tế

P5 đã duyệt bổ sung tử vong ACC 300 cho hai người, mỗi người 150. Lệnh thứ nhất được đối soát thành công; lệnh thứ hai 150 chưa rõ kết quả và vẫn có khả năng đã thực hiện. Không có phần quyền lợi mới nào khác. Cùng hợp đồng có quỹ y tế Y26 trần 100, đã sử dụng 60 và giữ chỗ hợp lệ 25 cho một hồ sơ; một hồ sơ y tế khác cùng quỹ đề nghị thêm 30. Hạn mức y tế không tương tác với ACC trong bộ quy tắc bài.

Hãy nêu số ACC đã duyệt, tiền đã trả chắc chắn, nghĩa vụ còn theo dõi, khả năng cấp lệnh thay thế lúc này và phần quỹ y tế chưa cam kết. Có được dùng khoản ACC chưa chuyển để trả y tế không?

<details>
<summary>Đáp án và cách đối chiếu</summary>

ACC đã duyệt vẫn **300**; tiền chắc chắn đã trả là **150**; còn **150** cần theo dõi kết quả. Chưa được cấp thêm lệnh thay thế khi chưa làm rõ lệnh gốc. Phải giữ liên kết và quyền thực hiện của phần 150 đang tra soát; chỉ thay thế phần xác nhận thất bại cuối theo quy trình được phép.

Quỹ Y26 chưa cam kết = 100 − 60 − 25 = **15**. Hồ sơ mới không được cam kết 30 từ cùng quỹ theo ảnh chụp đó; tối đa 15 nếu các điều kiện khác đạt và không có thay đổi hợp lệ ở sổ. Khoản ACC chưa chuyển không phải nguồn hạn mức y tế, không được bù vào Y26. Đã duyệt, đã chi và còn hạn mức là ba đại lượng khác nhau.

</details>

## 16. Câu hỏi tự kiểm tra

1. Vì sao một xác nhận tử vong và một vé xe chưa đủ để kết luận mức tăng do phương tiện công cộng?
2. Một bảng ghi 200% cần thêm thông tin gì để biết có cộng với quyền lợi tử vong chính không?
3. Ngày tai nạn và ngày tử vong có thể dẫn đến hai phiên bản số tiền khác nhau như thế nào?
4. “Chưa đủ căn cứ cho nhánh tăng mức” khác “tai nạn không thuộc phạm vi” ở hành động tiếp theo ra sao?
5. Vì sao phải tính mức lũy kế mới trước khi lấy phần chi bổ sung?
6. Trong TN-903, 400 triệu còn trần sau quyết định có phải quyền được nhận thêm 400 triệu nữa không?
7. Vì sao tiền hoàn về hoặc lệnh chưa rõ kết quả không tự mở lại mức quyền lợi được hưởng?
8. Hồ sơ y tế bổ sung sau tử vong phải giữ những dữ kiện nào để không dùng lại khấu trừ hoặc lấn quỹ kỳ khác?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Cần nối đúng người, chuyến và sự kiện; xác nhận quan hệ tai nạn–tử vong; đồng thời kiểm tra định nghĩa dịch vụ và tư cách thực tế. Mỗi tài liệu chỉ trả lời một phần của chuỗi điều kiện.
2. Cần biết 200% là tổng mức hay khoản bổ sung, cơ sở tính, quan hệ giữa các dòng, nhóm chọn một/cộng được, giới hạn và điều chỉnh đã bao gồm.
3. Khi từng quyền lợi quy định mốc riêng: ACC có thể khóa B tại tai nạn, MAIN chọn mức tại tử vong. Không lấy quy tắc của dòng này thay cho dòng khác.
4. Thiếu căn cứ dẫn tới xác minh có mục tiêu trong phần bị ảnh hưởng; kết luận không thuộc phạm vi cần căn cứ và thẩm quyền, cùng thông báo phù hợp. Không được dùng hai trạng thái thay thế nhau.
5. Vì phần đã trả hoặc cam kết thuộc cùng nghĩa vụ phải được đối chiếu. Trả nguyên mức mới sẽ đếm lại phần cũ; trừ cùng khoản hai lần lại làm trả thiếu.
6. Không. Trần là biên tối đa; mức đủ điều kiện ACC của sự kiện đã được quyết định là 800. Không có dữ kiện mới tạo quyền độc lập chỉ vì còn trần.
7. Chúng liên quan việc thực hiện tiền. Quyết định quyền lợi vẫn giữ nguyên nếu căn cứ không đổi; cần mở lại hoặc theo dõi đúng nghĩa vụ tiền, không tăng số được hưởng.
8. Giữ sự kiện và quyền lợi, kỳ/phiên bản theo quy tắc, chi phí lũy kế đủ điều kiện, phần khấu trừ đã đáp ứng, khoản đã dùng/cam kết/giữ chỗ và quan hệ với hồ sơ gốc.

</details>

## 17. Checklist nghiệm thu

- [ ] Đúng người được bảo hiểm của từng quyền lợi, không suy từ bên mua hoặc quan hệ gia đình.
- [ ] Quyền nộp, quyền xem, quyền hưởng và quyền nhận thay được kiểm tra riêng.
- [ ] Phiên bản điều khoản và mọi phụ lục liên quan được nhận diện rõ.
- [ ] Mốc chọn số tiền bảo hiểm được ghi cho từng dòng quyền lợi.
- [ ] Ngày tai nạn, tử vong, nhận hồ sơ, bổ sung, duyệt và thanh toán không bị ghi đè lên nhau.
- [ ] Định nghĩa tai nạn và quan hệ nguyên nhân được đánh giá bởi người có thẩm quyền.
- [ ] Điều kiện thời gian có cách đếm và trường hợp kiểm thử đúng biên.
- [ ] Bằng chứng cho hoàn cảnh tăng mức trả lời đúng điều kiện, không chỉ có đủ số lượng tài liệu.
- [ ] Mỗi nhánh ghi rõ đạt, không đạt hoặc chưa đủ căn cứ và lý do.
- [ ] Tỷ lệ có cơ sở tính rõ và phân biệt tổng mức với khoản bổ sung.
- [ ] Nhóm được cộng hoặc chỉ chọn một được xác định trước tính tiền.
- [ ] Thứ tự áp giới hạn và khoản điều chỉnh phù hợp bộ quy tắc đang xét.
- [ ] Khoản thương tật, trả trước và tử vong đã giải quyết được liên kết đúng nhóm.
- [ ] Phần chi bổ sung tính từ mức lũy kế, không trả nguyên mức mới.
- [ ] Khoản đã dùng, cam kết và giữ chỗ không bị cộng/trừ hai lần.
- [ ] Yêu cầu trùng và quyết định đồng thời không tạo thêm quyền trên cùng giới hạn.
- [ ] Sổ quyền lợi và sổ tiền được đối chiếu nhưng không đồng nhất.
- [ ] Lệnh chưa rõ, thất bại cuối và tiền hoàn về có tuyến xử lý khác nhau.
- [ ] Hạn mức và khấu trừ của bổ trợ y tế giữ đúng người, kỳ và hồ sơ lũy kế.
- [ ] Thông báo giải thích mức cũ/mới, phần tăng, tiền đã trả và việc còn mở trong đúng phạm vi được xem.

## 18. Kết luận

Phân tích tử vong do tai nạn không kết thúc ở việc chọn một mã nguyên nhân rồi nhân phần trăm. Kết quả đáng tin phải nối được đúng người, sự kiện, thời gian, điều khoản, nhánh tăng mức, giới hạn, lịch sử đã sử dụng và quyền nhận. Chỉ cần nhầm một quan hệ giữa các lớp, một hồ sơ có vẻ hợp lý vẫn có thể trả thiếu, trả trùng hoặc dùng sai quyền lợi.

Điểm kiểm chứng mạnh nhất là khả năng giải thích lại toàn bộ số tiền: vì sao chọn tỷ lệ này, cơ sở tính thuộc phiên bản nào, khoản trước nào bị trừ, phần tăng nào mới được cam kết và bao nhiêu tiền đã thực sự hoàn thành. Chứng từ mới phải làm rõ hoặc điều chỉnh đúng phần của kết luận cũ, không tạo lại sự kiện, trần hay số tiền đã trả.

## 19. Tài liệu tham khảo

1. [Văn phòng Quốc hội — Luật Kinh doanh bảo hiểm, bản hợp nhất 31/VBHN-VPQH năm 2026](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf). Đọc Điều 17–19 về hợp đồng và loại trừ, Điều 40–41 về trường hợp không trả và người thụ hưởng; đối chiếu quy định chuyển tiếp khi cần.
2. [Manulife — Bộ điều khoản công bố cùng Khởi Đầu Hạnh Phúc, phần chính phiên bản 2](https://www.manulife.com.vn/content/dam/insurance/vn/documents/khoi-dau-hanh-phuc/kdhp-quy-tac-dieu-khoan.pdf). Điều 3.1–3.3 minh họa cấu trúc bổ sung và khoản chi trước; không xem đây là điều khoản áp dụng cho mọi hợp đồng Manulife.
3. [Sun Life — SUN–Vững Bước, điều chỉnh ngày 22/04/2026](https://www.sunlife.com.vn/content/dam/sunlife/regional/vietnam/documents/quy-tac-va-dieu-khoan-sun-vung-buoc-22042026.pdf). Điều 1.2 và Điều 23 minh họa nhánh tỷ lệ, định nghĩa và điều kiện; không thay thế bộ quy tắc giả lập TN-903.
