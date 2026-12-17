# Phân tích cohort theo thời điểm gia nhập và hành vi cốt lõi

> **Trọng tâm bài học:** Kết hợp cohort theo thời điểm gia nhập với hành vi cốt lõi để so sánh khả năng quay lại ở cùng tuổi sử dụng và phát hiện thay đổi cơ cấu người dùng. **Nguyên tắc cốt lõi:** Chốt trước định nghĩa thành viên, cửa sổ hành vi và mẫu số; chỉ so ô đủ thời gian quan sát, đồng thời không biến mối liên hệ hành vi thành kết luận nhân quả.

## Mục tiêu học tập

- Định nghĩa cohort theo thời điểm gia nhập và nhóm hành vi theo một cửa sổ quan sát cố định.
- Tính tỷ lệ quay lại với tử số, mẫu số và điều kiện đủ tuổi rõ ràng.
- Đọc bảng cohort mà không nhầm dữ liệu chưa quan sát được với tỷ lệ bằng không.
- Chuyển khác biệt giữa các nhóm thành giả thuyết sản phẩm có thể kiểm chứng.

Khi số người dùng quay lại tăng, sản phẩm có thể đang tạo ra nhiều giá trị hơn. Nhưng tổng số này cũng có thể tăng chỉ vì tuần vừa rồi có thêm nhiều người đăng ký. Phân tích cohort giúp tách ảnh hưởng của lượng người dùng mới khỏi khả năng duy trì hành vi theo thời gian.

Trong quản lý sản phẩm, phân tích này phục vụ một chuỗi quyết định: xác định ai đang gặp khó khăn, tìm giả thuyết về giá trị họ chưa nhận được, ưu tiên thay đổi, rồi theo dõi những nhóm gia nhập sau thay đổi. Kết quả phân tích là bằng chứng để định hướng khám phá hoặc thử nghiệm, không tự động chứng minh nguyên nhân.

## 1. Cohort giúp trả lời câu hỏi nào?

**Cohort** là một nhóm đối tượng được xác định bằng một điều kiện chung, thường gắn với một thời điểm bắt đầu. Ví dụ: những người đăng ký trong cùng một tuần hoặc những tài khoản bắt đầu dùng gói trả phí trong cùng một tháng.

Điểm quan trọng không chỉ là chia nhóm. Ta còn theo dõi từng nhóm ở **cùng độ tuổi kể từ mốc bắt đầu**. Tuần thứ hai của người mới gia nhập được so sánh với tuần thứ hai của nhóm gia nhập trước đó, thay vì so hai nhóm đang ở hai giai đoạn sử dụng khác nhau.

| Câu hỏi | Góc nhìn phù hợp | Điều dễ bị bỏ sót |
|---|---|---|
| Tuần này có bao nhiêu người hoàn thành công việc? | Chỉ số theo lịch | Người mới và người cũ đang trộn vào nhau |
| Trong số người đăng ký tuần trước, bao nhiêu người hoàn thành công việc ở tuần sử dụng thứ hai? | Cohort theo thời điểm gia nhập | Cần chờ đủ thời gian quan sát |
| Người hoàn thành nhiều công việc trong tuần đầu có quay lại nhiều hơn không? | Cohort thời gian kết hợp phân nhóm hành vi sớm | Hai nhóm có thể vốn khác nhau về nhu cầu |
| Người dùng thường bỏ ở bước nào trong luồng tạo kế hoạch? | Phễu chuyển đổi | Không cho biết họ có duy trì giá trị ở các tuần sau hay không |

Một **phân khúc** như “người đang dùng gói nâng cao” có thể thay đổi thành viên mỗi ngày. Một cohort được dùng để theo dõi dọc cần có quy tắc thành viên ổn định theo định nghĩa đã chốt. Nếu muốn phân nhóm theo hành vi thay đổi từng tuần, phải coi đó là một phân tích khác và ghi rõ thời điểm gán nhóm.

Cohort không nhất thiết là người dùng cá nhân. Với sản phẩm cộng tác, đơn vị thích hợp có thể là nhóm làm việc hoặc doanh nghiệp. Không lấy số sự kiện của cả doanh nghiệp chia cho số người đăng ký rồi gọi kết quả đó là tỷ lệ giữ chân người dùng.

## 2. Bắt đầu từ quyết định sản phẩm, không bắt đầu từ bảng màu

Giả sử một ứng dụng lập kế hoạch công việc cá nhân muốn biết liệu trải nghiệm tuần đầu có giúp người dùng hình thành thói quen hoàn thành công việc hay không. Đây là ví dụ giả định xuyên suốt bài học, không phải dữ liệu thực tế hay chuẩn chung của thị trường.

Nhóm sản phẩm có thể đưa ra câu hỏi:

> Trong những người đăng ký cùng tuần, nhóm đã lập kế hoạch và hoàn thành ít nhất ba công việc riêng biệt trong bảy ngày đầu có tiếp tục hoàn thành công việc ở các tuần sau nhiều hơn không?

Câu hỏi này gắn với giá trị dự kiến của sản phẩm: hỗ trợ thực hiện công việc, không chỉ tăng số lần mở ứng dụng. Nếu phát hiện khoảng cách lớn, nhóm có cơ sở tìm hiểu những trở ngại trước lần nhận giá trị đầu tiên. Họ chưa có cơ sở kết luận rằng ép mọi người hoàn thành ba công việc sẽ làm tăng giữ chân.

Trước khi trích xuất dữ liệu, viết một đặc tả ngắn:

| Thành phần | Định nghĩa trong ví dụ |
|---|---|
| Đơn vị phân tích | Một người dùng hợp lệ, nhận diện bằng `user_id` ổn định |
| Sự kiện gia nhập | Lần đăng ký thành công đầu tiên, lưu tại `signup_at` |
| Cohort thời gian | Tuần đăng ký theo UTC, bắt đầu vào thứ Hai |
| Cửa sổ hành vi sớm | Bảy ngày liên tục đầu tiên kể từ `signup_at` |
| Nhóm đạt ngưỡng sớm | Có ít nhất một `plan_published` và hoàn thành ít nhất ba `task_id` khác nhau trong cửa sổ sớm |
| Nhóm chưa đạt ngưỡng sớm | Những người còn lại trong cùng cohort, sau khi đã quan sát đủ bảy ngày |
| Hành vi quay lại | Có ít nhất một lần hoàn thành công việc hợp lệ trong cửa sổ tuần đang đo |
| Loại trừ | Tài khoản kiểm thử, tài khoản nội bộ và lưu lượng đã được xác định là tự động theo quy tắc có trước |
| Thời điểm chốt dữ liệu | Một mốc `as_of` cố định, kèm quy tắc xử lý sự kiện đến muộn |

Ngưỡng “ba công việc” ở đây chỉ là giả thuyết học tập. Đội sản phẩm cần dựa vào nghiên cứu người dùng và phân tích thực tế để chọn hành vi đại diện cho giá trị. Không mặc định ngưỡng tạo ra chênh lệch giữ chân lớn nhất là ngưỡng tốt nhất.

Nếu sản phẩm chỉ được dùng khi phát sinh một nhu cầu hàng tháng, tỷ lệ quay lại hằng tuần có thể đánh giá sai thành công. Chu kỳ đo phải tương thích với tần suất nhu cầu và giá trị mà sản phẩm định cung cấp.

