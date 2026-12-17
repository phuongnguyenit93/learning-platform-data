# Dựng phễu kích hoạt trên Amplitude và kiểm tra thứ tự bước cùng khoảng thời gian chuyển đổi

> **Trọng tâm bài học:** Biến câu hỏi xác nhận Q01 thành phễu Amplitude có thể kiểm chứng theo từng tài khoản, đúng thứ tự và cửa sổ 60 giây. **Nguyên tắc cốt lõi:** Chốt hợp đồng đo trước khi chọn cấu hình; dữ liệu gốc với điều kiện `0 < Δt <= 60 giây` là chuẩn đối chiếu, không sửa định nghĩa để khớp một phần trăm trên biểu đồ.

## Mục tiêu học tập

- Thiết kế hợp đồng đo nêu rõ đơn vị tài khoản, tập đủ điều kiện, mốc bắt đầu, thứ tự và biên 60 giây.
- Phân biệt `This order`, `Any order`, `Exact order` và chọn chế độ phù hợp khi có sự kiện xen giữa.
- Lập cấu hình phễu chính hai bước và tách phễu chẩn đoán có `tap` thành chỉ số khác.
- Tính tập tài khoản đạt, tỷ lệ chuyển đổi và trung vị thời lượng hợp lệ từ dữ liệu gốc UTC+7.
- Kiểm chứng sự kiện lặp, sai thứ tự, hoàn tất qua nửa đêm và lập hồ sơ xử lý chênh lệch giữa dữ liệu gốc với biểu đồ.

## 1. Từ câu hỏi sản phẩm đến một phép đo có thể kiểm chứng

Một phễu chuyển đổi mô tả bao nhiêu tài khoản đi từ một mốc bắt đầu đến kết quả mong muốn. Giá trị của nó đối với Product Manager nằm ở việc kiểm tra giả thuyết sản phẩm, tìm điểm cần điều tra và thống nhất cách đọc kết quả với đội phát triển. Một biểu đồ đẹp nhưng chọn sai điểm bắt đầu có thể dẫn đến ưu tiên sai tính năng.

Trong tình huống **Hành Trình Sao**, mùa **M01**, mỗi tài khoản đủ điều kiện chỉ nhận **Q01 một lần, trị giá 100 vàng**. Nhóm đang xem xét cách hiển thị trạng thái khi phản hồi bị mất. Câu hỏi của bài học là:

> Trong các tài khoản đủ điều kiện, bao nhiêu tài khoản có sự kiện xác nhận hợp lệ sau đó không quá 60 giây?

Đây là chỉ số về việc hoàn tất luồng xác nhận Q01, được dùng làm một tín hiệu kích hoạt trong phạm vi bài tập. Chưa có bằng chứng rằng tín hiệu này đại diện đầy đủ cho việc người chơi nhận được giá trị lâu dài. Cũng không được dùng một sự kiện phân tích để kết luận sổ cái đã cộng vàng chính xác hay giao diện đã đọc trạng thái thành công cho người dùng trình đọc màn hình.

Các thao tác dưới đây là hướng dẫn thực hành. Kết quả tính từ mẫu giả lập được tách riêng ở phần tự đối chiếu; chúng không phải lời xác nhận rằng dữ liệu đã được nhập hoặc biểu đồ đã được chạy trong một dự án Amplitude thật.

## 2. Chốt hợp đồng đo trước khi mở biểu đồ

### 2.1. Một định nghĩa đủ cụ thể

| Thành phần | Quy ước của bài tập Q01 |
|---|---|
| Đơn vị phân tích | Tài khoản duy nhất, không phải lượt nhấn hay số dòng sự kiện |
| Tập đầu vào | Các tài khoản có `eligible` ngày 12/04/2027 theo giờ UTC+7 |
| Mốc bắt đầu | Thời điểm `eligible`; tài khoản được phân nhóm và đủ điều kiện ngay tại mốc này |
| Kết quả | Có ít nhất một `confirmed` sau mốc bắt đầu và cách mốc đó tối đa 60 giây |
| Thứ tự | `eligible` trước `confirmed`; cho phép các sự kiện khác xuất hiện ở giữa |
| Điều kiện thời gian | `0 < t_confirmed - t_eligible <= 60 giây` |
| Sự kiện nhấn | `tap` dùng để tìm hiểu hành vi, không phải điều kiện bắt buộc của chỉ số chính |
| Cách tính lặp | Một tài khoản chỉ đóng góp tối đa một lần vào tử số và mẫu số |
| Múi giờ | UTC+7 cho ngày lịch; so sánh thời lượng bằng các timestamp cùng hệ quy chiếu |
| Mức đầy đủ | Dữ liệu giả lập đầy đủ đến hết ngày 13/04/2027 |

Gọi `E` là tập tài khoản đủ điều kiện và `C` là tập tài khoản trong `E` có xác nhận hợp lệ. Khi đó:

```text
C = {u thuộc E | tồn tại confirmed của u thỏa 0 < Δt <= 60 giây}
Tỷ lệ xác nhận trong 60 giây = |C| / |E|
```

Chữ “sau” tạo ra điều kiện lớn hơn 0, còn “tối đa” giữ cả trường hợp bằng đúng 60. Không thay hai điều kiện này bằng việc hai sự kiện xuất hiện cùng ngày. Nếu có sự kiện cùng timestamp, dữ liệu đó chưa chứng minh được thứ tự “sau” theo hợp đồng đang dùng.

Một tài khoản có thể được hiển thị lại kết quả cũ mà không nhấn nút trong lần quan sát. Bắt buộc `tap` sẽ đổi câu hỏi từ “ai có xác nhận hợp lệ?” thành “ai đi qua nhánh có nhấn rồi có xác nhận?”. Cả hai đều có thể hữu ích, nhưng phải mang tên và mẫu đo riêng.

Sơ đồ sau mô tả phép kiểm chứng từ dữ liệu gốc, không mô phỏng thuật toán nội bộ của Amplitude:

```mermaid
flowchart TD
    A["Các sự kiện gốc UTC+7"] --> B["Chọn tài khoản có eligible ngày 12/04/2027"]
    B --> C["Giữ một dòng mẫu số cho mỗi tài khoản"]
    C --> D["Tìm confirmed cùng tài khoản, giữ cả dữ liệu qua nửa đêm"]
    D --> E{"Có ít nhất một confirmed thỏa 0 < Δt ≤ 60 giây?"}
    E -->|Có| F["Đưa tài khoản vào C đúng một lần"]
    E -->|Không| G["Giữ trong E, ghi lý do không đạt"]
    F --> H["Tính tỷ lệ và đối chiếu tập tài khoản với biểu đồ"]
    G --> H
```

### 2.2. Làm rõ ý nghĩa sự kiện và định danh

