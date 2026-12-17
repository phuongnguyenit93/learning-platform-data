# Phân biệt acquisition, activation, retention, referral và revenue

> **Trọng tâm bài học:** Phân biệt năm câu hỏi của AARRR và chuyển từng câu hỏi thành chỉ số có đơn vị, mẫu số và cửa sổ quan sát rõ ràng. **Nguyên tắc cốt lõi:** Chỉ coi là tiến bộ khi người dùng nhận được giá trị thực; không nhân các tỷ lệ thuộc những nhánh khác nhau hoặc đổi định nghĩa để làm số đẹp hơn.

## Mục tiêu học tập

- Phân loại một hành vi vào acquisition, activation, retention, referral hoặc revenue dựa trên giá trị nó phản ánh.
- Viết đặc tả đo lường gồm đơn vị, nhóm đủ điều kiện, tử số, mẫu số, mốc gốc và cửa sổ thời gian.
- Tính đúng các tỷ lệ AARRR, khử trùng lặp và nhận diện cohort chưa đủ thời gian quan sát.
- Phân biệt thanh toán, giá trị sau hoàn trả, doanh thu và lợi nhuận khi đọc kết quả tăng trưởng.
- Thiết kế một giả thuyết cải thiện có chỉ số chính, điều kiện kiểm soát và cách xử lý ngoại lệ.

Tăng trưởng sản phẩm không chỉ là đưa thêm người vào đầu phễu. Một sản phẩm có thể có nhiều lượt tải nhưng ít người trải nghiệm được giá trị, nhiều người dùng thử nhưng không quay lại, hoặc có người dùng trung thành nhưng không tạo được doanh thu đủ để duy trì hoạt động. Năm khái niệm **acquisition, activation, retention, referral và revenue** giúp Product Manager phân biệt các vấn đề đó trước khi chọn tính năng, lập lộ trình hay đầu tư cho một đợt ra mắt.

Bài học này dùng năm khái niệm như một bản đồ chẩn đoán. Mục tiêu không phải gắn mọi hành động vào một chữ cái, mà là xác định: người dùng đang nhận được giá trị ở đâu, giá trị bị đứt đoạn ở đâu, giả thuyết nào cần kiểm chứng và chỉ số nào thực sự phản ánh tiến bộ.

## 1. Năm câu hỏi khác nhau về tăng trưởng

| Khái niệm | Câu hỏi chính | Chuyển biến cần quan sát | Ví dụ với ứng dụng lập kế hoạch cá nhân |
|---|---|---|---|
| **Acquisition: thu hút người dùng** | Người dùng phù hợp biết đến và bắt đầu tiếp cận sản phẩm từ đâu? | Một người thuộc nhóm mục tiêu trở thành khách truy cập, người cài đặt hoặc tài khoản mới theo định nghĩa đã chọn | Một người tìm thấy ứng dụng qua bài hướng dẫn rồi tạo tài khoản |
| **Activation: kích hoạt trải nghiệm giá trị** | Người mới đã tự mình nhận được giá trị ban đầu chưa? | Từ chỉ tiếp cận/đăng ký sang hoàn thành một hành động có ý nghĩa | Người đó lập kế hoạch ngày đầu và dùng kế hoạch để hoàn thành một việc |
| **Retention: giữ chân** | Sau lần trải nghiệm đầu, người dùng có tiếp tục nhận giá trị không? | Quay lại làm hành động cốt lõi ở một khoảng thời gian phù hợp | Tuần sau, người đó tiếp tục lập và sử dụng kế hoạch |
| **Referral: giới thiệu** | Người dùng hiện tại có đưa người phù hợp khác đến sản phẩm không? | Lời giới thiệu dẫn tới người mới, lý tưởng là người mới cũng trải nghiệm giá trị | Người đó gửi ứng dụng cho bạn; người bạn đăng ký rồi sử dụng thành công |
| **Revenue: doanh thu** | Sản phẩm thu lại giá trị kinh tế bằng cách nào? | Phát sinh khoản chi trả hoặc nguồn doanh thu theo mô hình kinh doanh | Người đó trả phí gói nâng cao hoặc doanh nghiệp mua gói cho nhóm |