## 3. Hai trục của phân tích: thời điểm gia nhập và hành vi cốt lõi

### 3.1. Chọn mốc gia nhập đúng với câu hỏi

Các mốc sau không thay thế cho nhau:

- **Đăng ký lần đầu:** phù hợp khi đánh giá toàn bộ hành trình từ người mới đến duy trì sử dụng. Người đăng ký nhưng không thực hiện hành vi tiếp theo vẫn thuộc mẫu số.
- **Lần đầu nhận giá trị:** phù hợp khi nghiên cứu khả năng tiếp tục sử dụng sau khi đã nhận giá trị. Những người chưa đạt mốc này không nằm trong cohort đó.
- **Bắt đầu trả phí:** phù hợp với câu hỏi về duy trì khách hàng trả phí hoặc doanh thu.

Nếu đổi từ cohort đăng ký sang cohort đã hoàn thành công việc đầu tiên, tỷ lệ quay lại có thể tăng vì đã loại một nhóm chưa nhận được giá trị. Đó là thay đổi dân số phân tích, không nhất thiết là cải thiện sản phẩm.

Với người có nhiều thiết bị hoặc từng dùng ẩn danh, cần có quy tắc hợp nhất định danh. Nếu cùng một người được tính như hai người mới, cả quy mô cohort lẫn tỷ lệ quay lại đều có thể sai. Khi chỉ quan sát được dữ liệu từ một ngày nhất định, “lần đầu thấy trong dữ liệu” cũng chưa chắc là “lần đầu gia nhập sản phẩm”.

### 3.2. Chọn hành vi cốt lõi có ý nghĩa với giá trị

Một sự kiện dễ đo chưa chắc là hành vi cốt lõi. `app_open` có thể phản ánh thông báo, thao tác nhầm hoặc tò mò. `task_completed` gần hơn với giá trị của ứng dụng trong ví dụ, nhưng vẫn cần kiểm tra người dùng có thực sự thấy công việc được hoàn thành hữu ích hay không.

Một định nghĩa tốt cần trả lời:

1. Hành động nào cho thấy người dùng tiến gần mục tiêu của họ?
2. Khi nào hành động được tính là thành công?
3. Một lần gửi lại hoặc đồng bộ lại có bị tính thành nhiều lần không?
4. Có thể tạo số đẹp bằng hành động ít giá trị không?
5. Định nghĩa này có giữ nguyên giữa các phiên bản và nền tảng không?

Trong ví dụ, việc đánh dấu hoàn thành rồi mở lại cùng một công việc không tạo thêm một công việc riêng biệt cho ngưỡng ba công việc. Cần phân biệt số sự kiện với số đối tượng thực sự hoàn thành.

### 3.3. Cố định nhóm hành vi sau một cửa sổ chung

Với từng người, đợi hết bảy ngày đầu mới gán “đạt ngưỡng sớm” hoặc “chưa đạt ngưỡng sớm”. Sau đó giữ nguyên nhãn này khi phân tích tuần thứ hai, thứ ba và các tuần tiếp theo.

Không được lấy những người “đã từng đạt ngưỡng tại bất kỳ thời điểm nào” rồi dùng chính nhãn đó để so tỷ lệ quay lại ở những tuần trước. Cách làm ấy đưa thông tin tương lai vào phân nhóm: người tiếp tục sử dụng lâu có nhiều cơ hội đạt ngưỡng hơn. Kết quả có thể khiến hành vi trông như một nguyên nhân giữ chân, trong khi một phần chênh lệch đến từ cách chọn nhóm.

Người chưa có đủ bảy ngày quan sát mang trạng thái **chưa phân loại**, không phải “chưa đạt ngưỡng”. Hai nhóm chỉ có thể so sánh công bằng khi cùng có cơ hội hoàn thành cửa sổ hành vi sớm.

## 4. Định nghĩa thời gian và tỷ lệ quay lại chính xác

### 4.1. Tách tuần trên lịch khỏi tuần tuổi của người dùng

Tuần đăng ký dùng để xếp hàng trong bảng cohort. Tuần tuổi dùng để xếp cột.

Trong bài này, các cửa sổ tuổi được định nghĩa theo thời gian thực đã trôi qua:

```text
Tuần tuổi 0: [signup_at,             signup_at + 7 ngày)
Tuần tuổi 1: [signup_at + 7 ngày,    signup_at + 14 ngày)
Tuần tuổi 2: [signup_at + 14 ngày,   signup_at + 21 ngày)
Tuần tuổi 3: [signup_at + 21 ngày,   signup_at + 28 ngày)
```

Dấu `[` nghĩa là lấy thời điểm đầu; dấu `)` nghĩa là không lấy thời điểm cuối. Một sự kiện đúng tại `signup_at + 7 ngày` thuộc tuần tuổi 1, không thuộc cả hai tuần. Một ngày ở đây là 24 giờ; mọi thời điểm được chuẩn hóa về UTC.

Người đăng ký sáng thứ Hai và người đăng ký tối Chủ nhật trong cùng cohort lịch đều có đủ bảy ngày đầu của riêng mình. Nếu thay bằng “phần còn lại của tuần đăng ký”, hai người sẽ có thời gian để đạt ngưỡng rất khác nhau.

Có thể dùng tuần lịch để đo hành vi nếu câu hỏi kinh doanh cần cách đó, nhưng phải đặt tên khác, ghi rõ quy tắc và không trộn với số liệu theo tuổi.