Bộ dữ liệu của bài chỉ có `account`, `event`, `local_time`. Khi đưa vào môi trường thử nghiệm, cần ánh xạ nhất quán:

| Trường trong bài | Cách hiểu khi chuẩn bị dữ liệu |
|---|---|
| `account` | Khóa tài khoản ổn định để nối các bước; U01 đến U05 là mã giả lập |
| `event` | Tên sự kiện chính xác: `eligible`, `tap`, `confirmed` |
| `local_time` | Thời điểm xảy ra theo UTC+7, không phải thời điểm tải tệp lên |

Trong triển khai thật, nhóm phải thỏa thuận `confirmed` phát khi nào: khi máy chủ trả trạng thái, khi ứng dụng hiển thị trạng thái, hay tại một mốc khác. Nếu mục tiêu là người dùng nhận biết kết quả nhưng sự kiện chỉ đo phản hồi máy chủ, cần bổ sung phép kiểm tra giao diện thay vì tự xem hai việc là tương đương.

Có thể đề xuất thêm `season_id`, `reward_id`, phiên bản luồng và khóa nhận thưởng để tránh nối Q01 của mùa này với một phần thưởng khác. Đây là **đề xuất hợp đồng dữ liệu thật**, không phải các cột đã tồn tại trong mẫu. Khi dữ liệu có nhiều mùa hoặc nhiều phần thưởng, cần xác định khóa nối trước khi tính; nối chỉ theo tài khoản có thể ghép nhầm hai hành trình độc lập.

Không dùng mã thiết bị thay cho tài khoản mà không đánh giá trường hợp đăng nhập, đổi thiết bị hoặc nhiều tài khoản dùng chung máy. Không đưa tên, địa chỉ liên hệ hay bản ghi âm phỏng vấn vào dữ liệu thử này. Mã PV và các tài khoản U là các loại bằng chứng khác nhau; không tự tạo khóa nối giữa chúng.

## 3. Ba lựa chọn thứ tự và hai khái niệm thời gian

### 3.1. Chọn đúng chế độ thứ tự