Năm khái niệm thường được gọi chung là **AARRR**. Trong một số cách trình bày, revenue đứng trước referral. Vị trí các từ không thay đổi câu hỏi cốt lõi của từng nhóm chỉ số. Có thể đối chiếu tổng quan năm nhóm trong [hướng dẫn AARRR của Amplitude](https://amplitude.com/blog/pirate-metrics-framework).

Đây cũng không phải dây chuyền bắt buộc. Người dùng có thể trả tiền trước khi được kích hoạt, giới thiệu trước khi mua, rồi ngừng sử dụng. Người được giới thiệu lại trở thành một phần của acquisition. Vì vậy, không được mặc nhiên nhân mọi tỷ lệ trong bảng thành một “tỷ lệ chuyển đổi toàn phễu”.

```mermaid
flowchart LR
    P["Tiếp cận người phù hợp"] --> S["Đăng ký: mốc acquisition đã chọn"]
    S --> A["Activation: nhận giá trị đầu tiên"]
    A --> R["Retention: lặp lại hành động cốt lõi"]
    A --> F["Referral: gửi lời mời hợp lệ"]
    A --> V["Revenue: thu lại giá trị kinh tế"]
    F --> N["Người nhận mới duy nhất"]
    N --> P
    S -. "Mô hình trả trước" .-> V
```

Sơ đồ minh họa các nhánh có thể xảy ra, không bắt buộc mọi người đi qua tất cả các nhánh. Người nhận lời mời đi vào một cohort acquisition mới; retention và trả phí của cohort nguồn phải có mẫu số riêng, không lấy số người ở hộp liền trước trong hình làm mẫu số tự động.

### Phân biệt sự kiện và trạng thái

Một sự kiện đơn lẻ không tự nói lên giai đoạn nào đã thành công. Ví dụ:

- `app_open` chứng minh ứng dụng được mở, không đủ chứng minh activation hoặc retention có giá trị.
- `signup_completed` có thể là mốc acquisition, nhưng chỉ là activation nếu việc đăng ký tự nó đã cung cấp giá trị cốt lõi. Trường hợp này cần bằng chứng, không phải quy ước cho thuận tiện.
- `share_clicked` cho thấy ý định chia sẻ, chưa chứng minh có người nhận, người mới hay người dùng mới có chất lượng.
- `payment_succeeded` là sự kiện thanh toán; muốn báo cáo doanh thu còn phải xử lý khoản hoàn trả, giao dịch trùng và quy tắc ghi nhận phù hợp.

Product Manager cần đi từ **vấn đề và giá trị đối với người dùng** đến định nghĩa đo lường, thay vì chọn một sự kiện dễ đếm rồi xem nó là kết quả.

## 2. Quy định rõ cách đo trước khi so sánh

Một con số chỉ hữu ích khi người đọc hiểu ai được tính, trong khoảng thời gian nào và bằng quy tắc gì. Trước khi đưa một chỉ số AARRR lên bảng theo dõi, hãy ghi lại:

1. **Đơn vị đo:** người, tài khoản doanh nghiệp, nhóm, thiết bị hay giao dịch.
2. **Nhóm đủ điều kiện:** người mới, người đã kích hoạt, người trả phí hay người được phép sử dụng một tính năng.
3. **Hành động thành công:** sự kiện thể hiện giá trị, không chỉ hoạt động bề mặt.
4. **Mốc bắt đầu và cửa sổ thời gian:** trong 48 giờ từ đăng ký, ngày 7–13 từ kích hoạt, hoặc một tháng lịch cụ thể.
5. **Tử số và mẫu số:** người duy nhất hay tổng số lần thực hiện; có loại tài khoản thử nghiệm và dữ liệu trùng không.
6. **Phân nhóm phân tích:** nguồn thu hút, nhu cầu, gói sử dụng, nền tảng hoặc cohort.
7. **Điều kiện dữ liệu chín:** mọi thành viên đã có đủ thời gian để đạt kết quả chưa.

**Cohort** là nhóm có chung một mốc bắt đầu hoặc đặc điểm xác định, chẳng hạn những người kích hoạt lần đầu trong cùng một tuần. Theo dõi cùng một cohort giúp tránh nhầm việc có thêm người mới với việc giữ chân tốt hơn.

Ví dụ, “retention tuần 1 là 40%” chưa đủ rõ. Một đặc tả có thể kiểm tra được là:

> Trong những người kích hoạt lần đầu ở tuần tuyển vào cohort, bao nhiêu phần trăm có ít nhất một lần hoàn thành hành động cốt lõi trong các ngày 7 đến 13 tính từ thời điểm kích hoạt của chính người đó? Chỉ báo cáo cohort khi mọi thành viên đã đi hết ngày 13.

Đừng đánh đồng định nghĩa này với “quay lại đúng ngày thứ 7”, “quay lại bất cứ lúc nào từ ngày 7 trở đi” hoặc “hoạt động trong tuần lịch kế tiếp”. Những cách đo đó có thể cho kết quả khác nhau dù hành vi người dùng không đổi.

## 3. Hiểu sâu từng thành phần

### 3.1. Acquisition: tìm đúng người, không chỉ tăng lưu lượng

Acquisition bao gồm cách người dùng mục tiêu tiếp cận sản phẩm: tìm kiếm, quảng cáo, nội dung, cộng đồng, đối tác, cửa hàng ứng dụng, bán hàng hoặc giới thiệu. Nhóm sản phẩm và nhóm tăng trưởng cần thống nhất “được thu hút” nghĩa là gì trong báo cáo đang dùng.

Với một ứng dụng tự phục vụ, có thể theo dõi cả chuỗi:

```text
Người thuộc nhóm mục tiêu
    → truy cập trang giới thiệu
    → cài đặt hoặc đăng ký
    → đủ điều kiện bước vào trải nghiệm sản phẩm
```

Không nên gọi mọi mốc là “người dùng mới” mà không chỉ rõ mốc nào. Lượt hiển thị quảng cáo không phải số người duy nhất; lượt tải không luôn bằng số người; người đăng ký không nhất thiết là khách hàng mới trả tiền.

Khi dùng công cụ phân tích, còn phải phân biệt phạm vi người dùng và phiên truy cập: Google Analytics tách nguồn đến lần đầu của người mới với nguồn của từng phiên. Không dùng tổng số phiên làm số người acquisition; xem [User acquisition report vs. Traffic acquisition report](https://support.google.com/analytics/answer/14731736?hl=en).

Một số phép đo thường dùng:

- Số người mới duy nhất theo mốc acquisition đã chọn.
- Tỷ lệ đăng ký từ khách truy cập đủ điều kiện.
- Chi phí cho một đăng ký hoặc cho một người được kích hoạt.
- Chất lượng người mới theo nguồn, thể hiện qua activation, retention hoặc kết quả kinh doanh sau đó.

Công thức ví dụ:

```text
Tỷ lệ đăng ký = Số người mới đăng ký / Số khách truy cập mới đủ điều kiện

Chi phí cho một người kích hoạt từ kênh X
= Chi phí được quy cho kênh X / Số người kích hoạt được quy cho kênh X
```

Chỉ số thứ hai không tự động là **CAC**. Khi dùng CAC, cần ghi rõ cách định nghĩa khách hàng mới trả tiền, các khoản chi phí thu hút được bao gồm và độ trễ từ đầu tư đến có khách hàng. “Tiền quảng cáo / lượt tải” là chi phí trên một lượt tải theo phạm vi đó, không phải CAC đầy đủ.

**Câu hỏi sản phẩm:** thông điệp, định vị và nơi xuất hiện có đưa đúng người với đúng kỳ vọng vào sản phẩm không? Nếu một chiến dịch làm số đăng ký tăng nhưng người dùng ít kích hoạt, nguyên nhân có thể là lời hứa sai nhu cầu, đối tượng quá rộng hoặc trải nghiệm đầu quá khó. Chưa đủ cơ sở để chỉ kết luận giao diện onboarding có vấn đề.

### 3.2. Activation: đạt giá trị ban đầu, không chỉ hoàn tất thủ tục

Activation là bước người mới thực sự trải nghiệm được giá trị đầu tiên đủ có ý nghĩa. Giá trị này phụ thuộc sản phẩm và tình huống sử dụng.

| Sản phẩm giả định | Mốc thủ tục dễ nhầm với activation | Mốc giá trị có thể khảo sát và kiểm chứng |
|---|---|---|
| Công cụ quản lý công việc nhóm | Tạo workspace | Nhóm tạo việc, giao việc và có người khác hoàn tất hoặc phản hồi |
| Ứng dụng học ngoại ngữ | Chọn ngôn ngữ và đặt mục tiêu | Hoàn thành buổi luyện đầu tiên và thấy được phản hồi hữu ích |
| Dịch vụ phân tích dữ liệu | Tạo tài khoản | Kết nối dữ liệu thật và tìm được một thông tin có ích |
| Sàn đặt dịch vụ | Điền hồ sơ | Hoàn thành một lần đặt đáp ứng nhu cầu, với chất lượng được xác nhận phù hợp |

Các mốc trong bảng là **ứng viên**, không phải tiêu chuẩn áp dụng sẵn cho mọi sản phẩm. Một mốc kích hoạt tốt cần:

- Có liên hệ rõ với công việc người dùng muốn hoàn thành.
- Xảy ra đủ sớm để nhóm có thể tác động tới trải nghiệm đầu.
- Có thể đo đáng tin cậy.
- Được đối chiếu bằng nghiên cứu người dùng và hành vi tiếp tục sử dụng.

Việc người hoàn thành một hành động có retention cao hơn chỉ cho thấy mối liên hệ. Họ có thể vốn đã có động lực mạnh hơn. Ép tất cả người mới làm hành động đó chưa chắc khiến retention tăng. Có thể kiểm chứng bằng phỏng vấn, quan sát sử dụng và thử nghiệm thay đổi trải nghiệm.

Một cách định nghĩa tỷ lệ:

```text
Activation trong 48 giờ
= Số người mới đạt mốc giá trị trong 48 giờ sau đăng ký
  / Số người mới đăng ký đã có đủ 48 giờ quan sát
```

Ngoài tỷ lệ, nên xem **thời gian tới giá trị đầu tiên**. Giảm số bước là một giả thuyết thiết kế, không phải kết quả cuối cùng. Xóa một bước hướng dẫn quan trọng có thể giúp người dùng vào nhanh hơn nhưng làm giảm tỷ lệ hoàn thành công việc.

### 3.3. Retention: tiếp tục nhận giá trị theo nhịp nhu cầu

Retention cho biết người dùng có tiếp tục sử dụng sản phẩm theo cách có ý nghĩa sau một mốc bắt đầu hay không. Phải xác định cả **hành vi quay lại** và **nhịp sử dụng tự nhiên**.

Ứng dụng ghi chép hằng ngày, công cụ lập báo cáo tháng và dịch vụ khai thuế không nên có cùng kỳ vọng sử dụng mỗi ngày. Retention thấp theo ngày có thể là bình thường với một công việc ít phát sinh. Ngược lại, một thông báo kéo người dùng mở ứng dụng nhưng không làm được việc chưa chứng minh sản phẩm giữ chân tốt hơn.

Công thức theo cửa sổ:

```text
Retention của cohort ở cửa sổ W
= Số thành viên cohort có hành động cốt lõi ít nhất một lần trong W
  / Số thành viên cohort ban đầu đủ điều kiện được quan sát ở W
```

Có thể chọn cohort từ đăng ký hoặc từ kích hoạt, nhưng phải giữ nhãn rõ ràng. Retention từ đăng ký phản ánh cả vấn đề activation lẫn việc tiếp tục sử dụng; retention từ kích hoạt giúp tập trung hơn vào giai đoạn sau giá trị ban đầu. Hai tỷ lệ không thể thay thế nhau.

Trong công cụ phân tích, cần cấu hình cả sự kiện bắt đầu lẫn hành vi quay lại và cách đo theo cửa sổ. [Tài liệu Retention của Mixpanel](https://docs.mixpanel.com/docs/reports/retention) minh họa những thành phần này; lựa chọn mặc định trong công cụ không thay thế định nghĩa giá trị của sản phẩm.

Các lưu ý quan trọng:

- **MAU hoặc WAU không đồng nghĩa retention.** Số người hoạt động có thể tăng vì thu hút nhiều người mới, trong khi từng cohort rời đi nhanh hơn.
- **Retention hành vi khác retention trả phí.** Người dùng có thể vẫn trả tiền nhưng không sử dụng, hoặc sử dụng đều ở gói miễn phí.
- **Churn không luôn bằng một trừ retention.** Phép bù này chỉ dùng khi hai khái niệm xét cùng nhóm, cùng cửa sổ và cùng định nghĩa trạng thái. Người không quay lại trong một tuần vẫn có thể quay lại tuần sau.
- **Mẫu số nhỏ cần thận trọng.** Thay đổi từ 3/10 lên 5/10 chưa đủ để khẳng định một cải tiến bền vững.

**Câu hỏi sản phẩm:** giá trị có lặp lại được không, sản phẩm có hòa vào quy trình của người dùng không, có lỗi hoặc rào cản nào khiến họ bỏ cuộc không? “Gửi thêm thông báo” chỉ là một phương án cần kiểm chứng, không phải lời giải mặc định.

### 3.4. Referral: lời giới thiệu phải có người nhận và kết quả

Referral là việc người dùng hoặc khách hàng hiện tại góp phần đưa người mới đến sản phẩm. Có thể xảy ra qua lời giới thiệu trực tiếp, liên kết mời, nội dung do người dùng chia sẻ hoặc chương trình thưởng.

Nên tách các bước:

```text
Người đủ điều kiện giới thiệu
    → thực sự gửi lời mời
    → người nhận mới hợp lệ tiếp cận
    → người nhận đăng ký
    → người nhận kích hoạt
    → người nhận tiếp tục sử dụng hoặc trả tiền
```

Một vài chỉ số trả lời những câu hỏi khác nhau:

```text
Tỷ lệ người giới thiệu
= Số người duy nhất đã gửi ít nhất một lời mời hợp lệ
  / Số người đủ điều kiện giới thiệu

Tỷ lệ kích hoạt của người nhận
= Số người nhận mới duy nhất đạt mốc kích hoạt trong cửa sổ quy định
  / Số người nhận mới duy nhất hợp lệ
```

Không dùng tổng số lần gửi làm mẫu số trong một phép đo rồi diễn giải thành tỷ lệ người nhận, vì một người có thể nhận nhiều lời mời. Cũng cần loại người đã sử dụng sản phẩm nếu mục tiêu là thu hút người mới.

Một chỉ số bổ sung là số người mới được kích hoạt qua giới thiệu trên mỗi người trong nhóm nguồn. Nó cho biết quy mô đầu ra của nhánh giới thiệu, nhưng chưa chứng minh sản phẩm tự tăng trưởng bền vững. Còn phải xem thời gian hình thành một vòng giới thiệu, khả năng tiếp tục sử dụng, trùng lặp và phạm vi còn có thể tiếp cận.

**Giới thiệu khác lan truyền bắt buộc.** Mời đồng nghiệp vào một công cụ cộng tác có thể là điều kiện để sử dụng, không nhất thiết là lời chứng thực vì yêu thích. NPS hoặc câu trả lời “sẵn sàng giới thiệu” cũng không bằng một lời giới thiệu thực tế.

Khi có thưởng, số lượt giới thiệu tăng có thể đi kèm tài khoản ảo, người nhận ít phù hợp, chi phí cao hoặc khiếu nại vì bị làm phiền. Cần đo chất lượng người được giới thiệu, chi phí khuyến khích và dấu hiệu lạm dụng. Một người xuất hiện qua liên kết giới thiệu chưa chắc được tạo ra hoàn toàn nhờ chương trình; họ có thể vốn đã định đăng ký.

### 3.5. Revenue: thu tiền bằng cách nào và giữ được bao nhiêu giá trị

Revenue trả lời sản phẩm tạo doanh thu từ ai, bằng cơ chế nào và trong khoảng thời gian nào. Các mô hình khác nhau cần cách đo khác nhau:

- Thuê bao: số khách hàng trả phí, doanh thu định kỳ, chuyển đổi trả phí và gia hạn.
- Giao dịch: số giao dịch thành công và phần doanh thu doanh nghiệp được hưởng.
- Dùng theo mức tiêu thụ: khối lượng sử dụng có tính phí và đơn giá thực tế.
- Quảng cáo: doanh thu quảng cáo gắn với hoạt động đủ điều kiện.

Không mặc nhiên lấy toàn bộ giá trị giao dịch trên sàn làm doanh thu của sàn. Tương tự, tiền thu trước từ một hợp đồng năm không tự động là doanh thu được ghi nhận toàn bộ trong tháng thu tiền. Nhóm sản phẩm cần thống nhất với tài chính khi dùng chỉ số doanh thu chính thức.

Một công thức chuyển đổi có thể dùng:

```text
Tỷ lệ chuyển đổi trả phí trong 30 ngày từ kích hoạt
= Số người đã kích hoạt có thanh toán hợp lệ đầu tiên trong 30 ngày
  / Số người đã kích hoạt có đủ 30 ngày quan sát
```

Tỷ lệ đó khác tỷ lệ trả phí trên toàn bộ người đăng ký. Khi báo cáo “ARPU” hoặc “ARPPU”, cần ghi rõ kỳ tính, phạm vi doanh thu và nhóm người dùng được đưa vào mẫu số; không chỉ trình bày chữ viết tắt.

**Doanh thu không phải lợi nhuận.** Tăng doanh thu bằng giảm giá sâu, trả thưởng lớn hoặc phục vụ những khách hàng có chi phí hỗ trợ quá cao có thể không cải thiện tính bền vững. Bên cạnh doanh thu, cần xem chi phí phục vụ, khoản hoàn trả, tỷ lệ hủy và trải nghiệm khách hàng. Đây là các điều kiện kiểm soát, không phải lý do bỏ qua tăng trưởng.

Một sản phẩm có thể thu tiền từ tổ chức trong khi người sử dụng là nhân viên. Khi đó, activation và retention có thể phải đo ở cả cấp người dùng lẫn tài khoản tổ chức. Không lấy số người dùng làm mẫu số cho tỷ lệ khách hàng doanh nghiệp trả phí mà không giải thích sự khác biệt đơn vị.

## 4. Sản phẩm mẫu: đặc tả và báo cáo AARRR cho Ngày Rõ

Xét ứng dụng lập kế hoạch cá nhân **Ngày Rõ**. Toàn bộ số liệu sau là giả định để học cách phân tích, không phải chuẩn ngành hay mục tiêu được khuyến nghị.

Nhóm đã thống nhất:

- Acquisition được báo cáo bằng khách truy cập mới duy nhất và tài khoản mới.
- Một khách truy cập được tính chuyển đổi đăng ký nếu đăng ký trong 7 ngày từ lần truy cập đầu.
- Activation là lập kế hoạch và đánh dấu hoàn thành ít nhất một công việc trong 48 giờ từ đăng ký. Đây là định nghĩa đang được kiểm chứng với người dùng.
- Cohort kích hoạt gồm 800 người mới đạt điều kiện đó từ nhóm truy cập ban đầu.
- Retention xét hành động cốt lõi trong ngày 7–13 từ thời điểm kích hoạt của từng người.
- Trong ca này, hành động cốt lõi để xét retention là hoàn thành ít nhất một công việc trong kế hoạch do chính người dùng lập, không chỉ mở ứng dụng.
- Revenue xét thanh toán đầu tiên trong 30 ngày từ kích hoạt. Referral xét lời mời của cohort trong 30 ngày từ kích hoạt, rồi theo dõi người nhận trong 14 ngày từ lời mời đầu tiên.
- Ngày chốt dữ liệu đủ muộn để tất cả các cửa sổ trên hoàn tất. Dữ liệu đã loại tài khoản thử nghiệm và khử trùng lặp theo quy tắc thống nhất.

### Dữ liệu và cách tính

| Thành phần | Dữ liệu giả định | Chỉ số có thể kết luận |
|---|---|---|
| Acquisition | 10.000 khách truy cập mới; 2.000 người đăng ký trong cửa sổ 7 ngày | Chuyển đổi đăng ký: 2.000 / 10.000 = **20%** |
| Activation | 800 trong 2.000 người đăng ký đạt mốc giá trị trong 48 giờ | Activation: 800 / 2.000 = **40%** |
| Retention | 320 trong 800 người kích hoạt có hành động cốt lõi ở ngày 7–13 | Retention cửa sổ ngày 7–13: 320 / 800 = **40%** |
| Referral | 120 trong 800 người kích hoạt gửi ít nhất một lời mời hợp lệ | Tỷ lệ người giới thiệu: 120 / 800 = **15%** |
| Revenue | 120 trong 800 người kích hoạt thanh toán đầu tiên trong 30 ngày | Chuyển đổi trả phí: 120 / 800 = **15%** |

Giả sử 120 người trả phí đều bị tính 100.000 đồng, có 10 giao dịch được hoàn toàn bộ. Khi đó:

```text
Tổng giá trị thanh toán thành công ban đầu = 120 × 100.000 = 12.000.000 đồng
Khoản hoàn trả = 10 × 100.000 = 1.000.000 đồng
Giá trị thanh toán sau hoàn trả = 11.000.000 đồng
```

Ví dụ này chưa có dữ liệu thuế, phí, chi phí phục vụ và nguyên tắc ghi nhận doanh thu. Vì vậy, **11 triệu đồng không được gọi là lợi nhuận hoặc mặc nhiên là doanh thu kế toán**. Chỉ số “đã thanh toán lần đầu” vẫn có thể là 120 người nếu được định nghĩa theo sự kiện thanh toán thành công ban đầu; nếu muốn đo người còn giữ khoản thanh toán sau hoàn trả, phải đổi tên và định nghĩa chỉ số tương ứng.

### Đọc riêng nhánh referral

Trong các lời mời do 120 người gửi, nhóm xác định được 300 người nhận mới duy nhất hợp lệ. Có 90 người nhận đăng ký và 45 người nhận đạt activation trong 14 ngày từ lời mời đầu tiên.

```text
Chuyển đổi người nhận → đăng ký = 90 / 300 = 30%
Chuyển đổi người nhận → kích hoạt = 45 / 300 = 15%
Kích hoạt trong nhóm người nhận đã đăng ký = 45 / 90 = 50%
Người mới kích hoạt qua giới thiệu / người trong cohort nguồn
= 45 / 800 = 0,05625 người
```

Nhánh này là kết quả tiếp theo của cohort nguồn. Không tự cộng 90 người đăng ký hoặc 45 người kích hoạt vào nhóm 2.000/800 ban đầu để tính lại tỷ lệ. Họ thuộc các mốc tuyển vào khác và cần được khử trùng lặp nếu tổng hợp ở cấp toàn sản phẩm.

### Điều bảng số liệu chưa cho biết

1. Không biết trong 120 người trả phí có bao nhiêu người thuộc nhóm 320 người quay lại ngày 7–13. Hai nhóm cùng nằm trong 800 người kích hoạt nhưng có thể giao nhau một phần.
2. Không thể tính “người trả phí cuối phễu” bằng `10.000 × 20% × 40% × 40% × 15% × 15%`. Mẫu số của referral và revenue ở đây đều là cohort kích hoạt, không phải số người ở hàng liền trước.
3. Không biết 40% activation hoặc 40% retention là tốt hay xấu nếu chưa hiểu nhu cầu, phân khúc, mô hình và xu hướng qua các cohort.
4. Chưa biết thay đổi nào gây ra các kết quả. Bảng mô tả hành vi, không thay thế bằng chứng nhân quả.

### Sản phẩm bàn giao: quy tắc đo lường và nghiệm thu

Bảng chỉ số ở trên là báo cáo đầu ra. Để nhóm dữ liệu triển khai và nhóm sản phẩm nghiệm thu cùng một kết quả, kèm theo bộ quy tắc sau. Đây là thiết kế đo lường cho tình huống giả định Ngày Rõ, không phải chuẩn bắt buộc cho mọi sản phẩm. Dùng thời gian đã chuẩn hóa về UTC; ngày 0 bắt đầu tại mốc gốc của từng người, một ngày bằng 24 giờ.

| Mã | Given: điều kiện đầu vào | When: sự kiện hoặc kiểm tra | Then: kết quả phải có |
|---|---|---|---|
| AC1 | Khách mới có định danh hợp lệ và mốc truy cập đầu `t_v` | Đăng ký thành công từ `t_v` đến hết `t_v + 7 ngày` | Tính một người đăng ký; nối định danh khách với tài khoản để không đếm hai người vì đổi trạng thái đăng nhập |
| AC2 | Người mới đăng ký lúc `t_s`, không phải tài khoản thử nghiệm | Tự lập kế hoạch và hoàn thành ít nhất một việc trong kế hoạch đó từ `t_s` đến hết `t_s + 48 giờ` | Ghi một lần activation tại thời điểm đầu tiên đủ cả hai điều kiện; tạo kế hoạch tự động hoặc chỉ mở màn hình chưa đủ |
| AC3 | Người đã kích hoạt lúc `t_a` | Hoàn thành ít nhất một việc trong kế hoạch do mình lập, từ `t_a + 7 ngày`, bao gồm mốc đầu, đến trước `t_a + 14 ngày` | Tính một người retained dù có nhiều lần thực hiện; hành động đúng mốc `t_a + 14 ngày` không thuộc cửa sổ ngày 7–13 |
| AC4 | Thành viên thuộc cohort nguồn 800 người | Thực sự gửi ít nhất một lời mời hợp lệ từ `t_a` đến hết `t_a + 30 ngày` | Tính một người giới thiệu, không dùng số lần nhấn chia sẻ hoặc số tin đã gửi thay cho số người |
| AC5 | Người nhận mới hợp lệ có nhiều lời mời | Nối theo định danh người nhận và lấy lời mời hợp lệ đầu tiên làm `t_i` | Tính một người nhận; tính chuyển đổi khi người đó đăng ký rồi đạt AC2 trong tối đa 14 ngày từ `t_i`; nếu cần gán người gửi thì dùng người gửi của lời mời này |
| AC6 | Thành viên cohort nguồn có giao dịch với mã giao dịch duy nhất | Thanh toán đầu tiên thành công từ `t_a` đến hết `t_a + 30 ngày` | Tính một người thanh toán; báo cáo hoàn trả riêng, không xóa lịch sử thanh toán ban đầu hoặc gọi số tiền còn lại là lợi nhuận |
| AC7 | Một cửa sổ còn chưa kết thúc hoặc luồng dữ liệu liên quan chưa đối soát xong | Nhóm yêu cầu báo cáo kết quả cuối cùng | Gắn nhãn sơ bộ và nêu ngày chốt; chưa công bố tỷ lệ cuối cho cohort. Với lời mời phát sinh đúng mốc `t_a + 30 ngày`, nhánh referral có thể cần tới 44 ngày từ kích hoạt, chưa kể độ trễ thu thập |
| AC8 | Phân khúc không có thành viên đủ điều kiện | Tính tỷ lệ có mẫu số bằng 0 | Hiện “không áp dụng: mẫu số bằng 0”, không hiện 0%; người đọc phân biệt được thiếu cơ hội quan sát với có quan sát nhưng không thành công |

Các sự kiện trùng mã không tạo thêm người hay thêm giao dịch. Khi chưa nối được định danh một cách đáng tin cậy, báo riêng số bản ghi chưa phân giải và ảnh hưởng có thể có; không âm thầm gộp theo tên hoặc địa chỉ gần giống. Dữ liệu đến muộn làm thay đổi kết quả phải có phiên bản báo cáo và lý do điều chỉnh, tránh so hai ảnh chụp dữ liệu như hai cohort khác nhau.

**Phân tích lựa chọn thiết kế:**

1. **Chốt mốc thời gian theo từng người:** AC2 và AC3 tách thời điểm đăng ký với kích hoạt, tránh cho người kích hoạt muộn ít cơ hội được retained hơn người khác.
2. **Đếm đúng đơn vị:** AC1, AC4 và AC5 dùng người duy nhất vì một người có thể có nhiều phiên, nhiều lần gửi hoặc nhiều lời mời nhận được. Đây là điều kiện để các tỷ lệ trả lời đúng câu hỏi ban đầu.
3. **Tách nhánh thay vì ép thành phễu:** báo cáo giữ 800 người làm mẫu số cho retention, người giới thiệu và trả phí của cohort nguồn. Nhờ vậy, 45 người mới kích hoạt qua lời mời không bị đưa ngược vào cohort nguồn.
4. **Giữ riêng hành vi thanh toán và tiền sau hoàn trả:** AC6 cho phép giải thích đồng thời 120 người từng trả tiền và 11 triệu đồng còn lại, không tạo mâu thuẫn giả hoặc suy luận lợi nhuận khi thiếu chi phí.

**Nhánh ngoại lệ minh họa:** một người hoàn thành việc đúng `t_s + 48 giờ` vẫn đạt AC2, nhưng hoàn thành sau mốc đó một giây thì không đạt chỉ số activation 48 giờ; hành vi muộn vẫn được lưu để phân tích. Nếu người này quay lại đúng `t_a + 14 ngày`, sự kiện nằm ngoài AC3, dù họ vẫn là người quay lại theo một cửa sổ khác. Nếu báo cáo đang chốt ở ngày thứ 10 từ kích hoạt, kết quả retention cuối chưa sẵn sàng, không được gán những người chưa quay lại là “mất” vĩnh viễn.

## 5. Dùng AARRR để ưu tiên vấn đề và lập giả thuyết

Đừng mặc định giai đoạn có tỷ lệ thấp nhất là nơi cần đầu tư nhất. Các tỷ lệ có ý nghĩa và giới hạn tự nhiên khác nhau. Nên kết hợp mức độ đau của người dùng, quy mô nhóm bị ảnh hưởng, tác động kinh doanh, chi phí can thiệp và độ chắc chắn của bằng chứng.

| Dấu hiệu | Giả thuyết cần phân biệt | Hướng tìm hiểu trước khi chọn tính năng |
|---|---|---|
| Truy cập tăng, đăng ký không tăng tương ứng | Thu hút sai đối tượng; thông điệp không rõ; quy trình đăng ký lỗi | Phân tích theo nguồn, kiểm tra lỗi, hỏi người rời trang |
| Đăng ký tốt, activation yếu | Kỳ vọng sai; thiết lập quá khó; giá trị chưa đủ rõ; lỗi đo lường | Quan sát người mới làm việc, xem đường đi tới mốc giá trị, đối chiếu sự kiện |
| Activation tăng, retention không đổi | Mốc kích hoạt không phản ánh giá trị lặp lại; cải tiến chỉ tạo thành công một lần | Theo dõi cohort, phỏng vấn người không quay lại, kiểm tra nhịp nhu cầu |
| Retention ổn, revenue yếu | Người trả tiền khác người sử dụng; gói trả phí không phù hợp; thanh toán khó | Nghiên cứu người mua, kiểm tra ý định mua và quá trình thanh toán |
| Người gửi lời mời tăng, người nhận kích hoạt giảm | Động lực thưởng thu hút người không phù hợp; lời mời thiếu ngữ cảnh; lỗi đích đến | So sánh chất lượng người nhận và chi phí, kiểm tra gian lận và trải nghiệm lời mời |
| Revenue tăng, retention giảm | Tăng giá, ép nâng cấp hoặc bán sai kỳ vọng tạo lợi ích ngắn hạn | Xem cohort trả phí, lý do hủy, hoàn trả và khiếu nại |

### Ví dụ ưu tiên có điều kiện

Ở Ngày Rõ, tăng acquisition thêm 1.000 khách truy cập sẽ tạo thêm khoảng 80 người kích hoạt **nếu** tỷ lệ đăng ký 20% và activation 40% vẫn giữ nguyên:

```text
1.000 × 20% × 40% = 80
```

Trên nhóm 2.000 người đăng ký hiện có, tăng activation từ 40% lên 45% tạo thêm 100 người kích hoạt:

```text
2.000 × (45% − 40%) = 100
```

Đây là tính toán kịch bản, không phải dự báo được bảo đảm. Chưa thể quyết định chọn phương án thứ hai chỉ vì 100 lớn hơn 80: cần ước tính chi phí, khả năng đạt cải thiện, chất lượng người được kích hoạt thêm và ảnh hưởng retention/revenue. Tăng từ 40% lên 45% là **5 điểm phần trăm**, tương đương tăng tương đối **12,5%** so với mức ban đầu.

### Viết giả thuyết có thể bác bỏ

Một giả thuyết có ích hơn “cải thiện onboarding” là:

> Với người mới chưa biết cách lập kế hoạch, cung cấp một mẫu phù hợp mục đích ngay sau đăng ký sẽ giúp họ đạt mốc giá trị trong 48 giờ dễ hơn, vì họ không phải bắt đầu từ trang trống.

Có thể đặt:

- Chỉ số chính: activation trong 48 giờ của người mới đủ điều kiện.
- Chỉ số chẩn đoán: tỷ lệ dùng mẫu, thời gian tới giá trị, lỗi khi lưu kế hoạch.
- Điều kiện kiểm soát: retention ngày 7–13 không suy giảm đáng kể; không tăng lỗi, khiếu nại hoặc việc người dùng hoàn thành thao tác mà không hiểu kế hoạch của mình.
- Cách kiểm chứng: thử nghiệm phân nhóm phù hợp nếu đủ điều kiện; kết hợp quan sát người dùng để hiểu cơ chế tác động.

Cần chờ đủ cửa sổ retention trước khi tuyên bố cải tiến giúp tăng trưởng bền vững. Nếu chỉ thấy activation tăng, kết luận nên dừng ở activation.

## 6. Đọc theo phân khúc, vòng đời và mô hình sản phẩm

### Không để số tổng che mất vấn đề

Một thay đổi về cơ cấu nguồn thu hút có thể làm tỷ lệ toàn sản phẩm giảm dù từng nguồn không kém đi. Chẳng hạn, tỷ trọng một kênh có nhiều người đang tìm hiểu tăng lên, trong khi kênh có nhu cầu mua ngay giảm. Trước khi kết luận sản phẩm xuống chất lượng, hãy so sánh:

- Cùng một nguồn thu hút qua các cohort.
- Cùng nhu cầu hoặc trường hợp sử dụng.
- Người mới và người đã sử dụng lâu.
- Người dùng cá nhân và tổ chức nếu giá trị, chu kỳ mua khác nhau.

Phân khúc cần đủ cơ sở và đủ dữ liệu. Chia quá nhỏ rồi chọn nhóm có kết quả đẹp nhất dễ tạo ra kết luận ngẫu nhiên.

### Không buộc mọi sản phẩm vào cùng một phễu

- **B2B cộng tác:** cá nhân có thể đăng ký nhưng tài khoản tổ chức chỉ kích hoạt khi một nhóm phối hợp thành công. Người quyết định mua có thể không dùng thường xuyên.
- **Sàn hai phía:** cần xem acquisition, activation và retention của từng phía; thu hút thêm cầu trong khi cung không đáp ứng có thể làm trải nghiệm tệ hơn.
- **Sản phẩm có nhu cầu theo đợt:** một người hoàn thành công việc rồi không quay lại ngay chưa chắc là thất bại. Cần đo họ có quay lại khi nhu cầu phát sinh tiếp hay không.
- **Sản phẩm trả trước:** revenue có thể xuất hiện trước activation. Thu được tiền không thay thế việc chứng minh khách hàng thực sự nhận giá trị.

Sơ đồ hành trình nên phản ánh cách sản phẩm hoạt động, không ép hành vi thực tế khớp thứ tự chữ cái.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| “Acquisition là việc của marketing, retention là việc của sản phẩm” nên hai nhóm tối ưu riêng | Nguyên nhân thường cắt ngang bộ phận: lời hứa lúc thu hút ảnh hưởng activation và retention; độ tin cậy sản phẩm ảnh hưởng giới thiệu và chi phí thu hút sau này | Cùng xem cohort theo nguồn đến và đối chiếu lời hứa với trải nghiệm đầu; giao chung một vấn đề người dùng thay vì chỉ giao mỗi nhóm một con số |
| Đổi activation thành bước dễ nhất để tăng tỷ lệ, hoặc tăng thưởng để có nhiều lời mời hơn | Mốc đo mất liên hệ với giá trị; referral có thể thu hút người không phù hợp hoặc gian lận dù số lượng tăng | Giữ phiên bản định nghĩa cũ để so sánh; đo song song mốc giá trị, retention và chất lượng người nhận, không tuyên bố cải thiện chỉ từ mốc mới |
| “Retention tăng sau bản phát hành, vậy bản phát hành gây ra tăng trưởng” | Nguồn khách, mùa vụ, giá, chất lượng dữ liệu hoặc độ chín cohort có thể thay đổi; so sánh trước–sau chưa chứng minh nhân quả | Kiểm tra cùng định nghĩa và cohort đã chín, phân tích nguồn khách; thiết kế thử nghiệm có nhóm đối chứng phù hợp trước khi quy tác động cho tính năng |
| Dùng mọi lần mở ứng dụng làm retention tốt | Người dùng có thể quay lại vì việc chưa xong, lỗi hoặc phải kiểm tra trạng thái nhiều lần | Định nghĩa hành vi hoàn thành mục tiêu; tách mở ứng dụng với hoàn thành việc và hỏi người quay lại có nhận thêm giá trị không |
| Gọi một kênh là miễn phí vì không mua quảng cáo | Nội dung, hỗ trợ, đối tác và vận hành vẫn tiêu tốn nguồn lực; việc bỏ chi phí khiến so sánh kênh sai lệch | Ghi rõ khoản chi phí được tính và cùng kỳ quan sát; phân biệt chi phí trên lượt tải, đăng ký, kích hoạt với CAC theo khách trả phí |
| Tự lấy danh bạ hoặc gửi tin thay người dùng vì muốn tăng referral | Bỏ qua sự đồng ý làm lộ thông tin, tạo tin không mong muốn và phá hỏng lòng tin | Chỉ gửi sau hành động chủ đích, cho xem người nhận và nội dung trước khi gửi; không bắt buộc mở danh bạ và theo dõi khiếu nại cùng chất lượng người mới |

## Bài thực hành

Các bài dưới đây độc lập, dùng số liệu giả định riêng. Không cộng các cohort giữa các bài; không xem tỷ lệ trong đề là chuẩn ngành.

### Bài 1. Tính và đọc bảng AARRR của công cụ cộng tác

Một công cụ cộng tác giả định báo cáo một cohort đã quan sát đủ các cửa sổ sau:

- 5.000 khách truy cập mới; 1.000 người trong số đó đăng ký trong 7 ngày.
- 300 người đăng ký đạt mốc kích hoạt “một thành viên khác phản hồi vào công việc đầu tiên” trong 7 ngày từ đăng ký.
- 120 trong 300 người kích hoạt có hành động cộng tác cốt lõi trong ngày 14–20 từ kích hoạt.
- 60 trong 300 người kích hoạt gửi ít nhất một lời mời giới thiệu cho người ngoài tổ chức đang sử dụng. Các lời mời tiếp cận 150 người nhận mới duy nhất hợp lệ; 30 người nhận kích hoạt trong 14 ngày từ lời mời đầu tiên.
- 45 trong 300 người kích hoạt phát sinh thanh toán đầu tiên trong 30 ngày. Dữ liệu này đo theo người dùng và mô hình thu phí theo cá nhân, không phải hợp đồng cấp tổ chức.

Hãy thực hiện:

1. Tính chuyển đổi đăng ký, activation, retention, tỷ lệ người giới thiệu, chuyển đổi người nhận sang kích hoạt và chuyển đổi trả phí.
2. Giải thích vì sao không nhân tất cả các tỷ lệ đó để tính số người trả phí.
3. Chọn một vấn đề ưu tiên tìm hiểu và nêu giả thuyết, thay vì kết luận ngay một tính năng cần xây.
4. Nếu nhóm đổi mốc activation thành “tạo công việc đầu tiên” rồi tỷ lệ tăng, cần kiểm tra gì trước khi gọi đó là cải thiện sản phẩm?

### Bài 2. Cửa sổ retention chưa chín và hành vi ngoài định nghĩa

Một ứng dụng ghi chép có 400 người cùng kích hoạt tại `T0`. Retention yêu cầu tạo ghi chú có nội dung trong cửa sổ từ `T0 + 7 ngày`, bao gồm mốc đầu, đến trước `T0 + 14 ngày`. Dữ liệu không có lỗi hoặc trễ và các nhóm sau không trùng nhau:

- 90 người tạo ghi chú trong ngày 7–9.
- 20 người chỉ tạo ghi chú trong ngày 12.
- 30 người chỉ tạo ghi chú trong ngày 2.
- 25 người chỉ mở ứng dụng trong ngày 8, không tạo ghi chú.
- Những người còn lại không có hành động cốt lõi trong cửa sổ.

Báo cáo sơ bộ được lấy tại `T0 + 10 ngày`; báo cáo cuối lấy tại `T0 + 15 ngày`. Hãy xuất hai dòng báo cáo gồm tử số, mẫu số, tỷ lệ và nhãn trạng thái; nêu mốc sớm nhất có thể công bố kết quả cuối. Giải thích việc đưa hoặc loại nhóm 30 và 25 người.

### Bài 3. Khử trùng lặp và đọc chất lượng referral

Một dịch vụ có cohort 1.000 người kích hoạt, đã đủ thời gian quan sát. Trong 30 ngày từ kích hoạt, 120 người nhấn chia sẻ nhưng chỉ 80 người thực sự gửi ít nhất một lời mời hợp lệ. Dữ liệu đã nối định danh cho thấy tổng cộng 200 người nhận duy nhất, trong đó 30 người đã dùng dịch vụ từ trước và 10 tài khoản thử nghiệm; hai nhóm loại trừ không trùng nhau. Trong số người nhận mới hợp lệ còn lại, 48 người đăng ký và 24 người đạt mốc activation trong 48 giờ từ đăng ký, đồng thời không quá 14 ngày từ lời mời đầu tiên.

Yêu cầu đầu ra:

1. Tính tỷ lệ người giới thiệu, tỷ lệ người nhận hợp lệ đăng ký, tỷ lệ người nhận hợp lệ kích hoạt và số người mới kích hoạt trên mỗi người trong cohort nguồn.
2. Viết quy tắc khi một người nhận được lời mời từ hai người gửi để không nhân đôi kết quả.
3. Nêu một kết luận có thể và một kết luận chưa thể rút ra về chương trình giới thiệu.

### Bài 4. Thiết kế hợp đồng đo lường và giả thuyết ưu tiên

Một công cụ quản lý dự án thu phí theo workspace có 100 workspace mới đăng ký. Tất cả đã được quan sát đủ 30 ngày từ đăng ký, các sự kiện đã được đối soát:

- 65 workspace tạo dự án đầu trong 7 ngày; 40 trong số đó có thêm đồng nghiệp phản hồi công việc trong cùng 7 ngày.
- Trong 40 workspace có phản hồi, 28 workspace tiếp tục có hành động cộng tác cốt lõi trong ngày 14–20 tính từ lần phản hồi đầu tiên.
- 12 trong 100 workspace thanh toán lần đầu trong 30 ngày từ đăng ký; chưa có dữ liệu giao nhau giữa nhóm trả phí và nhóm có phản hồi.
- 20 trong 60 workspace chưa đạt phản hồi gửi yêu cầu hỗ trợ “không biết mời đồng nghiệp”.
- Chưa thu thập số khách truy cập trước đăng ký hoặc người nhận giới thiệu ngoài tổ chức.

Hãy bàn giao: **(a)** bảng năm dòng AARRR với đơn vị và mốc thời gian, ghi rõ chỗ thiếu dữ liệu; **(b)** chọn mốc activation là tạo dự án hay có đồng nghiệp phản hồi và nêu lý do; **(c)** một giả thuyết có thể bác bỏ và cách kiểm chứng; **(d)** hai điều kiện kiểm soát và một quy tắc xử lý cohort chưa chín. Không suy diễn lời mời đồng nghiệp nội bộ thành referral thu hút tổ chức mới.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

1. Chuyển đổi đăng ký: `1.000 / 5.000 = 20%`. Activation: `300 / 1.000 = 30%`. Retention ngày 14–20: `120 / 300 = 40%`. Tỷ lệ người giới thiệu: `60 / 300 = 20%`. Người nhận sang kích hoạt: `30 / 150 = 20%`. Chuyển đổi trả phí: `45 / 300 = 15%`.
2. Các tỷ lệ không hình thành một chuỗi mẫu số lồng nhau. Đặc biệt, trả phí được tính trên 300 người kích hoạt, không phải trên 60 người giới thiệu hoặc 30 người mới đến qua lời mời. Các cửa sổ cũng mô tả các nhánh hành vi khác nhau.
3. Có thể ưu tiên tìm hiểu activation nếu có bằng chứng người mới khó mời đồng nghiệp hoặc không hiểu cách cộng tác. Giả thuyết ví dụ: “Người tạo công việc đầu tiên chưa hiểu lợi ích đối với đồng nghiệp nên khó có phản hồi”. Cần quan sát người mới và kiểm tra hành trình lời mời để phân biệt giả thuyết này với lỗi thông báo, thiếu nhu cầu hoặc đối tượng không phù hợp. Chỉ bảng tỷ lệ chưa đủ để chứng minh nút thắt quan trọng nhất.
4. Cần xem đây chỉ là đổi thước đo hay có thay đổi trải nghiệm thực; so sánh khả năng dự báo giá trị tiếp theo, nghiên cứu người dùng, retention và hành vi cộng tác. Không nối trực tiếp hai chuỗi tỷ lệ dùng định nghĩa khác nhau như thể chúng hoàn toàn tương đương.

### Bài 2

- Tại `T0 + 10 ngày`: `90 / 400 = 22,5%`, nhãn **sơ bộ, cửa sổ chưa kết thúc**. Đây là số quan sát được đến ngày chốt, không phải kết quả retention cuối.
- Tại `T0 + 15 ngày`: `(90 + 20) / 400 = 27,5%`, nhãn **kết quả cuối** theo định nghĩa đề bài. Mốc sớm nhất là `T0 + 14 ngày`, vì cửa sổ kết thúc ngay trước mốc này và đề đã bảo đảm không có độ trễ dữ liệu.
- Không tính 30 người chỉ hành động ngày 2 vì ngoài cửa sổ. Không tính 25 người chỉ mở ứng dụng vì sai hành vi thành công. Cả hai nhóm vẫn nằm trong mẫu số 400; loại họ khỏi mẫu số sẽ làm tỷ lệ cao giả tạo.

### Bài 3

1. Người giới thiệu: `80 / 1.000 = 8%`. Mẫu số người nhận hợp lệ: `200 − 30 − 10 = 160`. Người nhận đăng ký: `48 / 160 = 30%`; người nhận kích hoạt: `24 / 160 = 15%`; đầu ra kích hoạt trên mỗi người trong cohort nguồn: `24 / 1.000 = 0,024 người`. Không dùng 120 người nhấn chia sẻ vì chưa phải tất cả đều gửi lời mời.
2. Nối theo định danh người nhận, đếm một lần, lấy lời mời hợp lệ đầu tiên làm mốc cửa sổ; nếu cần gán kết quả cho người gửi thì gán theo lời mời đó. Đây là quy tắc phân bổ cần công bố trước, không phải bằng chứng người gửi đầu tiên tạo ra toàn bộ tác động.
3. Có thể kết luận dữ liệu quan sát được có 24 người mới đạt activation qua nhánh giới thiệu đủ điều kiện. Chưa thể kết luận chương trình tạo thêm đúng 24 người so với khi không có chương trình, hoặc sản phẩm sẽ tự tăng trưởng bền vững; còn thiếu đối chứng, nhịp vòng giới thiệu, chi phí và chất lượng duy trì sau đó.

### Bài 4

Một bảng bàn giao hợp lý:

| Thành phần | Định nghĩa và kết quả ban đầu |
|---|---|
| Acquisition | 100 workspace mới đăng ký trong cohort; chưa tính được tỷ lệ từ khách truy cập vì thiếu mẫu số trước đăng ký |
| Activation | Có đồng nghiệp phản hồi công việc trong 7 ngày từ đăng ký: `40 / 100 = 40%` |
| Retention | Trong workspace kích hoạt, có cộng tác cốt lõi ở ngày 14–20 từ phản hồi đầu: `28 / 40 = 70%` |
| Referral | Chưa đủ dữ liệu người nhận ngoài tổ chức và kết quả của họ; lời mời đồng nghiệp nội bộ chỉ phục vụ luồng cộng tác hiện có |
| Revenue | Chuyển đổi thanh toán đầu trong 30 ngày từ đăng ký: `12 / 100 = 12%`; chưa biết doanh thu tiền tệ, hoàn trả hoặc trả phí trên nhóm đã kích hoạt |

Chọn **có đồng nghiệp phản hồi** làm mốc activation ứng viên vì giá trị cốt lõi là cộng tác, không chỉ tạo một cấu trúc trống. Tỷ lệ tạo dự án `65 / 100 = 65%` là chỉ số chẩn đoán; vẫn phải kiểm chứng mốc phản hồi bằng nghiên cứu giá trị thực và hành vi tiếp theo. Không tính `12 / 40` vì đề chưa xác nhận 12 workspace trả phí nằm trong nhóm 40.

Giả thuyết: hướng dẫn lời mời có ngữ cảnh ngay khi tạo dự án giúp người mới biết mời ai và để làm gì, nên tăng tỷ lệ workspace có phản hồi trong 7 ngày. 20 yêu cầu hỗ trợ cho thấy một hướng tìm hiểu, chưa chứng minh mọi thất bại đều do lời mời. Quan sát người mới trước, sau đó phân nhóm ngẫu nhiên ở cấp workspace nếu đủ điều kiện và tránh một workspace thấy cả hai trải nghiệm. Chốt trước tiêu chí đánh giá và thời gian quan sát; không hứa mức tăng khi chưa có căn cứ.

Hai điều kiện kiểm soát: retention cộng tác ngày 14–20 không suy giảm quá ngưỡng có ý nghĩa thực tế đã thống nhất trước; tỷ lệ người nhận báo lời mời không mong muốn không vượt ngưỡng an toàn đã chốt. Với mẫu nhỏ, kết quả chưa đủ chắc thì kéo dài thu thập chứ không tự gọi là chiến thắng. Cohort chỉ chốt retention khi mọi workspace đủ cửa sổ từ mốc phản hồi, không coi phần chưa quan sát là thất bại. Những workspace chưa kích hoạt vẫn phải được báo cáo trong chỉ số activation từ đăng ký, tránh chỉ nhìn retention có điều kiện rồi bỏ qua vấn đề đầu hành trình.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao nhiều lần `app_open` không tự chứng minh activation hoặc retention có giá trị?
2. Tìm thấy tương quan giữa một hành động ban đầu và retention cao có đủ để bắt mọi người làm hành động đó không? Vì sao?
3. Điều gì có thể khiến MAU tăng trong khi retention của từng cohort giảm?
4. NPS cao hoặc người dùng nói “sẽ giới thiệu” đã đủ bằng chứng referral chưa?
5. Một sàn có tổng giá trị giao dịch một tỷ đồng có được gọi ngay đó là doanh thu hoặc lợi nhuận không?
6. Vì sao không mặc định ưu tiên thành phần AARRR có tỷ lệ thấp nhất?
7. Khác biệt giữa nguồn thu hút người dùng lần đầu và nguồn của phiên hiện tại ảnh hưởng thế nào tới báo cáo acquisition?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. `app_open` chỉ ghi nhận mở ứng dụng. Người dùng có thể chưa nhận giá trị đầu tiên hoặc quay lại vì lỗi; phải đối chiếu với hành động hoàn thành mục tiêu và nhịp nhu cầu.
2. Chưa đủ. Người có động lực mạnh có thể vừa làm hành động đó vừa có retention cao; ép hành động không bảo đảm tạo giá trị. Cần nghiên cứu cơ chế và thử nghiệm can thiệp phù hợp để kiểm chứng.
3. Acquisition lớn có thể liên tục bổ sung người mới vào MAU, che việc mỗi cohort cũ rời đi nhanh hơn. So MAU với bảng cohort cùng định nghĩa mới tách được hai hiện tượng.
4. Chưa đủ vì đây là thái độ hoặc ý định. Cần theo dõi lời mời thực sự và người nhận mới hợp lệ, sau đó xem họ có đăng ký, kích hoạt và tiếp tục nhận giá trị không.
5. Không. Tổng giá trị giao dịch của sàn khác phần doanh thu doanh nghiệp được hưởng; lợi nhuận còn cần chi phí và quy tắc ghi nhận. Hoàn trả cũng phải được xử lý rõ thay vì cộng toàn bộ dòng tiền thu ban đầu.
6. Mỗi tỷ lệ có mẫu số, giới hạn tự nhiên và ý nghĩa khác nhau. Phải cân nhắc vấn đề người dùng, quy mô ảnh hưởng, chi phí, tác động kinh doanh và độ chắc chắn thay vì so độ lớn của các phần trăm không tương đương.
7. Một người có thể được thu hút từ tìm kiếm rồi quay lại qua liên kết email. Nguồn đầu tiên giúp phân tích người mới; nguồn phiên giúp phân tích từng lần quay lại. Trộn hai phạm vi có thể gán nhầm kết quả cho kênh acquisition và đếm phiên thành người.

</details>

## Checklist nghiệm thu

- [ ] Mỗi thành phần AARRR có câu hỏi kinh doanh và hành vi giá trị cụ thể, không dùng một sự kiện dễ đếm cho tất cả các mục.
- [ ] Mọi chỉ số có đơn vị, nhóm đủ điều kiện, tử số và mẫu số; không trộn người, phiên, workspace hoặc giao dịch.
- [ ] Mốc bắt đầu, múi giờ, độ dài cửa sổ và quy tắc bao gồm hoặc loại mốc biên được ghi đủ để hai người tính ra cùng kết quả.
- [ ] Cohort đã đủ thời gian và dữ liệu đã đối soát; báo cáo chưa chín có nhãn sơ bộ, ngày chốt và thời điểm kiểm tra tiếp.
- [ ] Người nhận referral, định danh khách và giao dịch đã có quy tắc khử trùng lặp, loại thử nghiệm và xử lý bản ghi chưa phân giải.
- [ ] Retention đòi hỏi hành động cốt lõi theo nhịp nhu cầu, không thay bằng số mở ứng dụng hoặc MAU.
- [ ] Referral đo gửi thực sự và kết quả người nhận mới; có sự đồng ý, không tự lấy danh bạ hoặc gửi tin không có chủ đích từ người dùng.
- [ ] Thanh toán, hoàn trả, doanh thu và lợi nhuận được gắn đúng nhãn; không dùng giá trị giao dịch toàn sàn thay cho doanh thu của sàn.
- [ ] Các nhánh không bị nhân tỷ lệ sai hoặc cộng ngược người mới vào cohort nguồn; mẫu số 0 được hiển thị không áp dụng.
- [ ] Đề xuất ưu tiên có giả thuyết, cách kiểm chứng và điều kiện kiểm soát; kết luận mô tả không bị viết thành tuyên bố nhân quả.

## Ghi nhớ để sử dụng trong công việc

**Acquisition** đưa người phù hợp đến. **Activation** cho thấy họ trải nghiệm giá trị đầu tiên. **Retention** cho thấy giá trị tiếp tục xuất hiện. **Referral** cho thấy người dùng hiện tại góp phần đưa người khác đến. **Revenue** cho thấy cơ chế thu lại giá trị kinh tế.

Khi một chỉ số thay đổi, ba câu hỏi quan trọng nhất là: **định nghĩa có nhất quán không, nhóm người dùng có tương đương không và bằng chứng nào giải thích nguyên nhân?** Trả lời được ba câu hỏi đó mới biến AARRR từ một bảng đếm thành công cụ chọn vấn đề, kiểm chứng giả thuyết và điều chỉnh hướng phát triển sản phẩm.

## Tài liệu tham khảo

1. [Amplitude: AARRR, Come Aboard the Pirate Metrics Framework](https://amplitude.com/blog/pirate-metrics-framework). Tra cứu tổng quan acquisition, activation, retention, referral và revenue cùng cách chọn nhóm chỉ số cho tăng trưởng sản phẩm.
2. [Mixpanel Documentation: Retention](https://docs.mixpanel.com/docs/reports/retention). Tra cứu sự kiện bắt đầu, hành vi quay lại, cách đo tỷ lệ hoặc số người và phân nhóm trong báo cáo retention.
3. [Google Analytics Help: User acquisition report vs. Traffic acquisition report](https://support.google.com/analytics/answer/14731736?hl=en). Tra cứu sự khác biệt giữa phạm vi người mới và phiên truy cập khi đọc nguồn thu hút; tránh trộn đơn vị và nguồn phân bổ.