Khi cấu hình công cụ, cần đối chiếu lại đặc tả thời gian. Tài liệu Amplitude phân biệt cửa sổ thời gian trôi qua với ngày lịch; GA4 Cohort exploration mô tả tuần lịch từ Chủ nhật đến thứ Bảy, không phải bảy ngày liên tục neo vào từng người. Vì vậy, không mặc định một báo cáo có nhãn “weekly retention” sẽ tái tạo đúng bảng trong bài. Tra cứu [thời gian trong Amplitude](https://www.amplitude.com/docs/analytics/charts/retention-analysis/retention-analysis-time) và [cấu hình cohort của GA4](https://support.google.com/analytics/answer/9670133?hl=en) trước khi đối soát.

### 4.2. Công thức với mẫu số cố định

Gọi:

- `C`: tập người thuộc một cohort thời gian đã xác định.
- `G`: một nhóm hành vi trong cohort đó; có thể là toàn bộ cohort.
- `R(u, k)`: bằng 1 nếu người `u` có ít nhất một hành vi cốt lõi hợp lệ ở tuần tuổi `k`, ngược lại bằng 0.

Khi tất cả thành viên của `C ∩ G` đã được quan sát hết tuần tuổi `k`:

```text
Tỷ lệ quay lại ở tuần tuổi k
= Số người thuộc C ∩ G có R(u, k) = 1 / Tổng số người thuộc C ∩ G
```

Mỗi người chỉ được tính một lần trong tử số của một tuần, dù họ hoàn thành một hay nhiều công việc. Mẫu số không giảm chỉ vì một người đã ngừng sử dụng. Nếu cứ bỏ những người ngừng dùng khỏi mẫu số, tỷ lệ sẽ che mất chính vấn đề cần phát hiện.

Số lượng công việc hoàn thành mỗi người là một chỉ số cường độ khác. Nó có thể bổ trợ cho tỷ lệ quay lại, nhưng không thể thay thế tỷ lệ này mà vẫn giữ nguyên cách diễn giải.

### 4.3. Chọn một biến thể retention rồi giữ nhất quán

| Biến thể | Câu hỏi được trả lời | Lưu ý |
|---|---|---|
| Quay lại đúng cửa sổ | Có thực hiện hành vi trong tuần tuổi `k` không? | Đây là cách dùng trong bài |
| Quay lại trong mọi cửa sổ đến `k` | Có duy trì liên tục, không bỏ tuần nào từ tuần 1 đến tuần `k` không? | Điều kiện chặt hơn; người quay lại sau một tuần nghỉ vẫn không đạt |
| Quay lại từ mốc `k` trở đi | Có hành vi tại hoặc sau mốc tuổi đã chọn không? | Phải nêu giới hạn quan sát phía sau; cohort cũ có thể có nhiều cơ hội hơn |

Tên gọi giữa các công cụ có thể khác nhau. Luôn đọc định nghĩa thực tế thay vì chỉ dựa vào nhãn “retention”.

Với cách quay lại đúng cửa sổ, tỷ lệ tuần sau có thể cao hơn tuần trước vì người dùng có thể nghỉ một tuần rồi quay lại. Không ép đường retention phải giảm đều. Đồng thời, tuần tuổi 0 không mặc nhiên bằng 100%: đăng ký thành công không đồng nghĩa với đã hoàn thành công việc trong tuần đầu.

## 5. Không so sánh khi thời gian quan sát chưa đủ

Một cohort mới chưa thể có dữ liệu tuần tuổi 3 nếu người dùng mới gia nhập được mười ngày. Đây là dữ liệu **chưa quan sát được**, không phải bằng chứng họ không quay lại.

Có hai cách báo cáo phổ biến:

**Cách A: chỉ công bố ô khi toàn bộ cohort đủ tuổi.** Mẫu số giữ nguyên giữa các cột. Những ô chưa đủ thời gian được để trống hoặc ghi “chưa đủ tuổi”. Đây là cách dùng cho bảng minh họa trong bài.

**Cách B: dùng những người đã đủ tuổi cho từng cột.** Mẫu số tại tuần `k` chỉ gồm người có `signup_at + 7 × (k + 1) ngày ≤ as_of`, sau khi tính đến độ trễ dữ liệu. Phải hiển thị mẫu số cho từng ô. Nhóm đủ tuổi sớm thường là những người gia nhập đầu tuần, nên có thể chưa đại diện cho toàn cohort.

Không so một ô theo cách A với một ô theo cách B mà không giải thích. Đối với nhóm hành vi sớm, ngoài điều kiện đủ tuổi của chỉ số quay lại còn phải có đủ cửa sổ bảy ngày để phân loại.

Ví dụ, một cohort có 200 người, nhưng mới có 50 người được quan sát hết tuần tuổi 2. Nếu 20 trong 50 người quay lại, kết quả tạm thời là `20/50 = 40%` trên nhóm đủ tuổi. Nó không phải `20/200 = 10%`, cũng chưa phải tỷ lệ tuần tuổi 2 cuối cùng của toàn bộ 200 người.

Ngoài tuổi của người dùng, cần chú ý độ đầy đủ của dữ liệu. Một sự kiện xảy ra đúng cửa sổ có thể được gửi lên muộn. Nếu nhóm chọn chờ thêm 48 giờ trước khi chốt báo cáo, đó phải là một giả định vận hành được xác nhận từ hệ thống, không phải quy tắc áp dụng cho mọi sản phẩm. Tách thời điểm xảy ra sự kiện khỏi thời điểm tiếp nhận sự kiện.

## 6. Sản phẩm mẫu: báo cáo cohort và quyết định sản phẩm

Nhóm sản phẩm của ứng dụng lập kế hoạch cần quyết định có ưu tiên khám phá trở ngại trong tuần đầu hay không. Đầu vào là dữ liệu hợp lệ sau loại trừ cho ba tuần đăng ký liên tiếp: A từ ngày 04 đến hết ngày 10/05/2026, B từ ngày 11 đến hết ngày 17/05/2026, C từ ngày 18 đến hết ngày 24/05/2026, đều theo UTC.

Trong ca giả định này, nhóm dữ liệu xác nhận độ trễ chờ 48 giờ phù hợp với pipeline. Bản trích xuất chốt tại `as_of = 2026-06-10T00:00:00Z`, với mốc dữ liệu xảy ra đã hoàn tất là `complete_through = 2026-06-08T00:00:00Z`: các cửa sổ kết thúc không muộn hơn mốc này được xét là đủ dữ liệu. Dùng mốc hoàn tất này, toàn bộ cohort A đã đủ tuổi đến tuần 3, B đến tuần 2, C đến tuần 1. Các ô xa hơn chưa được công bố vì chưa đủ tuổi cho toàn cohort; không suy ra chúng bằng 0.

### 6.1. Bảng tổng hợp theo thời điểm gia nhập

| Cohort đăng ký | Số người | Quay lại tuần 1 | Quay lại tuần 2 | Quay lại tuần 3 |
|---|---:|---:|---:|---:|
| A | 100 | 46/100 = 46,0% | 36/100 = 36,0% | 29/100 = 29,0% |
| B | 120 | 64/120 = 53,3% | 53/120 = 44,2% | Chưa đủ tuổi |
| C | 80 | 42/80 = 52,5% | Chưa đủ tuổi | Chưa đủ tuổi |

Có thể nói tỷ lệ quay lại tuần 1 của B cao hơn A khoảng **7,3 điểm phần trăm**. Không nói B tốt hơn ở tuần 3 vì chưa có dữ liệu so sánh. Cũng không dùng quy mô cohort khác nhau để kết luận rằng tỷ lệ nào đáng tin hơn một cách tuyệt đối; cần xem số quan sát, mức biến động và mục đích ra quyết định.

Đơn vị “điểm phần trăm” là chênh lệch giữa hai tỷ lệ. “Tăng tương đối” lại lấy chênh lệch chia cho tỷ lệ gốc. Báo cáo phải chỉ rõ đang dùng cách nào.

### 6.2. Tách theo hành vi trong bảy ngày đầu

| Cohort | Nhóm hành vi sớm | Số người | Quay lại tuần 1 | Quay lại tuần 2 | Quay lại tuần 3 |
|---|---|---:|---:|---:|---:|
| A | Đạt ngưỡng | 40 | 28/40 = 70,0% | 24/40 = 60,0% | 20/40 = 50,0% |
| A | Chưa đạt ngưỡng | 60 | 18/60 = 30,0% | 12/60 = 20,0% | 9/60 = 15,0% |
| B | Đạt ngưỡng | 72 | 50/72 = 69,4% | 43/72 = 59,7% | Chưa đủ tuổi |
| B | Chưa đạt ngưỡng | 48 | 14/48 = 29,2% | 10/48 = 20,8% | Chưa đủ tuổi |
| C | Đạt ngưỡng | 56 | 36/56 = 64,3% | Chưa đủ tuổi | Chưa đủ tuổi |
| C | Chưa đạt ngưỡng | 24 | 6/24 = 25,0% | Chưa đủ tuổi | Chưa đủ tuổi |

Các tổng phải khớp với bảng đầu. Chẳng hạn, cohort B có `72 + 48 = 120` người và `50 + 14 = 64` người quay lại tuần 1.

Ta quan sát được hai điều khác nhau:

1. Trong mỗi cohort, nhóm đạt ngưỡng sớm có tỷ lệ quay lại tuần 1 cao hơn nhóm chưa đạt ngưỡng.
2. Tỷ trọng người đạt ngưỡng tăng từ `40/100 = 40%` ở A lên `72/120 = 60%` ở B và `56/80 = 70%` ở C.

Tuy nhiên, tỷ lệ quay lại tuần 1 bên trong từng nhóm không tăng từ A sang B. Chỉ nhìn bảng tổng hợp sẽ dễ kể câu chuyện rằng “người dùng mới giữ chân tốt hơn”, trong khi thay đổi cơ cấu nhóm giải thích phần quan trọng của mức tăng tổng.

### 6.3. Tỷ lệ chung là trung bình có trọng số

Với hai nhóm không chồng lấp và bao phủ toàn cohort:

```text
Retention chung
= Tỷ trọng nhóm đạt ngưỡng × Retention nhóm đạt ngưỡng
+ Tỷ trọng nhóm chưa đạt ngưỡng × Retention nhóm chưa đạt ngưỡng
```

Đối với A:

```text
40% × 70% + 60% × 30% = 46%
```

Đối với B, dùng tỷ lệ chưa làm tròn để tính:

```text
(72/120) × (50/72) + (48/120) × (14/48)
= (50 + 14)/120
≈ 53,33% (làm tròn)
```

Không lấy trung bình đơn giản của hai tỷ lệ nhóm khi kích thước nhóm khác nhau. Cũng không cộng số người ở những nhóm có thể chồng lấp rồi coi đó là tổng số người duy nhất.

Để thăm dò vai trò của cơ cấu nhóm, có thể giữ tỷ trọng của A rồi áp tỷ lệ nhóm của B:

```text
40% × (50/72) + 60% × (14/48) ≈ 45,3%
```

Con số chuẩn hóa này thấp hơn 46% của A một chút. Nó cho thấy mức tăng tổng của B cần được đọc cùng sự dịch chuyển cơ cấu. Đây vẫn là phép mô tả, không phải ước lượng tác động nhân quả của onboarding hoặc hành vi sớm. Việc chuyển từ 40% lên 60% người đạt ngưỡng cũng có thể do kênh thu hút, động lực người dùng hoặc thay đổi cách ghi sự kiện.

### 6.4. Đầu ra hoàn chỉnh để bàn giao

Sản phẩm bàn giao gồm hai bảng ở mục 6.1–6.2, bộ quy tắc nghiệm thu dưới đây và bản ghi quyết định. Hai bảng dùng chung phiên bản định nghĩa `cohort_v1`: đơn vị `user_id`, gia nhập bằng lần đăng ký đầu tiên, phân nhóm sớm theo cửa sổ `[0, 7 ngày)`, quay lại theo từng tuần tuổi riêng biệt. Nhãn nhóm sớm được khóa sau khi hết cửa sổ và dữ liệu đã hoàn tất; việc sửa dữ liệu phải tạo phiên bản báo cáo mới, không âm thầm đổi lịch sử.

| Điều kiện đầu vào (Given) | Xử lý khi tổng hợp (When) | Kết quả bắt buộc (Then) |
|---|---|---|
| Người hợp lệ có một kế hoạch và ba `task_id` hoàn thành khác nhau trong bảy ngày đầu đã đủ dữ liệu | Gán nhóm sớm | Thuộc nhóm đạt ngưỡng, vẫn giữ nguyên nhóm ở các tuần sau |
| Một `task_id` được hoàn thành nhiều lần hoặc một `event_id` được gửi lại | Chống trùng sự kiện và đếm công việc riêng biệt | Không làm tăng số công việc riêng biệt dùng cho ngưỡng ba |
| Sự kiện xảy ra đúng `signup_at + 7 ngày` | Xếp vào khoảng nửa mở theo `occurred_at` | Thuộc tuần tuổi 1, không giúp đạt ngưỡng sớm ở tuần 0 |
| Một thành viên của cohort chưa có cửa sổ tuần cần đo kết thúc trước hoặc tại `complete_through` | Dùng chính sách công bố toàn cohort của ca này | Ô có trạng thái “chưa đủ tuổi”, chưa công bố tỷ lệ cuối cùng; không ghi 0% |
| Nhóm lọc không có thành viên | Tính tỷ lệ | Trả “không có mẫu” với tỷ lệ không xác định; không chia cho 0 |
| Phát hiện sự kiện đến quá muộn thuộc một cửa sổ đã chốt | Kiểm tra lại giả định độ trễ | Đánh dấu ô bị ảnh hưởng cần rà soát, tính lại và ghi phiên bản mới trước khi ra quyết định |

**Bản ghi quyết định bàn giao cho nhóm sản phẩm:**

| Trường | Nội dung đã hoàn thiện |
|---|---|
| Phạm vi | Người đăng ký hợp lệ thuộc A, B, C; không gồm tài khoản nội bộ, kiểm thử hoặc tự động theo quy tắc có trước |
| Mốc và định nghĩa | `as_of` ngày 10/06/2026 00:00 UTC; `complete_through` ngày 08/06/2026 00:00 UTC; `cohort_v1`; quay lại đúng từng tuần tuổi |
| Kết quả chính | Tuần 1: A 46/100 = 46%; B 64/120 ≈ 53,3%; C 42/80 = 52,5%. B cao hơn A khoảng 7,3 điểm phần trăm |
| Đọc cơ cấu | Tỷ trọng đạt ngưỡng A/B/C là 40%/60%/70%; tỷ lệ tuần 1 trong cả hai nhóm của B đều thấp hơn A một chút. Chuẩn hóa B theo cơ cấu A cho khoảng 45,3% |
| Giới hạn | Chưa tách ảnh hưởng của kênh thu hút, động lực và thay đổi tracking; không quy mức tăng tổng cho onboarding. Không so tuần 3 của B hoặc C với A |
| Quyết định hiện tại | Ưu tiên xác minh dữ liệu và khám phá trở ngại nhận giá trị tuần đầu; chưa cam kết phát triển tính năng chỉ để buộc đạt ba công việc |
| Bước kiểm chứng | Đối soát phiên bản sự kiện và cơ cấu kênh; nếu dữ liệu đạt, nghiên cứu nhu cầu ở nhóm chưa đạt ngưỡng rồi thiết kế can thiệp giảm một trở ngại cụ thể |

### 6.5. Vì sao chọn thiết kế này?

1. **Neo thời gian vào từng người, không phần còn lại của tuần lịch:** người đăng ký Chủ nhật có cùng cơ hội bảy ngày như người đăng ký thứ Hai. Tuần lịch chỉ dùng để gom hàng báo cáo.
2. **Khóa nhóm hành vi trước cửa sổ kết quả:** ngăn người tiếp tục dùng lâu tự chuyển thành nhóm “thành công sớm”, tránh đưa thông tin tương lai vào so sánh. Việc sửa lỗi dữ liệu được quản lý bằng phiên bản, không phải thay đổi định nghĩa nhóm.
3. **Bàn giao cả số gốc và trạng thái dữ liệu:** người đọc kiểm tra được `50 + 14 = 64` ở B và phân biệt “chưa đủ tuổi” với “đã đủ tuổi nhưng không ai quay lại”. Điều này ngăn một heatmap đẹp che sai mẫu số.
4. **Tách quan sát, giải thích và hành động:** cơ cấu nhóm giải thích biến động tổng về mặt mô tả, còn tác động sản phẩm phải được kiểm chứng bằng thiết kế riêng. Vì vậy, quyết định trước mắt là học thêm có mục tiêu, không gán ngay mức tăng quan sát cho tính năng.

## 7. Từ sự kiện thô đến bảng có thể tin cậy

Người quản lý sản phẩm không nhất thiết tự viết truy vấn, nhưng cần thống nhất với người phân tích cách tạo bảng. Một quy trình có thể diễn đạt bằng mã giả:

```mermaid
flowchart TD
    A["Chốt câu hỏi và định nghĩa cohort"] --> B["Hợp nhất định danh và loại tài khoản không hợp lệ"]
    B --> C["Chống trùng và xếp sự kiện theo thời điểm xảy ra"]
    C --> D{"Cửa sổ hành vi sớm đã đủ dữ liệu?"}
    D -- "Chưa" --> E["Giữ trạng thái chưa phân loại"]
    D -- "Đủ" --> F["Khóa nhóm đạt hoặc chưa đạt ngưỡng sớm"]
    F --> G{"Toàn cohort đã đủ cửa sổ kết quả?"}
    G -- "Chưa" --> H["Chưa công bố ô kết quả cuối cùng"]
    G -- "Đủ" --> I["Đếm người quay lại và giữ mẫu số cohort"]
    I --> J["Đối soát tổng nhóm và chất lượng dữ liệu"]
    J --> K["Đọc cơ cấu rồi chọn bước kiểm chứng"]
```

Hai nhánh “chưa” quay lại kiểm tra ở bản trích xuất sau, không tự biến thành nhóm thất bại. Sơ đồ dùng chính sách công bố toàn cohort của sản phẩm mẫu; nếu dùng mẫu số đủ tuổi từng ô thì phải đặc tả một nhánh tổng hợp khác.

```text
1. Chọn các lần đăng ký đầu tiên hợp lệ trước mốc chốt.
2. Gán tuần đăng ký và thời điểm bắt đầu từng cửa sổ tuổi.
3. Loại sự kiện trùng, kiểm thử và không hợp lệ theo quy tắc đã thống nhất.
4. Chỉ gán nhóm hành vi khi cửa sổ bảy ngày đầu đã hoàn tất.
5. Trong cửa sổ đầu:
   - Kiểm tra có plan_published hợp lệ.
   - Đếm task_id riêng biệt có lần hoàn thành hợp lệ.
6. Trong mỗi tuần tuổi đã đủ thời gian:
   - Gán cờ 1 nếu có ít nhất một task_completed hợp lệ, ngược lại gán 0.
7. Tổng hợp theo tuần đăng ký, nhóm hành vi và tuần tuổi.
8. Trả cả số người quay lại, mẫu số và trạng thái đủ tuổi, không chỉ trả phần trăm.
```

### Hợp đồng dữ liệu tối thiểu

| Trường hoặc quy tắc | Mục đích |
|---|---|
| `user_id` và quy tắc hợp nhất định danh | Theo dõi đúng một người qua các phiên và thiết bị |
| `signup_at` chuẩn hóa | Xác định gia nhập và tuổi, không thay bằng lần đăng nhập gần nhất |
| `event_id` hoặc khóa chống trùng tương đương | Ngăn việc gửi lại tạo thêm sự kiện |
| `event_name`, phiên bản định nghĩa sự kiện | Phân biệt hành động và phát hiện thay đổi ý nghĩa |
| `occurred_at`, `received_at` | Xếp đúng cửa sổ và đánh giá sự kiện đến muộn |
| `task_id` đối với hoàn thành công việc | Đếm công việc riêng biệt theo đúng ngưỡng |
| Môi trường, cờ kiểm thử hoặc quy tắc loại trừ | Tránh trộn dữ liệu vận hành với dữ liệu sử dụng thực |
| Nền tảng, phiên bản, kênh gia nhập nếu cần | Giải thích khác biệt; chỉ thu thập thuộc tính phục vụ câu hỏi |

Không cần ghi nội dung công việc riêng tư để tính các chỉ số này. Ưu tiên dữ liệu tối thiểu, giới hạn quyền truy cập và tránh công bố các ô quá nhỏ có nguy cơ nhận diện cá nhân. Nếu việc thu thập chỉ bao phủ một phần người dùng, ghi rõ dân số được quan sát thay vì mặc định đó là toàn bộ người đăng ký.

Các đối soát thiết yếu trước khi sử dụng kết quả:

- Tổng hai nhóm hành vi bằng quy mô cohort đã đủ điều kiện; người chưa đủ cửa sổ được báo riêng.
- Số người quay lại không vượt mẫu số; mẫu số bằng không cho kết quả không xác định, không phải 0%.
- Tỷ lệ tổng khớp với tổng số người từ các nhóm, tính bằng số gốc trước khi làm tròn.
- Không tính một sự kiện vào hai tuần tuổi tại ranh giới cửa sổ.
- Ngày phát hành thay đổi tracking được đánh dấu để tránh hiểu đứt gãy dữ liệu thành thay đổi hành vi.
- Cùng một quy tắc loại trừ và cùng đơn vị phân tích được áp dụng cho các cohort đang so sánh.

Nếu một phiên bản ứng dụng làm mất sự kiện `task_completed`, ưu tiên xác minh chất lượng dữ liệu trước khi đề xuất sửa hành trình người dùng.

## 8. Đọc tín hiệu mà không suy diễn nguyên nhân

### 8.1. Nhìn cả hàng, cột và bối cảnh lịch

- **Theo hàng:** một cohort duy trì hành vi như thế nào khi già đi? Đây là góc nhìn vòng đời.
- **Theo cột:** các cohort khác nhau có tỷ lệ quay lại ở cùng tuổi khác nhau không? Đây là góc nhìn cải thiện qua các nhóm gia nhập.
- **Theo bối cảnh lịch:** một sự cố, kỳ nghỉ hoặc chiến dịch có tác động lên nhiều cohort cùng lúc không?

Vì các cửa sổ trong bài neo vào thời điểm đăng ký của từng người, một sự cố theo lịch có thể ảnh hưởng nhiều ô lân cận, không nhất thiết tạo thành một đường chéo chính xác trên bảng. Muốn kiểm chứng, phải đối chiếu thời gian sự kiện thực tế.

### 8.2. Kiểm tra độ chắc của kết luận

Không có một số lượng người tối thiểu chung bảo đảm mọi phân tích đều đủ chắc chắn. Khi quyết định đòi hỏi ước lượng mức cải thiện, cần trao đổi với người phân tích về mức chênh lệch có ý nghĩa, độ bất định, tính độc lập của quan sát và thời gian theo dõi.

### 8.3. Hành vi sớm có thể là dấu hiệu, không phải đòn bẩy

Người vốn có nhiều việc cần quản lý, có động lực cao hoặc từng quen phương pháp lập kế hoạch có thể vừa hoàn thành ba việc sớm vừa quay lại nhiều hơn. Hành vi sớm là tín hiệu của nhu cầu hoặc mức sẵn sàng, chứ chưa chắc là điều gây ra giữ chân.

Vì vậy, kết luận phù hợp từ ví dụ là:

> Việc đạt ngưỡng hành vi trong tuần đầu có liên hệ với tỷ lệ quay lại cao hơn. Cần tìm hiểu điều gì giúp nhóm này nhận được giá trị và liệu có thể hỗ trợ nhóm còn lại bằng một thay đổi sản phẩm hay không.

Kết luận chưa được hỗ trợ là:

> Bắt người dùng hoàn thành ba việc sẽ làm retention tăng 40 điểm phần trăm.

Khoảng cách quan sát giữa hai nhóm không phải mức tăng dự kiến của một tính năng.

## 9. Chuyển kết quả thành ưu tiên và kiểm chứng

Một bản phân tích có ích nên kết thúc bằng một quyết định hoặc một bước học tiếp theo, thay vì chỉ có ảnh chụp bảng cohort.

### Bước 1: xác định vấn đề cần hiểu thêm

Trong ví dụ, khoảng cách giữa hai nhóm hành vi lặp lại qua nhiều cohort. Có thể chọn tìm hiểu nhóm chưa đạt ngưỡng: họ không biết tạo kế hoạch, chưa tìm thấy trường hợp sử dụng phù hợp, hay không có nhu cầu quay lại hằng tuần?

Phỏng vấn hoặc xem lại hành trình theo quyền truy cập được phép có thể giúp phân biệt các khả năng này. Không quy toàn bộ nhóm “chưa đạt ngưỡng” về một nguyên nhân duy nhất.

### Bước 2: phát biểu giả thuyết thay đổi sản phẩm

Một giả thuyết có cấu trúc:

> Với người mới có nhu cầu lập kế hoạch công việc hằng tuần, nếu giúp họ tạo một kế hoạch phù hợp và hoàn thành công việc thật đầu tiên dễ hơn, họ sẽ có khả năng tiếp tục hoàn thành công việc ở tuần sau cao hơn.

Thay đổi có thể là rút ngắn một bước khó hoặc làm rõ cách bắt đầu. Không ưu tiên một tính năng chỉ vì nó làm tăng số sự kiện. Cần cân nhắc độ lớn nhóm gặp vấn đề, giá trị kỳ vọng, chi phí, rủi ro và mức độ chắc chắn của bằng chứng.

### Bước 3: chọn phép kiểm chứng tương ứng

Nếu mục tiêu là xác định tác động của một thay đổi, có thể dùng thử nghiệm ngẫu nhiên khi điều kiện sản phẩm cho phép:

- Phân nhóm can thiệp và đối chứng từ thời điểm đủ điều kiện, trước hành vi mà thay đổi muốn tác động.
- Chốt trước chỉ số kết quả, chẳng hạn tỷ lệ quay lại tuần tuổi 1 trên toàn bộ người đủ điều kiện được phân nhóm.
- Theo dõi tỷ lệ đạt ngưỡng sớm như chỉ số trung gian, cùng các chỉ số bảo vệ như lỗi, độ khó thao tác hoặc dấu hiệu người dùng tạo công việc vô nghĩa để vượt bước.
- Chờ đủ cửa sổ kết quả và độ trễ dữ liệu theo kế hoạch.
- Phân tích chính theo nhóm được phân ngẫu nhiên, không chỉ lấy những người đã đạt ngưỡng sau can thiệp. Việc chỉ giữ nhóm đạt ngưỡng có thể phá vỡ lợi ích của phân nhóm ngẫu nhiên.

Nếu chỉ so cohort trước và sau phát hành, cần ghi rõ các khác biệt về mùa vụ, kênh thu hút, phiên bản và bối cảnh khác có thể ảnh hưởng kết quả. Một thay đổi đồng thời với tăng retention là bằng chứng yếu hơn một thiết kế xác định tác động phù hợp.

### Bước 4: ghi lại quyết định và giới hạn

Một ghi chú quyết định ngắn có thể gồm:

```text
Quan sát: Cohort B quay lại tuần 1 cao hơn A khoảng 7,3 điểm phần trăm.
Giải thích mô tả: Tỷ trọng nhóm đạt ngưỡng sớm tăng; tỷ lệ bên trong nhóm không tăng.
Chưa biết: Dịch chuyển này đến từ sản phẩm, nguồn người dùng hay cách ghi nhận dữ liệu.
Việc tiếp theo: Đối soát tracking và cơ cấu kênh, rồi kiểm chứng một trở ngại cụ thể ở tuần đầu.
Chưa làm: Không đưa mức tăng 7,3 điểm phần trăm vào dự báo tác động của tính năng mới.
```

Cách ghi này giúp nhóm giữ mối liên hệ giữa vấn đề, giả thuyết, ưu tiên và số liệu điều chỉnh hướng phát triển sản phẩm.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Tính thiếu tuổi thành 0% | Người dùng chưa có cơ hội quay lại; cohort mới trông như thất bại | Sai: tuần 3 của C = 0%. Đúng: “chưa đủ tuổi”; nếu báo cáo tạm theo người đủ tuổi, công bố riêng mẫu số từng ô |
| So người đạt ngưỡng trong cả vòng đời với người chưa từng đạt | Dùng thông tin tương lai; người ở lâu có nhiều cơ hội đạt hơn nên khoảng cách bị thiên lệch | Khóa hành vi trong bảy ngày đầu đã đủ dữ liệu; không chuyển nhóm vì người đó đạt ngưỡng ở ngày 20 |
| Đo kết quả ngay trong cửa sổ gán nhóm | Một phần kết quả đã nằm trong điều kiện chọn nhóm, tạo liên hệ hiển nhiên thay vì bằng chứng dự báo | Dùng tuần 0 để gán nhóm, tuần 1 trở đi để đo quay lại; không dùng tuần 0 chứng minh nhóm hoàn thành nhiều việc giữ chân tốt |
| Đổi mẫu số thành số còn hoạt động | Loại người đã rời đi khỏi phép đo giữ chân, làm tỷ lệ tăng giả | Giữ danh sách cohort gốc theo quy tắc đã chốt; 30 người quay lại từ cohort 100 là 30/100, không phải 30/30 |
| Gộp các kênh thu hút rất khác nhau rồi kết luận onboarding hiệu quả | Cơ cấu người có nhu cầu cao thay đổi, bị nhầm thành tác động sản phẩm | So trong từng kênh ở cùng tuổi; dùng cơ cấu chuẩn khi hợp lý và vẫn ghi rõ đây là mô tả, chưa phải nhân quả |
| Tìm hàng chục hành vi rồi chọn chênh lệch đẹp nhất | Dễ chọn trúng mẫu ngẫu nhiên, ưu tiên một hành vi không lặp lại được | Gắn nhãn khám phá, nêu số hướng đã thử; xác nhận giả thuyết ở cohort mới hoặc thử nghiệm phù hợp trước khi cam kết |
| Chỉ trình bày phần trăm | 80% của 5 người và 80% của 5.000 người bị đọc như cùng độ chắc | Báo tử số/mẫu số như 4/5 hoặc 4.000/5.000, kèm độ bất định khi cần quyết định; hạn chế công bố ô nhỏ theo quy tắc riêng tư |
| Đếm số sự kiện thay cho số người hoặc số công việc riêng biệt | Retry và người dùng rất tích cực làm tử số vượt mẫu số hoặc tăng giả tỷ lệ đạt ngưỡng | Chống trùng theo `event_id`; đếm `task_id` riêng biệt cho ngưỡng và `user_id` riêng biệt cho tỷ lệ quay lại; đối soát tử số không vượt mẫu số |

## Bài thực hành

Bốn bài dưới đây độc lập, dùng dữ liệu giả định; không cộng gộp các cohort giữa các bài. Dùng định nghĩa cửa sổ và hành vi cốt lõi của bài học trừ khi đề nêu khác.

### Bài 1 — Tính tỷ lệ và đọc cơ cấu

Hai cohort D và E đều đã được quan sát đủ tuần tuổi 1, không có người chưa phân loại và không có thay đổi định nghĩa sự kiện.

| Cohort | Nhóm hành vi sớm | Số người | Số người quay lại tuần 1 |
|---|---|---:|---:|
| D | Đạt ngưỡng | 90 | 63 |
| D | Chưa đạt ngưỡng | 110 | 33 |
| E | Đạt ngưỡng | 140 | 98 |
| E | Chưa đạt ngưỡng | 60 | 18 |

**Đầu ra:** bảng tỷ lệ tuần 1 của bốn nhóm và hai cohort; tỷ trọng đạt ngưỡng của D, E; đoạn diễn giải tối đa ba câu về thay đổi tỷ lệ tổng và một kết luận nhân quả chưa được phép đưa ra.

### Bài 2 — Báo cáo khi chưa đủ tuổi và không có mẫu

Cohort F có 200 người; tại mốc dữ liệu hoàn tất, mới 50 người đã được quan sát hết tuần tuổi 2 và 20 trong số này quay lại. Nhóm muốn dùng chính sách công bố toàn cohort; một bộ lọc khác tạo nhóm Z không có người nào.

**Đầu ra:** một dòng kết quả tạm theo người đủ tuổi cho F, một dòng trạng thái công bố cuối cùng của F, một dòng báo cáo cho Z. Mỗi dòng phải phân biệt số gốc, tỷ lệ và lý do không được hiển thị 0% khi chưa có kết quả xác định.

### Bài 3 — Kiểm thử ranh giới thời gian và sự kiện trùng

Một người dùng hợp lệ đăng ký lúc `2026-07-01T12:00:00Z`. Mốc dữ liệu hoàn tất là `2026-07-15T12:00:00Z`; tất cả sự kiện dưới đây đã được nhận trước mốc trích xuất. Mỗi lần hoàn thành trong bảng đều hợp lệ về nghiệp vụ; chỉ có một bản gửi lại cùng `event_id` và một công việc hoàn thành lặp.

| `event_id` | Sự kiện | `task_id` | `occurred_at` (UTC) |
|---|---|---|---|
| p1 | `plan_published` | Không áp dụng | 01/07/2026 13:00:00 |
| e1 | `task_completed` | t1 | 02/07/2026 09:00:00 |
| e2 | `task_completed` | t1 | 03/07/2026 09:00:00 |
| e3 | `task_completed` | t2 | 08/07/2026 11:59:59 |
| e4 | `task_completed` | t3 | 08/07/2026 12:00:00 |
| e4 | `task_completed` (gửi lại) | t3 | 08/07/2026 12:00:00 |

**Đầu ra:** số sự kiện hoàn thành sau chống trùng, số công việc riêng biệt trong cửa sổ sớm, nhãn nhóm sớm, cờ quay lại tuần tuổi 1. Giải thích vì sao hai cách chống trùng khác nhau và sự kiện ở đúng ranh giới không thuộc cả hai tuần. Đây là fixture kiểm thử, không phải ô nhỏ được phép công bố cho người khác.

### Bài 4 — Thiết kế bước học tiếp theo

Một ứng dụng lập kế hoạch so hai cohort đăng ký cũ và mới, mỗi cohort 400 người đã đủ tuần tuổi 1. Số người quay lại tăng từ 200 lên 240. Cùng thời gian đó, tỷ trọng người đến từ kênh được đội nghiên cứu đánh giá là có nhu cầu cao tăng từ 40% lên 70%; ứng dụng cũng đổi phiên bản tracking. Chưa có phân nhóm ngẫu nhiên và chưa xác minh tính tương thích của tracking.

**Đầu ra:** bản ghi quyết định tối đa 200 từ với năm mục: (1) quan sát định lượng; (2) giới hạn kết luận; (3) hai đối soát dữ liệu/cơ cấu cần làm; (4) một câu hỏi nghiên cứu hoặc giả thuyết giảm trở ngại nhận giá trị; (5) khung thử nghiệm nêu thời điểm phân nhóm, dân số phân tích chính, chỉ số kết quả và một chỉ số bảo vệ. Không dự báo tác động tính năng bằng chênh lệch thô giữa hai cohort.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự làm</summary>

**Bài 1.** D đạt ngưỡng `63/90 = 70%`, chưa đạt `33/110 = 30%`; E đạt `98/140 = 70%`, chưa đạt `18/60 = 30%`. D toàn bộ `(63 + 33)/200 = 48%`; E toàn bộ `(98 + 18)/200 = 58%`. Tỷ trọng đạt ngưỡng là `90/200 = 45%` ở D và `140/200 = 70%` ở E. Tỷ lệ tổng tăng 10 điểm phần trăm dù tỷ lệ trong từng nhóm giữ nguyên: với hai nhóm này, thay đổi cơ cấu giải thích mức tăng mô tả. Chưa biết vì sao cơ cấu đổi nên không thể kết luận một tính năng onboarding gây tăng 10 điểm phần trăm, hoặc hoàn thành ba công việc tự nó gây giữ chân cao hơn.

**Bài 2.** Ba dòng phù hợp:

- F, tuần tuổi 2, tạm theo nhóm đủ tuổi: `20/50 = 40%`; 150/200 người chưa đủ thời gian quan sát, mẫu số tạm chưa đại diện chắc chắn cho toàn cohort.
- F, tuần tuổi 2, chính sách toàn cohort: quy mô 200, trạng thái “chưa đủ tuổi”, tỷ lệ cuối cùng chưa công bố; không dùng `20/200 = 10%` vì 150 người chưa có đủ cơ hội quay lại.
- Z: quy mô 0, tử số 0, tỷ lệ “không xác định / không có mẫu”; `0/0` không phải 0%. Ngược lại, nếu một nhóm có mẫu số dương đã đủ dữ liệu nhưng không ai quay lại, 0% mới là kết quả hợp lệ.

**Bài 3.** Còn **4 sự kiện hoàn thành** có `event_id` khác nhau: e1, e2, e3, e4. Cửa sổ sớm kết thúc tại 08/07 lúc 12:00 UTC, chỉ có **2 công việc riêng biệt** t1 và t2, dù có ba sự kiện hoàn thành e1–e3. Đã có kế hoạch nhưng chưa đủ ba công việc nên nhãn là **chưa đạt ngưỡng sớm**. e4 nằm đúng đầu tuần tuổi 1 nên cờ quay lại tuần 1 là **1**; bản gửi lại e4 không tạo người quay lại thứ hai. Chống trùng `event_id` loại retry; đếm riêng biệt `task_id` xử lý một công việc có nhiều sự kiện hợp lệ. Khoảng nửa mở đặt e4 duy nhất vào tuần 1.

**Bài 4.** Một bản ghi đạt yêu cầu:

1. Quan sát: tỷ lệ tuần 1 tăng từ `200/400 = 50%` lên `240/400 = 60%`, tức 10 điểm phần trăm.
2. Giới hạn: chưa coi đây là tác động onboarding vì tracking và cơ cấu kênh cùng thay đổi.
3. Đối soát: kiểm tra sự kiện giữa hai phiên bản bằng cùng quy tắc; phân tích tỷ lệ trong từng kênh và xem cơ cấu chuẩn khi phù hợp.
4. Giả thuyết: giúp người mới có nhu cầu thật vượt trở ngại tạo kế hoạch đầu tiên sẽ tăng khả năng nhận giá trị và quay lại.
5. Nếu dữ liệu đạt: phân ngẫu nhiên người mới đủ điều kiện trước onboarding; phân tích chính toàn bộ người đã được phân nhóm theo nhóm được gán, không chỉ người đạt ngưỡng. Đo quay lại tuần tuổi 1 sau đủ cửa sổ và độ trễ; bảo vệ bằng tỷ lệ lỗi tạo kế hoạch.

Đề xuất này kiểm chứng một thay đổi cụ thể mà không biến mức tăng quan sát thành dự báo tác động.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tỷ lệ quay lại của cohort “đã nhận giá trị lần đầu” không thể dùng thay trực tiếp cho cohort “đăng ký lần đầu”?
2. Một người bỏ tuần tuổi 1 nhưng quay lại ở tuần tuổi 2 được tính thế nào nếu dùng quay lại đúng cửa sổ, so với duy trì liên tục đến tuần 2?
3. Tại sao tuần tuổi 0 không nhất thiết là 100% trong bài này?
4. Có cần lưu nội dung riêng tư của từng công việc để tính cohort theo ngưỡng ba công việc không? Vì sao?
5. Hai báo cáo cùng ghi 80% quay lại nhưng một báo cáo có 5 người, báo cáo kia có 5.000 người. Có thể mặc định chúng chắc chắn như nhau không?
6. Vì sao nhãn “đạt ngưỡng sớm” vẫn chưa phải bằng chứng hành vi đó là nguyên nhân giữ chân, dù đã tránh dùng thông tin tương lai?

### Đáp án gợi ý tự kiểm tra

<details>
<summary>Mở đáp án Câu 1–6</summary>

1. **Khác dân số và mốc bắt đầu.** Cohort đã nhận giá trị loại những người đăng ký nhưng chưa đạt mốc đó, đồng thời bắt đầu đồng hồ ở thời điểm khác; tỷ lệ tăng có thể chỉ do đổi cách chọn nhóm.
2. **Đúng cửa sổ: tuần 1 bằng 0, tuần 2 bằng 1.** Duy trì liên tục đến tuần 2 bằng 0 vì đã bỏ tuần 1; biến thể retention quyết định ý nghĩa của từng ô.
3. **Đăng ký không phải hành vi quay lại được chọn.** Tuần 0 chỉ ghi nhận người thực hiện `task_completed` hợp lệ trong bảy ngày đầu, không tự ghi nhận mọi người đăng ký.
4. **Không cần.** Định danh tối thiểu, loại sự kiện, thời điểm và `task_id` ổn định đủ cho phép đếm này; nội dung công việc không giúp tính ngưỡng nhưng làm tăng rủi ro riêng tư.
5. **Không.** Cùng 80% có thể là 4/5 hoặc 4.000/5.000; độ bất định khác nhau. Vẫn cần xem cách lấy mẫu, tính độc lập và chất lượng ghi nhận, chứ không chỉ quy mô.
6. **Vẫn có yếu tố gây nhiễu.** Nhu cầu, kinh nghiệm hoặc động lực có thể ảnh hưởng cả hành vi sớm lẫn quay lại; cần nghiên cứu và thiết kế xác định tác động phù hợp thay vì coi chênh lệch quan sát là tác động can thiệp.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ câu hỏi quyết định sản phẩm và hành vi đại diện cho giá trị, không chỉ số lần mở ứng dụng.
- [ ] Chốt đơn vị phân tích, sự kiện gia nhập đầu tiên, quy tắc hợp nhất định danh và loại trừ trước khi so cohort.
- [ ] Ghi múi giờ, ngày bắt đầu tuần lịch và cửa sổ tuổi nửa mở; kiểm thử sự kiện đúng ranh giới bảy ngày.
- [ ] Chỉ gán nhãn hành vi sau khi đủ cửa sổ sớm và đủ dữ liệu; khóa nhãn để không dùng thông tin tương lai.
- [ ] Công bố `as_of`, mốc dữ liệu hoàn tất và chính sách sự kiện muộn; có quy tắc sửa phiên bản báo cáo khi dữ liệu đổi.
- [ ] Nêu rõ biến thể retention và chính sách công bố toàn cohort hay theo người đủ tuổi từng ô; không trộn hai mẫu số.
- [ ] Hiển thị số gốc, tỷ lệ và trạng thái; phân biệt 0% hợp lệ, chưa đủ tuổi và không có mẫu.
- [ ] Chống trùng sự kiện; dùng `task_id` riêng biệt cho ngưỡng và `user_id` riêng biệt cho quay lại; đối soát tử số không vượt mẫu số.
- [ ] Kiểm tra tổng nhóm khớp toàn cohort, tỷ lệ có trọng số khớp số gốc và chỉ làm tròn sau tính toán.
- [ ] Kiểm tra thay đổi tracking, kênh gia nhập và bối cảnh lịch trước khi diễn giải chênh lệch là cải thiện sản phẩm.
- [ ] Không thu thập nội dung công việc không cần thiết; áp dụng quy tắc hạn chế công bố ô nhỏ và quyền truy cập phù hợp.
- [ ] Ghi tách quan sát, điều chưa biết, quyết định hiện tại và bước kiểm chứng; không dự báo tác động tính năng bằng chênh lệch nhóm hành vi.

## Kết luận

Phân tích cohort hữu ích khi định nghĩa được ai thuộc nhóm, mốc bắt đầu là gì, hành vi nào biểu hiện giá trị và mỗi người đã có đủ thời gian để được đo hay chưa. Kết hợp thời điểm gia nhập với hành vi cốt lõi giúp phát hiện khác biệt bị che trong tỷ lệ tổng, nhưng cần cố định cửa sổ phân nhóm và không dùng thông tin tương lai.

Đối với người quản lý sản phẩm, đầu ra quan trọng là một cách hiểu có giới hạn rõ ràng: điều gì đã quan sát được, điều gì mới là giả thuyết và cần kiểm chứng gì trước khi thay đổi ưu tiên hoặc lộ trình.

## Tài liệu tham khảo

1. [Amplitude Docs — How the Retention Analysis chart calculates retention](https://www.amplitude.com/docs/analytics/charts/retention-analysis/retention-analysis-calculation)
   - Tra cứu cách tính Return On và Return On or After, tử số/mẫu số và xử lý dữ liệu chưa hoàn tất khi đọc báo cáo retention.
2. [Amplitude Docs — How time works in a retention analysis](https://www.amplitude.com/docs/analytics/charts/retention-analysis/retention-analysis-time)
   - Đối chiếu cửa sổ thời gian trôi qua với ngày/tuần lịch; kiểm tra cấu hình công cụ trước khi tái tạo đặc tả thời gian của bài.
3. [Google Analytics Help — GA4 Cohort exploration](https://support.google.com/analytics/answer/9670133?hl=en)
   - Tra cứu điều kiện gia nhập, điều kiện quay lại, độ hạt thời gian và các kiểu tính cohort; lưu ý định danh và định nghĩa tuần của công cụ không mặc nhiên giống ca mẫu.