Amplitude có các lựa chọn **This order**, **Any order** và **Exact order**. `This order` yêu cầu đi qua các bước theo thứ tự đã định nhưng cho phép sự kiện khác xen giữa; `Exact order` hạn chế cả sự kiện xen giữa. `Any order` không áp đặt cùng yêu cầu thứ tự. Với Q01, chọn **This order**. [Tài liệu Amplitude: cách tính phễu](https://amplitude.com/docs/analytics/charts/funnel-analysis/funnel-analysis-how-amplitude-computes).

Cách áp dụng vào câu hỏi Q01:

| Cấu hình | Điều xảy ra với ý nghĩa phép đo |
|---|---|
| `eligible → confirmed`, This order | Phù hợp với chỉ số chính đã chốt |
| `eligible → tap → confirmed`, This order | Phễu chẩn đoán riêng cho nhánh có nhấn, không thay thế chỉ số chính |
| Hai bước, Exact order | Có nguy cơ loại tài khoản chỉ vì đã nhấn hoặc phát một sự kiện phụ ở giữa |
| Hai bước, Any order | Không thể hiện được yêu cầu xác nhận phải xuất hiện sau đủ điều kiện |

Đừng chọn `Exact order` chỉ vì muốn “đo cho chính xác”. Độ chính xác ở đây là khớp câu hỏi sản phẩm, không phải chọn chế độ có tên chặt chẽ nhất.

### 3.2. Khoảng ngày phân tích khác cửa sổ chuyển đổi

**Khoảng ngày phân tích** quyết định ai vào phễu. **Cửa sổ chuyển đổi** quyết định họ có bao lâu để hoàn tất. Trong phễu Amplitude, bước đầu phải nằm trong khoảng ngày được chọn; cửa sổ là khoảng trượt từ lúc vào đến lúc hoàn tất toàn bộ phễu, không phải ngày lịch và cũng không được đặt lại ở mỗi bước. [Amplitude: Funnel Analysis FAQ](https://amplitude.com/docs/analytics/charts/funnel-analysis/faq).

Áp dụng riêng cho bài:

- Khoảng tuyển đầu vào: từ `2027-04-12 00:00:00+07` đến trước `2027-04-13 00:00:00+07`.
- Thời lượng để hoàn tất: 60 giây tính từ từng `eligible`.
- Sự kiện hoàn tất có thể ở ngày 13/04 nếu tài khoản đủ điều kiện sát nửa đêm ngày 12/04.

Ví dụ một tài khoản đủ điều kiện lúc 23:59:30 và được xác nhận lúc 00:00:10 hôm sau có thời lượng 40 giây. Lọc bỏ mọi dòng ngày 13 trước khi nối sẽ loại nhầm kết quả hợp lệ. Ngược lại, mở rộng cửa sổ lên một ngày chỉ để có thêm người hoàn tất sẽ làm mất ý nghĩa của chỉ số “trong 60 giây”.

### 3.3. Độ phân giải của công cụ không thay hợp đồng toán học

Tài liệu Amplitude mô tả cơ chế xử lý sự kiện gần nhau ở độ phân giải giây: hai loại sự kiện trong khoảng rất gần có thể được xem là đồng thời, không phân định trước sau như phép so sánh timestamp tuyệt đối. Công cụ có tùy chọn **Millisecond resolution** để quan sát thứ tự chi tiết hơn. [Amplitude: xử lý sự kiện đồng thời](https://amplitude.com/docs/analytics/charts/funnel-analysis/funnel-analysis-how-amplitude-handles-simultaneous-events).

Vì vậy, cần kiểm tra riêng hai lỗi rất khác nhau:

1. **Biên thời lượng:** bằng đúng 60 giây có được giữ lại theo quy ước bài không?
2. **Biên thứ tự:** xác nhận trước một giây có bị công cụ coi là đủ gần để chấp nhận thứ tự không?

Không suy ra từ cụm “completed within” rằng biểu đồ chắc chắn thực hiện đúng toán tử `<= 60` của bài. Cũng không khẳng định việc bật độ phân giải mili giây tự giải quyết mọi khác biệt về biên. Dữ liệu gốc và điều kiện toán học ở mục 2 là chuẩn đối chiếu của bài tập này.

## 4. Dựng phễu và lưu cấu hình có thể tái lập

### 4.1. Chuẩn bị môi trường thử

Dùng dự án thử nghiệm hoặc dữ liệu mô phỏng được cho phép, tách khỏi báo cáo sản xuất. Không gửi dữ liệu giả lập vào dự án thật chỉ để thử các nút của giao diện.

Trước khi dựng biểu đồ, xác nhận:

- Mỗi tài khoản có đúng một `eligible` trong mẫu.
- Các bước của một tài khoản dùng cùng một định danh sau khi ánh xạ.
- Thời gian được đọc là UTC+7, không bị coi nhầm là UTC.
- Bộ dữ liệu có cả sự kiện sau nửa đêm; chưa lọc mất phần đuôi cửa sổ.
- Không có bộ lọc toàn cục hoặc cohort cũ âm thầm bỏ một trong năm tài khoản.

Timezone hiển thị của dự án Amplitude có thể thay đổi cách nhìn timestamp, trong khi dữ liệu thô và quá trình tiếp nhận vẫn dùng UTC. Ghi lại timezone khi chụp hoặc bàn giao cấu hình. [Amplitude: quản lý dự án và múi giờ](https://www.amplitude.com/docs/admin/account-management/manage-orgs-projects).

Ví dụ chuyển đổi để kiểm tra chéo: `2027-04-12 23:59:30+07` tương đương `2027-04-12 16:59:30Z`; `2027-04-13 00:00:10+07` tương đương `2027-04-12 17:00:10Z`. Hai cách biểu diễn vẫn cách nhau 40 giây. Ngày lịch địa phương lại khác nhau, nên không được dùng ngày UTC thay cho ngày đủ điều kiện UTC+7.

### 4.2. Các thao tác chính

Trong Amplitude Analytics, tạo biểu đồ loại **Funnel Analysis**. Ở phần **Events**, đặt sự kiện bắt đầu là `eligible`, thêm bước tiếp theo `confirmed`, rồi chọn **This order**. Nếu có điều kiện về mùa hoặc phần thưởng, đặt bộ lọc ở các bước cần áp dụng; bộ lọc trong phần **Segmentation** chỉ áp dụng cho bước đầu, không tự áp dụng cho mọi bước. [Amplitude: dựng Funnel Analysis](https://amplitude.com/docs/analytics/charts/funnel-analysis/funnel-analysis-build).

Đối với mẫu Q01, lập một bản ghi cấu hình như sau:

| Trường cần lưu | Giá trị cần có |
|---|---|
| Tên biểu đồ đề xuất | `Q01 M01 — eligible đến confirmed — 60s — tài khoản` |
| Bước 1 / bước 2 | `eligible` / `confirmed` |
| Thứ tự | This order |
| Đơn vị đếm | Unique users, với định danh đã được ánh xạ một-một tới tài khoản |
| Khoảng ngày đầu vào | 12/04/2027 theo UTC+7 |
| Cửa sổ | 60 giây tính từ `eligible` |
| Bước bắt buộc bổ sung | Không có `tap` |
| Điều kiện loại trừ | Không thêm sự kiện loại trừ trong bài này |
| Mức chi tiết bổ sung | Ghi rõ có bật Millisecond resolution hay không |
| Chuẩn nghiệm thu số học | Dữ liệu gốc với `0 < Δt <= 60 giây` |

Chọn **Conversion** để xem tỷ lệ hoàn tất; đặt **...completed within** là 60 giây thay vì giữ mặc định. Nếu cần kiểm tra thứ tự sát nhau, tùy chọn **Advanced → Millisecond resolution** hiện được tài liệu giới hạn ở `This order` với khoảng ngày không quá 91 ngày. **Time to Convert** giúp xem phân bố thời gian, nhưng trung vị của công cụ là một giá trị ước lượng. [Amplitude: đọc kết quả phễu](https://amplitude.com/docs/analytics/charts/funnel-analysis/funnel-analysis-interpret), [Amplitude: cách tính trung vị](https://amplitude.com/docs/analytics/charts/funnel-analysis/faq).

Bài tập dùng năm tài khoản để thử phép đo, không phải năm lượt nhận thưởng. Chọn `Totals` hay giữ một thuộc tính phiên làm khóa cố định có thể đổi đơn vị đếm. Amplitude phân biệt đếm người dùng duy nhất, tổng đường đi và cặp người dùng–thuộc tính; phải ghi lại lựa chọn thay vì chỉ ghi “conversion”. [Amplitude: đơn vị đếm trong phễu](https://amplitude.com/docs/analytics/charts/funnel-analysis/faq).

### 4.3. Cách đọc trước khi diễn giải

Đọc theo thứ tự: mẫu số, tập tài khoản đạt, lý do bị loại, rồi mới đến phần trăm. Với mẫu này, nếu bước đầu không có đủ năm tài khoản thì hãy sửa vấn đề đầu vào trước khi thảo luận bước cuối.

Nếu biểu đồ cho số khác phép tính chuẩn, ghi cả hai kết quả cùng cấu hình. Không đổi cửa sổ thành 61 giây chỉ để khiến một tài khoản ở biên được nhận, vì như vậy tài khoản thực sự chậm 61 giây cũng có thể được đưa vào. Cách làm đúng là giữ chỉ số gốc, xác định nguyên nhân chênh lệch và công bố cách đối chiếu.

## 5. Dữ liệu tình huống mẫu Q01

**Mã tình huống: `nghien-cuu-va-do-luong-q01`.** Chỉ dùng nhánh kiểm tra phép đo dưới đây. Mẫu năm tài khoản độc lập với hai đợt thử nghiệm ra mắt; không gộp với dữ liệu của các đợt đó để tăng mẫu.

Tất cả thời gian sau là **UTC+7**. Mỗi tài khoản được phân nhóm và đủ điều kiện tại `eligible`. Dữ liệu đầy đủ đến hết **13/04/2027**. Bảng sau giữ nguyên dữ liệu sự kiện của tình huống; `app_open` không phải bước của phễu chính, nhưng cũng không phải lý do loại tài khoản khỏi phễu.

```csv
account,event,local_time
U01,eligible,2027-04-12 09:00:00
U01,tap,2027-04-12 09:00:05
U01,confirmed,2027-04-12 09:00:30
U01,confirmed,2027-04-12 09:00:35
U02,eligible,2027-04-12 09:02:00
U02,tap,2027-04-12 09:02:50
U02,confirmed,2027-04-12 09:03:01
U03,eligible,2027-04-12 09:04:00
U03,confirmed,2027-04-12 09:05:00
U04,confirmed,2027-04-12 09:05:59
U04,eligible,2027-04-12 09:06:00
U05,eligible,2027-04-12 23:59:30
U05,tap,2027-04-12 23:59:40
U05,confirmed,2027-04-13 00:00:10
U01,app_open,2027-04-13 08:30:00
U02,app_open,2027-04-13 09:00:00
U05,app_open,2027-04-13 10:00:00
U05,app_open,2027-04-13 10:05:00
```

## 6. Sản phẩm mẫu: hồ sơ kiểm chứng phễu Q01

**Đầu vào:** Câu hỏi của PM ở mục 1, hợp đồng đo ở mục 2 và toàn bộ dữ liệu ở mục 5. **Đầu ra:** Hồ sơ gồm cấu hình hai bước ở mục 4, bảng kết quả từng tài khoản, truy vấn đối chiếu, quy tắc nghiệm thu và giới hạn sử dụng dưới đây. Đây là ví dụ đầu-cuối từ câu hỏi đến hồ sơ duyệt; các bài tự làm độc lập nằm sau phần lý thuyết.

### 6.1. Kết quả chuẩn của mẫu

| Tài khoản | `eligible` (UTC+7) | `confirmed` liên quan (UTC+7) | Chênh lệch | Kết quả theo hợp đồng |
|---|---|---|---:|---|
| U01 | 12/04 09:00:00 | 12/04 09:00:30 và 09:00:35 | 30 và 35 giây | Đạt, chỉ tính một tài khoản; dùng mốc hợp lệ đầu tiên là 30 giây khi mô tả thời lượng |
| U02 | 12/04 09:02:00 | 12/04 09:03:01 | 61 giây | Không đạt, quá hạn một giây |
| U03 | 12/04 09:04:00 | 12/04 09:05:00 | 60 giây | Đạt vì có bao gồm biên 60 giây |
| U04 | 12/04 09:06:00 | 12/04 09:05:59 | −1 giây | Không đạt, xác nhận trước đủ điều kiện |
| U05 | 12/04 23:59:30 | 13/04 00:00:10 | 40 giây | Đạt, đổi ngày không làm đổi thời lượng |

```text
E = {U01, U02, U03, U04, U05}
C = {U01, U03, U05}
Tỷ lệ chuẩn = 3 / 5 = 60%
Không hoàn tất theo định nghĩa = 2 / 5 = 40%
```

Hai tài khoản không đạt không cùng một vấn đề: U02 có xác nhận nhưng chậm hơn ngưỡng; U04 có dữ liệu sai thứ tự so với định nghĩa. Đừng gọi cả hai là “người dùng bỏ cuộc” hay kết luận nút bấm gây ra lỗi. Cần kiểm tra thêm hành vi và chất lượng ghi nhận sự kiện.

Các thời lượng hợp lệ đầu tiên là 30, 60 và 40 giây. Sắp xếp thành 30, 40, 60 thì trung vị tính trực tiếp là **40 giây**. Thời lượng này chỉ mô tả ba tài khoản đã đạt. Không gán thời lượng 0 cho hai tài khoản không đạt, cũng không chỉ báo trung vị mà giấu tỷ lệ 3/5.

Nếu buộc `eligible → tap → confirmed`, hai tài khoản đạt là **U01 và U05**, tức **2/5 = 40%** trên cùng tập đủ điều kiện. U03 không có `tap` nhưng vẫn đạt chỉ số chính. Với phễu ba bước, đồng hồ vẫn phải bắt đầu từ `eligible`: riêng U02 từ `tap` đến `confirmed` chỉ có 11 giây, nhưng từ `eligible` là 61 giây nên không được “cứu” bằng cách đặt lại mốc.

Hai dòng `confirmed` của U01 không chứng minh nhận 200 vàng. Đó là số bản ghi xác nhận, không phải số bút toán cộng thưởng. Việc cấp đúng một lần cần kiểm tra nguồn nghiệp vụ riêng theo phạm vi được phép.

### 6.2. Một truy vấn minh họa để giữ đúng biên

Đoạn SQL sau minh họa bằng cú pháp PostgreSQL trên bảng `raw_events(account, event, event_time)`. Đây là truy vấn đối chiếu ngoài biểu đồ, không phải cú pháp truy vấn của giao diện Amplitude và chưa phải báo cáo đã chạy SQL.

Giả định đã kiểm tra **mỗi tài khoản chỉ có một `eligible` trong mẫu**. Cột `event_time` là `timestamptz`; khi nạp CSV phải gắn `+07:00` cho `local_time`, không để timezone mặc định của máy tự diễn giải. Bảng đầu vào vẫn giữ sự kiện sau nửa đêm.

```sql
WITH eligible AS (
    SELECT account, event_time AS eligible_at
    FROM raw_events
    WHERE event = 'eligible'
      AND event_time >= TIMESTAMPTZ '2027-04-12 00:00:00+07:00'
      AND event_time <  TIMESTAMPTZ '2027-04-13 00:00:00+07:00'
), per_account AS (
    SELECT
        e.account,
        e.eligible_at,
        MIN(c.event_time) AS first_valid_confirmed_at
    FROM eligible AS e
    LEFT JOIN raw_events AS c
      ON c.account = e.account
     AND c.event = 'confirmed'
     AND c.event_time > e.eligible_at
     AND c.event_time <= e.eligible_at + INTERVAL '60 seconds'
    GROUP BY e.account, e.eligible_at
)
SELECT
    account,
    eligible_at,
    first_valid_confirmed_at,
    EXTRACT(EPOCH FROM (first_valid_confirmed_at - eligible_at))
        AS seconds_to_valid_confirmation,
    (first_valid_confirmed_at IS NOT NULL) AS converted
FROM per_account
ORDER BY account;
```

`LEFT JOIN` giữ cả người không hoàn tất trong mẫu số. Điều kiện `>` loại sự kiện trước hoặc đúng mốc; `<=` giữ biên 60 giây. `MIN` ở đây chọn xác nhận hợp lệ đầu tiên sau khi đã lọc, không chọn bừa xác nhận đầu tiên của toàn lịch sử tài khoản. Không thêm điều kiện `confirmed` vào `WHERE` của phần kết quả vì có thể vô tình biến phép nối thành chỉ còn người đạt.

Để lấy tổng, giữ nguyên hai CTE trên và **thay câu `SELECT` cuối** bằng:

```sql
SELECT
    COUNT(*) AS eligible_accounts,
    COUNT(first_valid_confirmed_at) AS converted_accounts,
    100.0 * COUNT(first_valid_confirmed_at)
        / NULLIF(COUNT(*), 0) AS conversion_pct
FROM per_account;
```

Giá trị cần đối chiếu là `5`, `3`, `60`. Khi không có tài khoản đủ điều kiện, mẫu số 0 làm tỷ lệ không xác định, không phải tự động 0%. Với dữ liệu thật có nhiều lần đủ điều kiện, phải chốt khóa hành trình và quy tắc chọn lần vào trước khi mở rộng truy vấn; không âm thầm lấy `MIN(eligible)` để che dữ liệu bất thường.

### 6.3. Lấy đúng dữ liệu gốc, không chỉ số tổng hợp

Xuất CSV của bảng kết quả biểu đồ không đồng nghĩa đã có đầy đủ timestamp từng sự kiện. Có thể dùng nguồn sự kiện được quản trị của nhóm; nếu lấy từ Amplitude, **Export API** trả sự kiện thô theo khoảng giờ UTC của **`server_upload_time`**, không phải khoảng giờ xảy ra `event_time`. Sự kiện đến muộn có thể nằm trong lô tải lên sau đó. [Amplitude: Export API](https://amplitude.com/docs/apis/analytics/export).

Khi kiểm tra một ngày đủ điều kiện, cần giữ cả phần đuôi chuyển đổi, thống nhất trường thời gian và kiểm tra sự đầy đủ của dữ liệu đến muộn. Đừng giới hạn các lô tải lên chỉ bằng ngày sự kiện rồi kết luận thiếu `confirmed`. Chỉ đọc các trường cần cho phép đo và chỉ chia sẻ dữ liệu giả lập hoặc dữ liệu đã được phép dùng; không đưa khóa truy cập dự án vào tài liệu bàn giao.

### 6.4. Quy tắc nghiệm thu và lý do thiết kế

Hồ sơ mẫu chốt ba lớp bằng chứng, không gộp chúng thành một lời xác nhận:

| Hạng mục bàn giao | Giá trị hoặc trạng thái của ví dụ |
|---|---|
| Hợp đồng chính | Tài khoản duy nhất; `eligible → confirmed`; cho phép xen sự kiện; `0 < Δt <= 60 giây` |
| Tuyển đầu vào | Ngày 12/04/2027, UTC+7; giữ các sự kiện tiếp theo đủ phủ cửa sổ |
| Cấu hình cần tái lập | This order; Unique users; cửa sổ 60 giây; không bắt buộc `tap`; không thêm loại trừ |
| Kết quả dữ liệu gốc | `E={U01,U02,U03,U04,U05}`; `C={U01,U03,U05}`; 3/5 = 60%; trung vị hợp lệ đầu tiên = 40 giây |
| Trạng thái công cụ | Chưa quan sát kết quả UI trong dự án Amplitude; chưa thực thi SQL trên cơ sở dữ liệu |
| Điều kiện chuyển bước | Người phụ trách phân tích xác nhận cấu hình và mọi sai khác; PM duyệt phạm vi sử dụng, chưa suy ra quyết định ra mắt |

Ba lựa chọn thiết kế quan trọng:

1. **Hai bước thay vì bắt buộc nhấn:** Kết quả hiển thị lại vẫn có giá trị với câu hỏi chính; U03 là phép thử để phát hiện việc thêm điều kiện hành vi không có trong hợp đồng.
2. **Tài khoản thay vì bản ghi:** Hai xác nhận U01 chỉ tạo một kết quả đạt. Khóa nối ổn định và quy tắc gộp bảo vệ đơn vị phân tích; chúng không tự chứng minh giao dịch cấp thưởng đúng một lần.
3. **Dữ liệu gốc làm chuẩn biên:** Giữ nguyên 60 giây và phần đuôi qua nửa đêm cho phép phân biệt U02 quá hạn, U03 đúng biên, U04 sai thứ tự với U05 đổi ngày. Điều chỉnh cửa sổ cho khớp biểu đồ sẽ xóa chính các phép thử này.

Quy tắc nghiệm thu có thể bàn giao cho người kiểm tra:

| Given | When | Then theo hợp đồng dữ liệu gốc |
|---|---|---|
| U01 có hai `confirmed` tại 30 và 35 giây | Tính theo tài khoản | Một tài khoản đạt; lấy 30 giây khi mô tả thời lượng hợp lệ đầu tiên |
| U03 có xác nhận đúng 60 giây | Áp dụng điều kiện bao gồm biên trên | Giữ U03 trong tử số |
| U04 có xác nhận tại −1 giây | Kiểm tra yêu cầu “sau” | Không tính đạt; ghi sai thứ tự để điều tra, không gán nguyên nhân cho giao diện |
| U05 bắt đầu trước nửa đêm và xác nhận sau đó 40 giây | Nối trên timestamp đầy đủ | Giữ U05, không cắt mất ngày 13/04 |
| Không có tài khoản đủ điều kiện trong một lần áp dụng khác | Tính tỷ lệ | Báo “không xác định do mẫu số 0”, không trình bày 0% như một kết quả hành vi |

**Nhánh ngoại lệ khi công cụ không khớp:** Không sửa dữ liệu, thêm `tap`, đổi thứ tự hay tăng lên 61 giây để làm tỷ lệ đẹp hơn. Ghi tài khoản lệch, timestamp, timezone, cấu hình độ phân giải và kết quả UI thực sự quan sát được; giữ kết quả chuẩn 3/5 riêng và yêu cầu người phụ trách phân tích xác nhận trước khi sử dụng biểu đồ. Nếu chưa có quyền thử, bàn giao hồ sơ ở trạng thái “chưa xác minh trên UI”.

## 7. Chẩn đoán sai lệch và dùng kết quả để quyết định

### 7.1. Đi từ tài khoản sai khác đến cấu hình gây ra nó

| Dấu hiệu | Kiểm tra đầu tiên | Hướng xử lý |
|---|---|---|
| Mẫu số không phải 5 | Định danh, khoảng ngày đầu vào, timezone, bộ lọc còn sót | Khôi phục đúng tập `E` trước khi tính tỷ lệ |
| U03 bị loại | Toán tử biên thời lượng, độ phân giải, timestamp được dùng | Đối chiếu đúng 60 giây từ dữ liệu gốc; giữ kết quả chuẩn của bài |
| U04 được tính | Cơ chế xử lý sự kiện gần nhau, chế độ thứ tự | Ghi chênh lệch −1 giây, so cấu hình và không đổi định nghĩa “sau” |
| U05 bị loại | Có cắt dữ liệu tại nửa đêm hay nhầm ngày UTC không | Giữ phần đuôi cửa sổ; kiểm tra phép trừ timestamp |
| U01 có đóng góp hơn một lần | Đơn vị đếm và cách gộp tài khoản | Tính theo tài khoản duy nhất của mẫu |
| U03 chỉ mất khi thêm bước nhấn | Đang so hai chỉ số khác nhau | Đặt tên riêng phễu có `tap`, không sửa chỉ số chính |
| Tỷ lệ tăng khi kéo dài cửa sổ | Ngưỡng đo đã đổi | Báo cáo như phân tích độ nhạy, không gọi là cải thiện sản phẩm |

Nếu hai công cụ cùng cho 60% nhưng tập người đạt khác nhau, phép đo vẫn chưa được xác nhận. Đối chiếu **tập tài khoản** và **timestamp** mới phát hiện trường hợp một người bị thêm nhầm bù cho một người bị loại nhầm.

### 7.2. Không biến mẫu kiểm thử thành bằng chứng ra mắt

Mẫu năm tài khoản dùng để thử cách đo, không đủ để ước lượng mức cải thiện của một phương án hiển thị. Chưa có cơ sở từ mẫu này để tuyên bố phương án A tốt hơn B hoặc hai đợt ra mắt đã thành công. Không cộng dồn những ca độc lập, không dùng kết quả 3/5 làm hiệu quả thử nghiệm.

Một kết luận phù hợp cho bài tập:

> Với định nghĩa xác nhận sau `eligible` và không quá 60 giây, dữ liệu gốc cho U01, U03, U05 đạt, tương ứng 3/5 tài khoản. Hai trường hợp cần kiểm tra là xác nhận trễ của U02 và thứ tự sự kiện của U04. Cần xác nhận cấu hình Amplitude xử lý các biên này thế nào trước khi dùng biểu đồ để theo dõi sản phẩm.

Để dùng trong quyết định ưu tiên hoặc ra mắt, cần thu thập thêm dữ liệu thật về:

- Định nghĩa và độ tin cậy của `confirmed`, tỷ lệ sự kiện thiếu hoặc đến muộn.
- Phân bố thời lượng, các tình huống mất mạng, thoát ứng dụng và hiển thị lại kết quả.
- Khả năng nhận biết trạng thái, kể cả kiểm thử thực tế bằng trình đọc màn hình.
- Việc cấp thưởng đúng một lần từ nguồn nghiệp vụ được phép kiểm tra.
- Quy mô mẫu và thiết kế so sánh phù hợp với giả thuyết sản phẩm.

Tỷ lệ chuyển đổi chỉ là một phần của quyết định. Yêu cầu cấp thưởng đúng và khả năng tiếp cận vẫn phải được nghiệm thu riêng, kể cả khi tỷ lệ xác nhận trong 60 giây tăng.

## 8. Bàn giao một phép đo có thể được người khác kiểm tra

Bản bàn giao nên đi kèm ba phần, thay vì chỉ có ảnh biểu đồ:

1. **Định nghĩa:** câu hỏi, tập đủ điều kiện, đơn vị tài khoản, timezone UTC+7, điều kiện `0 < Δt <= 60`, và lý do không bắt buộc `tap`.
2. **Bằng chứng:** cấu hình đã lưu, thời điểm quan sát, nguồn và mức đầy đủ của dữ liệu, bảng đối chiếu U01–U05, tập đạt chuẩn `{U01, U03, U05}`, cùng mọi chênh lệch với kết quả UI thực tế.
3. **Quyết định cần duyệt:** người phụ trách phân tích xác nhận phép đo; Product Manager duyệt phạm vi và cách dùng chỉ số. Các thay đổi về sự kiện, thứ tự hoặc cửa sổ phải có lý do và phiên bản để không so nhầm hai định nghĩa.

Khi bàn giao tiếp cho bài đo mở lại ứng dụng trên Mixpanel, giữ nguyên tập tài khoản đã được xác nhận cùng sự kiện gốc `eligible` để xác định ngày bắt đầu. Ngày đủ điều kiện, ngày hoàn tất và khoảng thời gian trôi qua là ba khái niệm khác nhau. Không tái định nghĩa tập đạt chỉ để hai báo cáo có cùng phần trăm.

Điểm cốt lõi: **chốt câu hỏi trước, dựng cấu hình sau, rồi xác minh bằng đường đi thực của từng tài khoản**. Với Q01, một giây, một sự kiện lặp hoặc một lần đổi ngày đều có thể làm lộ lỗi đo mà biểu đồ tổng hợp che mất.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chọn Exact order vì cho rằng tên này bảo đảm chính xác | Đánh đồng độ chặt của đường đi với độ đúng của câu hỏi; sự kiện xen giữa như `tap` có thể khiến người hợp lệ bị loại | Đúng: This order cho `eligible → confirmed`; kiểm tra U01 và U05 vẫn được xét dù có `tap` |
| Dùng Any order để tránh mất người | Bỏ yêu cầu “xác nhận sau đủ điều kiện”; dữ liệu sai thứ tự không còn được phát hiện đúng nghĩa | Đúng: giữ This order, đối chiếu dấu của Δt; U04 có −1 giây nên không đạt hợp đồng |
| Thêm `tap` vào phễu chính hoặc bắt đầu đồng hồ từ `tap` | Đổi câu hỏi và mốc đo; U03 mất khỏi tử số, U02 có thể bị hiểu nhầm là nhanh vì đoạn sau nhấn chỉ 11 giây | Đúng: phễu chính hai bước, đồng hồ từ `eligible`; lưu phễu ba bước dưới tên chẩn đoán riêng |
| Tính hai dòng `confirmed` U01 là hai tài khoản đạt | Nhầm số bản ghi với số tài khoản; làm sai tử số và dễ suy diễn thành cấp thưởng hai lần | Đúng: gộp theo tài khoản, lấy xác nhận hợp lệ đầu tiên để đo thời lượng; kiểm tra cấp thưởng bằng nguồn nghiệp vụ riêng |
| Chỉ giữ các dòng ngày 12/04 hoặc đọc `local_time` như UTC | Trộn ngày tuyển đầu vào với ngày xảy ra kết quả; U05 có thể bị loại dù chỉ mất 40 giây | Đúng: gắn UTC+7, tuyển theo `eligible` ngày 12/04 và giữ dữ liệu ngày 13/04 để nối |
| Đổi điều kiện thành `< 60`, hoặc tăng cửa sổ lên 61 giây để sửa U03 | Trường hợp đúng biên bị bỏ hoặc trường hợp quá hạn U02 bị nhận; chỉ số sau sửa không còn cùng định nghĩa | Đúng: chuẩn đối chiếu giữ `0 < Δt <= 60`; ghi chênh lệch với công cụ thay vì đổi hợp đồng |
| Báo “đã xác minh” chỉ vì hai nơi cùng hiển thị 60% | Một tài khoản thêm nhầm có thể bù cho một tài khoản mất nhầm; tổng khớp che lỗi đường đi | Đúng: đối chiếu tập `{U01,U03,U05}`, timestamp và từng lý do loại; không tự điền kết quả UI chưa quan sát |

## Bài thực hành

Bốn bài dưới đây dùng cùng tình huống `nghien-cuu-va-do-luong-q01`, nhưng có đầu ra độc lập. Không gộp mẫu kiểm tra phép đo với hai đợt thử nghiệm ra mắt. Có thể giải bằng bảng tính tay và bản cấu hình; không bắt buộc có tài khoản Amplitude để tự kiểm tra kiến thức.

### Bài 1. Viết hợp đồng và bản cấu hình

**Đầu vào:** PM cần tỷ lệ tài khoản có xác nhận sau `eligible` tối đa 60 giây; kết quả có thể hiển thị lại mà không có `tap`. Chọn các tài khoản đủ điều kiện ngày 12/04/2027 theo UTC+7; mỗi tài khoản có một `eligible` trong mẫu.

**Đầu ra:** Một câu định nghĩa tử số/mẫu số và một bảng cấu hình gồm hai sự kiện, chế độ thứ tự, đơn vị đếm, ngày tuyển, timezone, cửa sổ, quy tắc sự kiện xen giữa và điều kiện biên. Ghi trạng thái xác minh UI đúng với việc đã hoặc chưa thực sự quan sát.

### Bài 2. Kiểm tra tập đạt và thời lượng

**Đầu vào:** Toàn bộ các dòng sự kiện U01–U05 tại mục 5; dữ liệu đầy đủ đến hết 13/04/2027; điều kiện `0 < Δt <= 60 giây`.

**Đầu ra:** Bảng một dòng mỗi tài khoản, liệt kê các Δt của `confirmed`, kết quả và lý do; sau đó tính tập đạt, tỷ lệ và trung vị thời lượng hợp lệ đầu tiên. Phải xử lý riêng U01 lặp, U03 đúng biên, U04 sai thứ tự và U05 qua nửa đêm, không loại tài khoản khỏi mẫu số vì thiếu xác nhận hợp lệ.

### Bài 3. Phân biệt chỉ số chính với nhánh có nhấn

**Đầu vào:** Các sự kiện `eligible`, `tap`, `confirmed` tại mục 5. So sánh hai hợp đồng cùng mẫu số là năm tài khoản đủ điều kiện: (a) `eligible → confirmed`; (b) `eligible → tap → confirmed`. Cả hai cho phép sự kiện xen giữa và dùng cửa sổ 60 giây tính từ `eligible`.

**Đầu ra:** Hai tập tài khoản đạt và hai tỷ lệ; một giải thích vì sao U03 đổi kết quả, vì sao đoạn `tap → confirmed` của U02 không làm U02 đạt; hai tên chỉ số để người đọc không dùng lẫn.

### Bài 4. Rà soát một bản bàn giao chưa đạt

**Đầu vào:** Vẫn là dữ liệu Q01 ở mục 5. Một **đề xuất cấu hình mô phỏng, không phải kết quả UI quan sát được**, chọn Any order, cửa sổ 61 giây, chỉ giữ dòng sự kiện ngày 12/04 và báo số dòng `confirmed` thay vì tài khoản. Bản kết luận đề xuất ghi “Mẫu này đủ chứng minh nên ra mắt”, nhưng không kèm danh sách tài khoản hay bằng chứng chạy biểu đồ.

**Đầu ra:** Bảng sửa bốn lỗi cấu hình/dữ liệu; ít nhất bốn điều kiện nghiệm thu bao phủ biên, lặp và đổi ngày; một kết luận cho PM không vượt quá bằng chứng; một câu hỏi chuyển người phụ trách phân tích. Nếu được chạy thử có phép, bổ sung cấu hình và sai khác thực tế; nếu không, ghi rõ phần nào chưa xác minh, không đoán tỷ lệ từ UI.

## Câu hỏi tự kiểm tra

1. Một `confirmed` có cùng timestamp với `eligible` có đủ chứng minh điều kiện “sau” trong bài không? Vì sao?
2. Khi nào một tài khoản có thể được tính nhiều lần nếu người phân tích đổi đơn vị đếm? Vì sao điều này không phù hợp hợp đồng Q01 đang dùng?
3. Đặt bộ lọc mùa M01 trong Segmentation có tự ràng buộc mọi bước về cùng mùa không? Cần kiểm tra thêm gì khi triển khai dữ liệu nhiều mùa?
4. Nếu không có tài khoản đủ điều kiện, nên báo 0% hay “không xác định”? Điều đó khác gì có tài khoản đủ điều kiện nhưng không ai đạt?
5. Vì sao trung vị 40 giây của nhóm đạt không đủ để kết luận toàn bộ người chơi được phản hồi nhanh?
6. Nếu đã bật Millisecond resolution thì có thể bỏ đối chiếu biên 60 giây bằng dữ liệu gốc không? Vì sao?

## Đáp án gợi ý

<details>
<summary>Đáp án bốn bài thực hành</summary>

**Bài 1.** Mẫu số là tài khoản duy nhất có `eligible` ngày 12/04/2027 theo UTC+7; tử số là tài khoản trong tập đó có ít nhất một `confirmed` cùng tài khoản thỏa `0 < Δt <= 60 giây`. Cấu hình: bước đầu `eligible`, bước cuối `confirmed`, This order, Unique users ánh xạ tới tài khoản, ngày tuyển 12/04, timezone UTC+7, cửa sổ 60 giây từ `eligible`, cho phép sự kiện xen giữa, không buộc `tap`. Dùng dữ liệu gốc kiểm tra hai biên; ghi “chưa quan sát UI” nếu chưa chạy, vì một cấu hình dự kiến chưa phải bằng chứng thực thi.

**Bài 2.** Bảng cần ra kết quả sau:

| Tài khoản | Các Δt của xác nhận | Kết quả và lý do |
|---|---|---|
| U01 | 30, 35 giây | Đạt một lần; thời lượng hợp lệ đầu tiên là 30 giây |
| U02 | 61 giây | Không đạt vì quá 60 giây; vẫn thuộc mẫu số |
| U03 | 60 giây | Đạt vì bao gồm biên trên |
| U04 | −1 giây | Không đạt vì trước `eligible`; vẫn thuộc mẫu số |
| U05 | 40 giây | Đạt dù sang ngày 13/04; timestamp đầy đủ cho đúng thời lượng |

`C={U01,U03,U05}`, `E={U01,U02,U03,U04,U05}`, tỷ lệ 3/5 = 60%. Các thời lượng hợp lệ đầu tiên sắp xếp là 30, 40, 60 nên trung vị là 40 giây. Không đưa 35 giây của lần lặp hay thời lượng 0 tự gán cho người không đạt vào phép tính này, vì sẽ đổi đơn vị mô tả.

**Bài 3.** Chỉ số “Xác nhận Q01 trong 60 giây từ đủ điều kiện” có `{U01,U03,U05}`, 3/5 = 60%. Chỉ số “Nhánh có nhấn rồi xác nhận Q01 trong 60 giây từ đủ điều kiện” có `{U01,U05}`, 2/5 = 40%. U03 không có `tap`, nhưng hợp đồng chính không yêu cầu nhấn. U02 có đoạn sau nhấn dài 11 giây, còn tổng từ `eligible` là 61 giây; đặt lại đồng hồ sẽ trả lời câu hỏi khác. Chênh lệch 20 điểm phần trăm do thay định nghĩa, không phải sản phẩm vừa giảm hiệu quả.

**Bài 4.** Bản rà soát nên nêu bốn sửa đổi:

| Đề xuất sai | Sửa để khớp hợp đồng |
|---|---|
| Any order | This order và đối chiếu dấu của Δt từ dữ liệu gốc |
| 61 giây | Giữ cửa sổ 60 giây; chuẩn toán học bao gồm đúng 60 |
| Cắt dữ liệu cuối ngày 12/04 | Chỉ giới hạn ngày của `eligible`; giữ phần đuôi sự kiện ngày 13/04 |
| Đếm dòng `confirmed` | Gộp tài khoản duy nhất trong `E`; không đếm lặp U01 |

Điều kiện nghiệm thu tối thiểu: U01 chỉ tính một; U02 61 giây không đạt; U03 60 giây đạt; U04 −1 giây không đạt; U05 40 giây qua nửa đêm vẫn đạt; mẫu số giữ đủ năm. Kết luận phù hợp: “Dữ liệu gốc cho 3/5 tài khoản đạt theo hợp đồng; mẫu dùng kiểm tra phép đo, chưa chứng minh hiệu quả ra mắt. Cần xác minh cấu hình và sai khác trên Amplitude trước khi dùng báo cáo.” Câu hỏi chuyển phân tích: “Cấu hình lưu hiện xử lý U03 đúng 60 giây và U04 trước một giây thế nào, có thể cung cấp đối chiếu từng tài khoản với timestamp không?” Phải tách kết quả dự kiến từ dữ liệu gốc với kết quả UI thực tế vì chưa có bằng chứng chạy biểu đồ trong đầu vào.

</details>

<details>
<summary>Đáp án sáu câu hỏi tự kiểm tra</summary>

1. **Không.** Δt = 0 không thỏa `0 < Δt`; cùng timestamp không chứng minh sự kiện xảy ra sau mốc bắt đầu. Nếu cần quy tắc khác trong sản phẩm thật, phải duyệt phiên bản hợp đồng mới.
2. Chẳng hạn khi đếm đường đi hoặc cặp người dùng–giá trị thuộc tính thay cho tài khoản duy nhất. Điều đó có thể phù hợp câu hỏi khác, nhưng Q01 đã chốt mỗi tài khoản đóng góp tối đa một lần. Xem phân biệt đơn vị đếm ở mục 4.2.
3. **Không.** Segmentation ràng buộc bước đầu; cần xét bộ lọc từng bước và khóa hành trình để không ghép Q01 của hai mùa. Các thuộc tính mùa/phần thưởng là đề xuất cho dữ liệu thật, không phải cột có sẵn trong CSV. Xem mục 4.2 và tài liệu cách tính phễu.
4. **Không xác định khi mẫu số 0**, vì không có tập đủ điều kiện để tính tỷ lệ. Nếu mẫu số dương và tử số 0, tỷ lệ mới là 0%; hai trường hợp mang ý nghĩa khác nhau nên không được trình bày như nhau.
5. Vì 40 giây chỉ mô tả ba tài khoản đạt; hai tài khoản còn lại không biến mất khỏi câu hỏi sản phẩm. Phải báo kèm 3/5, lý do không đạt và giới hạn mẫu giả lập; không suy rộng thành trải nghiệm của mọi người chơi.
6. **Không.** Độ phân giải giúp kiểm tra thứ tự sát nhau, không thay hợp đồng thời lượng hay chứng minh công cụ áp dụng đúng biên bao gồm 60 giây. U03 và U04 vẫn phải được đối chiếu riêng, cùng trạng thái cấu hình và timestamp.

</details>

## Checklist nghiệm thu

- [ ] Hợp đồng ghi rõ tài khoản duy nhất, tử số, mẫu số và `0 < Δt <= 60 giây`.
- [ ] Tập đầu vào là tài khoản có `eligible` ngày 12/04/2027 theo UTC+7; mẫu kiểm tra giữ đủ U01–U05.
- [ ] Cấu hình chính là `eligible → confirmed`, This order, cho phép sự kiện xen giữa, không bắt buộc `tap`.
- [ ] Cửa sổ vẫn là 60 giây từ `eligible`; không tăng lên 61 giây để làm khớp kết quả.
- [ ] Định danh nối nhất quán; hai xác nhận U01 chỉ đóng góp một tài khoản và lấy 30 giây khi mô tả thời lượng hợp lệ đầu tiên.
- [ ] Đã kiểm tra riêng U02 61 giây, U03 đúng 60 giây và U04 −1 giây bằng timestamp gốc.
- [ ] Không cắt mất xác nhận U05 ngày 13/04; chênh lệch qua nửa đêm vẫn là 40 giây.
- [ ] Kết quả chuẩn ghi đủ tập `{U01,U03,U05}`, 3/5 và trung vị 40 giây; không chỉ so phần trăm tổng.
- [ ] Đã lưu timezone, đơn vị đếm, bộ lọc, tùy chọn độ phân giải và nguồn/mức đầy đủ của dữ liệu; không lộ khóa truy cập hay dữ liệu cá nhân.
- [ ] Kết quả UI và SQL đã chạy được phân biệt với tính tay/cấu hình dự kiến; phần chưa quan sát được ghi đúng trạng thái.
- [ ] Phễu có `tap` được đặt tên riêng; không dùng mẫu phép đo làm bằng chứng cải thiện hoặc gộp với hai đợt ra mắt.
- [ ] Người phụ trách phân tích xác nhận phép đo và sai khác; PM duyệt phạm vi sử dụng, còn cấp thưởng đúng và khả năng tiếp cận được nghiệm thu riêng.

## Tài liệu tham khảo

1. [Amplitude: Build a funnel analysis](https://amplitude.com/docs/analytics/charts/funnel-analysis/funnel-analysis-build) — Tra cứu cách chọn sự kiện, thứ tự, phân đoạn và cấu hình loại trừ khi dựng Funnel Analysis.
2. [Amplitude: How Amplitude computes funnels](https://amplitude.com/docs/analytics/charts/funnel-analysis/funnel-analysis-how-amplitude-computes) — Đối chiếu This order, Any order, Exact order và phạm vi áp dụng của bộ lọc.
3. [Amplitude: Interpret your funnel analysis](https://amplitude.com/docs/analytics/charts/funnel-analysis/funnel-analysis-interpret) — Tra cứu điều khiển cửa sổ chuyển đổi, Conversion, Time to Convert và điều kiện dùng Millisecond resolution.
4. [Amplitude: How Amplitude handles simultaneous events in a funnel](https://amplitude.com/docs/analytics/charts/funnel-analysis/funnel-analysis-how-amplitude-handles-simultaneous-events) — Kiểm tra cơ chế sự kiện gần nhau và tùy chọn độ phân giải khi đối chiếu thứ tự timestamp.
5. [Amplitude: Funnel Analysis FAQ](https://amplitude.com/docs/analytics/charts/funnel-analysis/faq) — Tra cứu đơn vị đếm, cửa sổ trượt, cách ước lượng trung vị và sự khác nhau giữa dữ liệu phễu với bảng sự kiện.
6. [Amplitude: Export API](https://amplitude.com/docs/apis/analytics/export) — Phân biệt sự kiện gốc với kết quả biểu đồ và kiểm tra vai trò `server_upload_time` trong khoảng xuất dữ liệu UTC.
