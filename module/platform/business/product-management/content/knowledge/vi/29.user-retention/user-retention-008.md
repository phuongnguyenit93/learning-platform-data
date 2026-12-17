# Xác định tín hiệu rủi ro và can thiệp trước khi người dùng rời bỏ

> **Trọng tâm bài học:** Nối tín hiệu suy giảm nhận giá trị với một giả thuyết rào cản, một hành động hỗ trợ và phép đo kết quả giữ chân. **Nguyên tắc cốt lõi:** Chỉ cảnh báo khi dữ liệu và nhịp sử dụng đủ tin cậy; điểm rủi ro không chứng minh nguyên nhân, còn việc quay lại sau hỗ trợ không tự chứng minh tác động của hỗ trợ.

## Mục tiêu học tập

- Định nghĩa đối tượng, sự kiện rời bỏ và khoảng thời gian cần dự báo.
- Chọn tín hiệu sớm gắn với giá trị cốt lõi thay vì chỉ đếm lượt mở ứng dụng.
- Thiết kế luật cảnh báo có phân khúc, kiểm tra dữ liệu và giới hạn tiếp xúc.
- Ghép giả thuyết nguyên nhân với can thiệp có thể kiểm chứng.
- Đo tác động tăng thêm bằng nhóm đối chứng, đồng thời bảo vệ trải nghiệm và quyền lựa chọn của người dùng.

## 1. Bối cảnh và bài toán sản phẩm

Một người dùng ngừng mở ứng dụng có thể đã hết nhu cầu, đang nghỉ phép, gặp lỗi, không còn thấy giá trị hoặc đã chuyển sang giải pháp khác. Cùng một biểu hiện nhưng nguyên nhân và cách hỗ trợ có thể rất khác nhau. Gửi thông báo giống nhau cho tất cả thường chỉ làm tăng số lần tiếp xúc, chưa chắc tăng giá trị mà họ nhận được.

Trong quản lý sản phẩm, phát hiện sớm rủi ro rời bỏ có ba mục đích liên tiếp:

1. Nhận ra trải nghiệm hoặc kết quả của người dùng đang lệch khỏi nhịp bình thường.
2. Kiểm chứng giả thuyết về rào cản khiến họ khó tiếp tục nhận giá trị.
3. Thử một can thiệp phù hợp, rồi dùng kết quả để quyết định tiếp tục, sửa hay dừng.

Một điểm rủi ro cao chỉ hỗ trợ ưu tiên điều tra. Nó không tự chứng minh nguyên nhân rời bỏ và không đảm bảo người dùng sẽ hưởng lợi từ việc được liên hệ.

Các ngưỡng và số liệu bên dưới đều là ví dụ học tập giả định, không phải chuẩn chung cho mọi sản phẩm.

## 2. Định nghĩa rời bỏ trước khi tìm tín hiệu

### 2.1. Chọn đúng đơn vị phân tích

Đơn vị phân tích là đối tượng mà nhóm sản phẩm muốn giữ chân và sẽ đo kết quả.

| Sản phẩm | Đơn vị có thể dùng | Điều cần tránh |
|---|---|---|
| Ứng dụng học tập cá nhân | Người học | Coi một lần nghỉ ngắn là rời bỏ vĩnh viễn |
| Phần mềm quản lý công việc cho doanh nghiệp | Tài khoản doanh nghiệp hoặc nhóm | Thấy một thành viên giảm dùng rồi kết luận cả doanh nghiệp có nguy cơ |
| Dịch vụ thuê bao | Thuê bao hoặc tài khoản thanh toán | Trộn lỗi thanh toán với quyết định không muốn dùng nữa |
| Sản phẩm có nhiều vai trò | Đơn vị kết hợp tài khoản và vai trò | So tần suất của quản trị viên với người thao tác hằng ngày |

Trong sản phẩm doanh nghiệp, cần liên kết dữ liệu người dùng lên tài khoản. Việc một quản trị viên ngừng hoạt động có ý nghĩa khác nhau nếu nhóm vẫn hoàn thành công việc hoặc nếu toàn bộ quy trình đã ngừng chạy.

### 2.2. Viết định nghĩa có thể tính được

Một định nghĩa vận hành cần nêu:

- **Đối tượng đủ điều kiện:** ví dụ tài khoản đã từng đạt mốc nhận giá trị, chưa đóng và có đủ lịch sử quan sát.
- **Hành vi giá trị:** kết quả mà người dùng thực sự cần, không chỉ hành vi dễ ghi nhận.
- **Cửa sổ thời gian:** bao lâu không nhận giá trị thì được xem là gián đoạn hoặc rời bỏ theo định nghĩa.
- **Ngoại lệ:** tạm dừng theo yêu cầu, mùa vụ, kế hoạch dùng theo đợt, dữ liệu không đầy đủ.
- **Thời điểm ghi nhận:** theo ngày hành vi xảy ra hay ngày dữ liệu tới hệ thống.

Ví dụ với phần mềm báo cáo cho nhóm:

> Tài khoản đã được kích hoạt được xem là gián đoạn sử dụng nếu không tạo và chia sẻ thành công báo cáo nào trong 28 ngày liên tiếp. Hủy gia hạn là một kết quả thương mại riêng, được đo song song.

Ở đây, “gián đoạn sử dụng” và “hủy gia hạn” không được dùng thay thế nhau. Tài khoản có thể ít dùng nhưng vẫn còn hợp đồng; cũng có thể báo hủy nhưng tiếp tục sử dụng tới cuối kỳ.

### 2.3. Phân biệt tín hiệu sớm, tín hiệu muộn và kết quả

- **Tín hiệu sớm:** xuất hiện khi vẫn còn thời gian hỗ trợ, như liên tục thất bại ở thao tác cốt lõi hoặc nhịp sử dụng giảm mạnh so với chính người dùng.
- **Tín hiệu muộn:** gần hoặc sau quyết định rời bỏ, như bắt đầu xuất toàn bộ dữ liệu, mở trang hủy hoặc gửi yêu cầu chấm dứt.
- **Kết quả:** đã thỏa định nghĩa rời bỏ, hết hạn hợp đồng hoặc không còn giao dịch trong cửa sổ đã chọn.

Phân loại phụ thuộc mục tiêu. Yêu cầu hủy có thể là kết quả của mô hình dự báo ý định hủy, nhưng vẫn là tín hiệu cho quy trình hỗ trợ trước ngày đóng tài khoản. Không đưa dữ liệu phát sinh sau thời điểm chấm điểm vào dự báo sớm.

## 3. Xây dựng bản đồ tín hiệu gắn với giá trị

### 3.1. Bắt đầu từ hành trình nhận giá trị

Hãy mô tả chuỗi đơn giản:

```text
Có nhu cầu → Bắt đầu công việc → Hoàn thành thao tác → Nhận kết quả → Có lý do quay lại
```

Tại mỗi điểm, đặt câu hỏi: điều gì có thể khiến người dùng không tới được bước tiếp theo? Một tín hiệu hữu ích phải hỗ trợ một giả thuyết đủ cụ thể để nhóm có thể kiểm chứng và hành động.

| Nhóm tín hiệu | Ví dụ | Giả thuyết cần kiểm chứng | Bẫy diễn giải |
|---|---|---|---|
| Giảm nhận giá trị | Số báo cáo được chia sẻ giảm so với lịch sử | Quy trình không còn phù hợp hoặc đầu ra kém hữu ích | Nhu cầu công việc có thể tạm giảm |
| Tăng ma sát | Nhiều lần tạo báo cáo nhưng thất bại | Lỗi hoặc bước nhập dữ liệu gây cản trở | Người dùng có thể đang thử tính năng mới |
| Mất nhịp quay lại | Vượt khoảng cách thường thấy giữa hai lần hoàn thành công việc | Người dùng không còn duy trì thói quen | Cần xét cuối tuần, ngày nghỉ và mùa vụ |
| Giảm độ gắn kết của nhóm | Người điều phối ngừng dùng, không có người thay thế | Nhóm mất người duy trì quy trình | Có thể chỉ là đổi vai trò nội bộ |
| Hỗ trợ chưa giải quyết | Vấn đề cốt lõi mở lại nhiều lần | Người dùng không thể hoàn thành việc cần làm | Nhiều yêu cầu cũng có thể đến từ nhóm dùng rất sâu |
| Thanh toán và quyền truy cập | Gia hạn thất bại, quyền sử dụng sắp gián đoạn | Người dùng vẫn muốn dùng nhưng bị chặn | Không nên xử lý giống trường hợp chủ động rời bỏ |
| Phản hồi trực tiếp | Người dùng nói đầu ra không còn đáp ứng nhu cầu | Giá trị hoặc định vị lệch khỏi công việc thực tế | Một câu trả lời không đại diện mọi phân khúc |

Tín hiệu định tính giúp hiểu bối cảnh; tín hiệu hành vi giúp xác định quy mô và thời điểm. Nên kết hợp chúng thay vì coi một trong hai là toàn bộ bằng chứng.

### 3.2. So với nhịp bình thường của phân khúc và của chính người dùng

Cùng mức “không hoạt động bảy ngày” có thể rất đáng lo với công cụ dùng hằng ngày nhưng hoàn toàn bình thường với công cụ dùng cuối tháng.

Có thể bắt đầu bằng hai thước đo:

**Mức giảm hành vi giá trị:**

```text
Mức giảm = 1 − (số lần hoàn thành gần đây / số lần kỳ vọng ở kỳ tương đương)
```

Nếu tài khoản thường chia sẻ 10 báo cáo trong mỗi khoảng 14 ngày tương đương nhưng gần đây chỉ còn 4, mức giảm là 60%. Không tính tỷ lệ nếu mẫu số bằng 0; tài khoản chưa có lịch sử cần luật riêng.

**Tỷ số khoảng cách sử dụng:**

```text
Tỷ số khoảng cách = số ngày từ lần nhận giá trị gần nhất
                   / khoảng cách điển hình giữa hai lần nhận giá trị
```

Nếu tài khoản thường nhận giá trị mỗi ba ngày nhưng đã chín ngày chưa quay lại, tỷ số là 3. Chọn cách tính “điển hình”, chẳng hạn trung vị, và yêu cầu số quan sát tối thiểu. Dữ liệu quá ít không đủ để tạo một đường cơ sở đáng tin cậy.

Cả hai chỉ là đặc trưng mô tả. Ngưỡng nào có giá trị dự báo phải được kiểm tra trên dữ liệu phù hợp. Với sản phẩm theo mùa, cần so kỳ tương đương thay vì mặc định lấy kỳ liền trước.

### 3.3. Phân khúc tối thiểu cần xem xét

- Giai đoạn vòng đời: mới kích hoạt, đã hình thành nhịp sử dụng, sử dụng lâu năm.
- Công việc cần giải quyết và tần suất nhu cầu dự kiến.
- Vai trò người dùng và quy mô tài khoản.
- Loại gói, thời điểm gia hạn và trạng thái tạm dừng.
- Bối cảnh lỗi, thay đổi sản phẩm hoặc thay đổi đo lường.

Không chia nhỏ đến mức mỗi nhóm chỉ còn vài trường hợp. Nếu chưa đủ dữ liệu để kiểm chứng từng phân khúc, cần ghi rõ bất định và dùng cảnh báo thận trọng hơn.

## 4. Thiết kế cửa sổ quan sát mà không nhìn vào tương lai

### 4.1. Ba khoảng thời gian khác nhau

Tại thời điểm chấm điểm `t0`, cần phân biệt:

1. **Cửa sổ quan sát:** dữ liệu đã biết trước hoặc tại `t0` để tính tín hiệu.
2. **Khoảng đệm can thiệp:** thời gian tối thiểu để xử lý cảnh báo và người dùng có cơ hội nhận hỗ trợ.
3. **Cửa sổ kết quả:** giai đoạn tương lai dùng để gán nhãn rời bỏ hoặc đo giữ chân.

Ví dụ thiết kế giả định:

```text
28 ngày lịch sử              7 ngày xử lý             28 ngày kết quả
───────────────────────────|───────────────────────|───────────────────────────
                          t0                     t0 + 7                    t0 + 35
                Chấm điểm bằng dữ liệu đã có          Đo kết quả đã định nghĩa
```

Nếu mục tiêu là dự báo rời bỏ trong cửa sổ từ `t0 + 7` đến `t0 + 35`, phải nêu riêng cách xử lý những tài khoản rời bỏ trong bảy ngày đầu. Không âm thầm loại chúng để làm kết quả trông tốt hơn. Chúng có thể thuộc một quy trình cứu trợ khẩn cấp khác; khi báo cáo vẫn cần thể hiện số trường hợp không còn đủ thời gian can thiệp.

Một thiết kế đơn giản hơn có thể dự báo kết quả trong 28 ngày sau `t0` và đo thêm số ngày từ cảnh báo tới kết quả. Dù dùng thiết kế nào, nhãn phải được viết đủ rõ để người phân tích khác tính lại được.

### 4.2. Những dạng rò rỉ dữ liệu thường gặp

Rò rỉ dữ liệu xảy ra khi quá trình đánh giá sử dụng thông tin mà hệ thống thực tế chưa thể biết lúc đưa ra quyết định.

Ví dụ:

- Dùng lý do hủy được thu thập sau ngày hủy làm đặc trưng dự báo trước ngày hủy.
- Tính tổng hoạt động của cả tháng cho cảnh báo phát ở giữa tháng.
- Dùng trạng thái “đã rời bỏ” cập nhật sau này trong bảng khách hàng hiện tại.
- Chia ngẫu nhiên các dòng thời gian của cùng một tài khoản vào cả tập huấn luyện và tập kiểm tra mà không xét mục tiêu triển khai.
- Dùng ngày sự kiện nhưng bỏ qua việc dữ liệu chỉ đến hệ thống vài ngày sau đó.

Khi xây dựng tập đánh giá, lưu một ảnh chụp dữ liệu đúng thời điểm. Với bài toán triển khai theo thời gian, nên đánh giá trên giai đoạn sau giai đoạn dùng để xây luật hoặc huấn luyện. Nếu muốn tuyên bố hiệu quả cho tài khoản hoàn toàn mới, cần kiểm tra thêm việc tách tài khoản giữa các tập.

### 4.3. Chỉ gán nhãn khi đã đủ thời gian quan sát

Một tài khoản mới đi qua năm ngày sau `t0` chưa thể được kết luận là “không rời bỏ trong 28 ngày”. Đây là quan sát chưa hoàn tất, không phải trường hợp âm tính chắc chắn.

Với cách phân loại theo cửa sổ cố định, chỉ dùng các mẫu đã đi hết cửa sổ kết quả và đủ độ trễ dữ liệu cho phép khi tính chất lượng dự báo. Những trường hợp chưa đủ thời gian cần chờ hoặc dùng phương pháp phân tích phù hợp với dữ liệu bị kiểm duyệt theo thời gian. Báo cáo tỷ lệ thiếu dữ liệu và quy tắc loại trừ để tránh che giấu nhóm khó đo lường.

## 5. Từ tín hiệu thành cơ chế cảnh báo

### 5.1. Có thể bắt đầu bằng luật dễ hiểu

Không nhất thiết phải có mô hình máy học. Một luật đơn giản, có lý do và có quy trình xử lý thường là điểm bắt đầu dễ kiểm chứng hơn một điểm số khó giải thích.

Ví dụ luật thử nghiệm cho tài khoản đã có nhịp sử dụng ổn định:

```text
Đủ điều kiện:
- Đã từng nhận giá trị cốt lõi.
- Có đủ lịch sử để xác định nhịp bình thường.
- Không ở trạng thái tạm dừng theo yêu cầu.
- Dữ liệu quan trọng đã qua kiểm tra chất lượng.

Đưa vào hàng đợi xem xét nếu:
- Lượng hành vi giá trị giảm ít nhất 50% so với kỳ tương đương;
VÀ
- Khoảng cách từ lần nhận giá trị gần nhất lớn hơn 2 lần nhịp thông thường.

Ưu tiên xử lý ma sát nếu:
- Đồng thời có nhiều lần thất bại ở thao tác cốt lõi.
```

Các ngưỡng 50% và 2 lần chỉ là điểm khởi đầu minh họa. Luật này không phù hợp với người dùng mới chưa có đường cơ sở. Cũng không nên dùng nó cho một tác vụ chỉ phát sinh mỗi quý nếu cửa sổ quan sát chỉ vài tuần.

### 5.2. Tách điểm rủi ro khỏi quyết định can thiệp

Một quy trình có thể gồm:

```mermaid
flowchart TD
    A["Tín hiệu thay đổi giá trị"] --> B{"Dữ liệu hợp lệ?"}
    B -- "Không" --> C["Chờ và sửa dữ liệu"]
    B -- "Có" --> D["Ước lượng rủi ro theo phân khúc"]
    D --> E["Xác minh rào cản có thể xử lý"]
    E --> F{"Có can thiệp phù hợp và đủ điều kiện?"}
    F -- "Không" --> G["Ghi lý do và không liên hệ"]
    F -- "Có" --> H["Phân nhóm và hỗ trợ có giới hạn"]
    H --> I["Đo kết quả đã trưởng thành"]
    I --> J{"Tăng giá trị mà không gây hại?"}
    J -- "Có" --> K["Mở rộng có kiểm soát"]
    J -- "Không hoặc chưa rõ" --> L["Dừng hoặc sửa giả thuyết"]
    K --> M["Đưa rào cản lặp lại vào lộ trình"]
    L --> E
```

Trong đó:

- **Rủi ro:** khả năng xảy ra kết quả không mong muốn theo định nghĩa.
- **Khả năng can thiệp:** nhóm có giải pháp phù hợp với rào cản hiện tại hay không.
- **Tác động tăng thêm:** can thiệp làm kết quả tốt hơn bao nhiêu so với không can thiệp.
- **Ưu tiên xử lý:** còn phụ thuộc mức độ ảnh hưởng, thời gian, năng lực hỗ trợ và rủi ro gây phiền.

Người có rủi ro cao nhất có thể đã quyết định dừng vì không còn nhu cầu. Người có rủi ro vừa phải nhưng đang mắc một lỗi có thể dễ được hỗ trợ hơn. Không mặc định xếp điểm rủi ro cao nhất đồng nghĩa với hiệu quả giữ chân cao nhất.

### 5.3. Một cảnh báo cần đủ thông tin để hành động

Mỗi cảnh báo nên có:

| Trường | Mục đích |
|---|---|
| Đơn vị và thời điểm chấm điểm | Biết đang đánh giá ai và khi nào |
| Phiên bản luật hoặc mô hình | Truy nguyên vì sao cảnh báo xuất hiện |
| Tín hiệu và đường cơ sở | Hiểu mức thay đổi thay vì chỉ thấy nhãn “cao” |
| Tình trạng dữ liệu | Tránh xử lý nhầm do thiếu sự kiện hoặc độ trễ |
| Giả thuyết rào cản | Gợi ý cần điều tra điều gì, không khẳng định nguyên nhân |
| Can thiệp đủ điều kiện | Giới hạn những hành động được phép dùng |
| Chủ sở hữu và hạn xử lý | Không để cảnh báo nằm trong bảng mà không ai theo dõi |
| Lịch sử tiếp xúc và kết quả | Ngăn gửi lặp, đo tác động và học từ phản hồi |

Các trạng thái vận hành có thể là: mới phát hiện, cần xác minh, được giao xử lý, đã hỗ trợ, đang chờ kết quả, đóng hoặc loại trừ có lý do.

## 6. Đánh giá chất lượng tín hiệu và chọn ngưỡng

### 6.1. Đọc đúng bốn nhóm dự báo

Giả sử đánh giá trên 1.000 tài khoản giả định đã đi hết cửa sổ kết quả:

| | Thực tế rời bỏ | Thực tế không rời bỏ | Tổng |
|---|---:|---:|---:|
| Có cảnh báo | 40 | 60 | 100 |
| Không cảnh báo | 10 | 890 | 900 |
| Tổng | 50 | 950 | 1.000 |

Ta có:

- Tỷ lệ rời bỏ chung: `50 / 1.000 = 5%`.
- Độ chính xác trong nhóm cảnh báo, hay **precision**: `40 / 100 = 40%`.
- Tỷ lệ phát hiện trong số trường hợp rời bỏ, hay **recall**: `40 / 50 = 80%`.
- Mức tập trung rủi ro, hay **lift**: `40% / 5% = 8 lần`.
- Độ chính xác toàn bộ, hay **accuracy**: `(40 + 890) / 1.000 = 93%`.

Nếu hệ thống luôn đoán “không rời bỏ”, accuracy sẽ là 95% nhưng không phát hiện được trường hợp rời bỏ nào. Vì vậy, accuracy cao không đủ để chọn cơ chế cảnh báo khi kết quả rời bỏ tương đối hiếm.

Trong ví dụ, 60 tài khoản cảnh báo nhưng không rời bỏ là dự báo dương tính giả theo nhãn quan sát, chưa chứng minh mọi hỗ trợ dành cho họ đều vô ích. Nếu họ đã được can thiệp trong giai đoạn đánh giá, kết quả còn có thể đã chịu ảnh hưởng của can thiệp. Phải phân biệt đánh giá dự báo trong dữ liệu chưa bị tác động với đánh giá cả quy trình hỗ trợ.

### 6.2. Ngưỡng là quyết định vận hành

Hạ ngưỡng thường tăng số cảnh báo và có thể tăng tỷ lệ phát hiện, nhưng cũng làm tăng số trường hợp cần xem xét. Cần đánh giá các phương án với:

- Số tài khoản được cảnh báo mỗi tuần.
- Chất lượng nhóm cảnh báo trong từng phân khúc.
- Thời gian từ cảnh báo tới khi rời bỏ, không chỉ khả năng dự báo đúng.
- Năng lực phản hồi đúng hạn của đội hỗ trợ.
- Chi phí cơ hội của bỏ sót và chi phí gây phiền cho người chưa cần giúp.
- Mức tác động tăng thêm đã đo được của từng can thiệp.

Một hệ thống phát hiện đúng nhưng báo sau khi người dùng đã mất quyền truy cập không đáp ứng mục tiêu can thiệp sớm. Ngược lại, cảnh báo sớm hơn nhiều nhưng hầu hết không liên quan có thể làm đội xử lý bỏ qua mọi cảnh báo.

### 6.3. Nếu dùng điểm xác suất, kiểm tra độ khớp

Nếu mô hình dự báo một nhóm có xác suất rời bỏ khoảng 30%, trong nhiều đợt đánh giá đủ lớn, tỷ lệ rời bỏ của nhóm đó nên gần mức dự báo theo định nghĩa và cửa sổ đã chọn. Đây là kiểm tra **độ hiệu chỉnh xác suất**.

Một điểm 80/100 do nhóm tự đặt không tự động có nghĩa là xác suất rời bỏ 80%. Khi chưa có kiểm chứng, chỉ nên gọi đó là điểm xếp hạng rủi ro. Không trình bày điểm số nội bộ như một sự thật chắc chắn về ý định của từng người.

## 7. Ghép can thiệp với giả thuyết nguyên nhân

### 7.1. Ưu tiên tháo rào cản nhận giá trị

| Giả thuyết | Can thiệp có thể thử | Chỉ số gần để chẩn đoán | Kết quả giữ chân cần đo |
|---|---|---|---|
| Lỗi ngăn hoàn thành công việc | Sửa lỗi, khôi phục dữ liệu hoặc hướng dẫn cách xử lý phù hợp | Tỷ lệ hoàn thành thành công | Có tiếp tục nhận giá trị ở kỳ sau không |
| Người dùng chưa hiểu bước tiếp theo | Hướng dẫn theo đúng bước đang mắc | Tỷ lệ vượt qua bước đó | Có tự hoàn thành công việc tiếp theo không |
| Đầu ra chưa phù hợp | Gợi ý cấu hình hoặc mẫu sát nhu cầu đã biết | Tỷ lệ sử dụng đầu ra | Có duy trì công việc cốt lõi không |
| Nhóm mất người điều phối | Hỗ trợ quản trị viên chuyển giao vai trò theo quyền hạn | Quy trình có người phụ trách hợp lệ | Tài khoản có tiếp tục tạo giá trị không |
| Thanh toán thất bại | Thông báo rõ và hướng dẫn cập nhật phương thức qua luồng an toàn | Tỷ lệ khôi phục quyền truy cập | Có tiếp tục sử dụng sau khôi phục không |
| Nhu cầu đã kết thúc hoặc tạm ngưng | Cho phép tạm dừng, xuất dữ liệu hoặc kết thúc thuận tiện | Người dùng hoàn tất lựa chọn mong muốn | Đo kết quả đúng phân khúc, không ép giữ bằng ma sát |

Ưu đãi giá chỉ xử lý được một số vấn đề về khả năng chi trả hoặc cảm nhận giá trị so với giá. Nó không sửa được lỗi, thiếu niềm tin hoặc một công việc mà sản phẩm không hỗ trợ. Nếu giảm giá được thử nghiệm, phải tính chi phí và nguy cơ người dùng chỉ ở lại ngắn hạn.

### 7.2. Thiết kế một thẻ can thiệp

Mỗi phương án nên được mô tả đủ để nhóm sản phẩm, thiết kế, kỹ thuật và hỗ trợ thống nhất cách chạy:

- **Đối tượng:** ai đủ điều kiện và ai bị loại trừ.
- **Tín hiệu:** sự kiện nào kích hoạt, xét trong cửa sổ nào.
- **Giả thuyết:** người dùng đang không hoàn thành được điều gì, vì sao có thể như vậy.
- **Nội dung hỗ trợ:** hành động cụ thể, không chỉ tên chiến dịch.
- **Thời điểm và kênh:** hỗ trợ trong đúng bối cảnh nếu có thể; chỉ liên hệ qua kênh phù hợp với quyền lựa chọn của người dùng.
- **Điều kiện dừng:** đã phục hồi, đã từ chối, vừa được hỗ trợ hoặc không còn đủ điều kiện.
- **Cách đo:** chỉ số chính, chỉ số bảo vệ, thời gian theo dõi và nhóm so sánh.
- **Chủ sở hữu:** ai xử lý và ai quyết định tạm ngừng khi có vấn đề.

Ví dụ giả định: tài khoản giảm hành vi chia sẻ báo cáo và đồng thời có lỗi kết nối nguồn dữ liệu. Can thiệp đầu tiên là hiển thị trạng thái kết nối, đưa ra bước khắc phục phù hợp và cung cấp hỗ trợ nếu chưa giải quyết được. Không bắt đầu bằng một thông báo chung “Hãy quay lại ngay” hoặc giảm giá tự động.

### 7.3. Khi nào nên sửa sản phẩm thay vì thêm chiến dịch?

Nếu cùng một rào cản lặp lại ở nhiều người, giải pháp giữ chân có thể thuộc lộ trình sản phẩm: giảm lỗi, cải thiện hiệu năng, làm rõ trạng thái hoặc đơn giản hóa quy trình. Cảnh báo chỉ là cơ chế phát hiện và hỗ trợ trong lúc nguyên nhân gốc chưa được giải quyết.

Trong ưu tiên tính năng, ghi rõ quy mô người bị ảnh hưởng, mức độ ngăn cản nhận giá trị, độ tin cậy của bằng chứng và công sức sửa. Không lấy tương quan giữa một tín hiệu với rời bỏ làm bằng chứng duy nhất để đưa một tính năng lớn vào lộ trình.

## 8. Đo can thiệp bằng tác động tăng thêm

### 8.1. Vì sao tỷ lệ quay lại sau liên hệ chưa đủ?

Một số người sẽ tự quay lại dù không nhận hỗ trợ. Nếu chọn toàn những người còn dễ quay lại rồi đếm số người trở lại, chiến dịch có thể trông hiệu quả dù không tạo ra thay đổi nào.

Mặt khác, người có rủi ro cao nhất thường có kết quả tự nhiên kém hơn nhóm không được liên hệ. So trực tiếp hai nhóm đó cũng không chứng minh can thiệp thất bại. Cần một thiết kế so sánh phù hợp.

### 8.2. Thiết kế thử nghiệm cơ bản

1. Xác định nhóm đủ điều kiện theo tín hiệu và quyền liên hệ trước khi phân nhóm.
2. Chọn đơn vị phân nhóm trùng với đơn vị có thể chịu ảnh hưởng. Với tài khoản có nhiều thành viên, thường cần phân theo tài khoản để hạn chế ảnh hưởng chéo.
3. Phân ngẫu nhiên vào nhóm can thiệp và nhóm đối chứng. Nhóm đối chứng vẫn được nhận hỗ trợ tiêu chuẩn và xử lý sự cố cần thiết; không cố ý để người dùng tiếp tục chịu lỗi nghiêm trọng.
4. Ghi trước chỉ số chính, cửa sổ đo, mức cải thiện cần quan tâm, cách phân tích và điều kiện dừng vì gây hại.
5. Theo dõi các đối tượng theo nhóm được phân ban đầu, kể cả người không mở thông báo. Đây là cách phân tích theo phân nhóm ban đầu, tránh chỉ giữ người phản hồi tích cực.
6. Đợi cửa sổ kết quả hoàn tất, đánh giá độ bất định và kiểm tra chỉ số bảo vệ trước khi mở rộng.

Nếu không thể phân ngẫu nhiên, có thể tìm nhóm so sánh tương đồng hoặc phân tích theo thiết kế quan sát thích hợp. Khi báo cáo phải nêu rõ khả năng còn yếu tố gây nhiễu; không gọi mọi chênh lệch quan sát được là tác động nhân quả.

### 8.3. Ví dụ tính chênh lệch

Giả sử 1.000 tài khoản đủ điều kiện được phân ngẫu nhiên, theo dõi đầy đủ trong cửa sổ đã định nghĩa:

| Nhóm | Số tài khoản | Có hành vi giá trị trong cửa sổ kết quả | Tỷ lệ |
|---|---:|---:|---:|
| Can thiệp | 500 | 210 | 42% |
| Đối chứng | 500 | 180 | 36% |

Chênh lệch quan sát được:

```text
Tăng tuyệt đối = 42% − 36% = 6 điểm phần trăm
Tăng tương đối = (42% − 36%) / 36% ≈ 16,7%
Số tài khoản tăng thêm ước tính trong nhóm can thiệp = 500 × 6% = 30
```

Không được nói toàn bộ 210 tài khoản quay lại là nhờ can thiệp. Con số 30 là ước lượng từ chênh lệch giữa hai nhóm, không phải danh sách 30 tài khoản mà ta biết chắc đã được “cứu”.

Đây mới là ước lượng điểm. Kết luận mở rộng còn cần khoảng tin cậy hoặc cách lượng hóa bất định đã chọn trước, chất lượng phân nhóm, dữ liệu đầy đủ và kiểm tra tác hại. Đồng thời, “có hành vi giá trị trong một cửa sổ” chỉ là định nghĩa kết quả của ví dụ; muốn tuyên bố giữ chân bền vững phải theo dõi thêm các kỳ liên quan.

### 8.4. Bảng chỉ số nên dùng

| Lớp đo | Ví dụ | Ý nghĩa |
|---|---|---|
| Chất lượng phát hiện | Precision, recall, độ sớm của cảnh báo | Hệ thống có nhận diện đúng và còn kịp hỗ trợ không |
| Năng lực vận hành | Tỷ lệ cảnh báo được xem xét đúng hạn, thời gian xử lý | Quy trình có thực thi được không |
| Hiệu quả trước mắt | Hoàn thành bước bị chặn, phục hồi kết nối | Rào cản có được gỡ không |
| Kết quả chính | Chênh lệch giữ chân hoặc rời bỏ giữa hai nhóm | Can thiệp có thay đổi kết quả theo mục tiêu không |
| Chất lượng dài hơn | Duy trì hành vi giá trị qua kỳ tiếp theo | Kết quả có kéo dài sau lần quay lại đầu tiên không |
| Chỉ số bảo vệ | Từ chối nhận tin, khiếu nại, số lần tiếp xúc, chi phí hỗ trợ | Có gây hại hoặc làm giảm chất lượng trải nghiệm không |

Lượt mở thông báo và lượt nhấp giúp chẩn đoán luồng tiếp xúc. Chúng không thể thay thế kết quả giữ chân.

## 9. An toàn dữ liệu, quyền lựa chọn và giới hạn tiếp xúc

Một hệ thống giữ chân tốt phải giúp người dùng đạt mục tiêu, không khiến họ khó rời đi.

- Chỉ thu thập dữ liệu cần thiết cho mục đích đã xác định và phù hợp với lựa chọn của người dùng. Không đưa nội dung riêng tư vào điểm rủi ro chỉ vì có thể truy cập.
- Hạn chế quyền xem cảnh báo, thời gian lưu và mức chi tiết; ưu tiên tín hiệu tổng hợp khi đủ dùng.
- Không suy diễn đặc điểm nhạy cảm từ dấu hiệu hành vi để tạo thông điệp gây áp lực hoặc khai thác hoàn cảnh cá nhân.
- Tránh nội dung tiết lộ việc theo dõi quá mức. Thông báo trạng thái một tác vụ bị lỗi thường hữu ích hơn lời khẳng định “chúng tôi biết bạn sắp bỏ đi”.
- Áp dụng giới hạn tần suất trên toàn bộ các chiến dịch, không chỉ từng chiến dịch riêng. Khi nhiều tín hiệu cùng xuất hiện, gộp xử lý thay vì gửi nhiều thông điệp.
- Dừng liên hệ không cần thiết sau khi người dùng từ chối, khi vấn đề đã giải quyết hoặc khi có yêu cầu không nhận tin. Phân biệt hỗ trợ giao dịch cần thiết với nội dung tiếp thị theo quy định áp dụng.
- Giữ luồng tạm dừng, hủy và xuất dữ liệu rõ ràng. Không giấu lựa chọn hủy hoặc kéo dài thao tác nhằm làm đẹp số liệu giữ chân.

Các nguyên tắc này cần được cụ thể hóa bằng quy trình dữ liệu và rà soát phù hợp với thị trường triển khai. Bài học không thay thế đánh giá pháp lý cho một trường hợp thực tế.

## 10. Vận hành theo vòng học hỏi

### 10.1. Quy trình triển khai từng mức

**Mức 1: Chạy quan sát.** Tính tín hiệu nhưng chưa tự động liên hệ. Kiểm tra số cảnh báo, lỗi dữ liệu, độ sớm và các phân khúc bị gắn cờ bất thường.

**Mức 2: Xác minh thủ công có giới hạn.** Người phụ trách đọc bối cảnh cần thiết, phân loại rào cản và ghi lý do loại trừ. Nếu muốn liên hệ nghiên cứu, dùng quy trình được cho phép và tôn trọng lựa chọn tham gia.

**Mức 3: Thử nghiệm can thiệp.** Chọn một giả thuyết tương đối rõ, một hành động có thể đo và nhóm đối chứng phù hợp. Đừng thay cùng lúc quá nhiều nội dung, ngưỡng và kênh rồi không biết yếu tố nào tạo khác biệt.

**Mức 4: Mở rộng có kiểm soát.** Chỉ tự động hóa khi dữ liệu, tác dụng, khả năng xử lý và giới hạn tiếp xúc đã đủ tin cậy. Duy trì khả năng tạm ngừng hoặc quay lại hỗ trợ thủ công.

**Mức 5: Đưa phát hiện vào lộ trình.** Tổng hợp rào cản lặp lại để sửa trải nghiệm gốc, thay vì duy trì vô hạn một chiến dịch bù đắp cho sản phẩm khó dùng.

### 10.2. Ghi nhận cả các vòng phản hồi

Sau khi triển khai, can thiệp làm thay đổi dữ liệu tương lai. Nếu lấy toàn bộ kết quả sau đó để huấn luyện lại mà không ghi người nào nhận hỗ trợ, hệ thống có thể hiểu sai tín hiệu: nhóm rủi ro cao nhưng được xử lý tốt trông như ít rời bỏ hơn.

Cần lưu phiên bản luật, thời điểm phân nhóm, điều kiện đủ, can thiệp được chỉ định, hỗ trợ thực nhận và kết quả. Khi đọc dữ liệu mới, phân biệt chất lượng dự báo với hiệu quả chính sách can thiệp. Nếu dùng nhóm đối chứng duy trì, phải thiết kế phù hợp với rủi ro của can thiệp và không cắt hỗ trợ thiết yếu.

### 10.3. Những trường hợp phải xem lại hệ thống

- Cảnh báo tăng đột biến ngay sau thay đổi ghi nhận sự kiện.
- Đội hỗ trợ không xử lý kịp dù mô hình có vẻ chính xác.
- Một phân khúc bị cảnh báo nhiều vì lịch dùng khác biệt nhưng không có rủi ro tương ứng.
- Người dùng quay lại một lần rồi ngừng tiếp, trong khi lượt nhấp thông báo tăng.
- Tỷ lệ từ chối nhận tin hoặc phàn nàn tăng.
- Can thiệp trước đây hiệu quả nhưng gần đây không còn tạo chênh lệch đáng tin cậy.

Khi có dấu hiệu lỗi dữ liệu hoặc gây phiền rõ rệt, nên tạm dừng tự động hóa liên quan, xác minh nguyên nhân và chỉ tiếp tục khi đã xử lý. Không hạ tiêu chuẩn đo chỉ để giữ một chiến dịch đang chạy.

## 11. Sản phẩm mẫu: từ cảnh báo đến quyết định mở rộng

### Bối cảnh và dữ kiện đầu vào

ReportFlow là công cụ báo cáo giả định cho nhóm làm việc hằng tuần. Đơn vị xử lý là **tài khoản nhóm**, sự kiện giá trị là `report_shared_success`, được khử trùng theo mã báo cáo để việc gửi lại cho nhiều người không làm tăng giả số lần nhận giá trị.

Tại `t0`, tài khoản **RF-207** có 70 ngày lịch sử đầy đủ. Trung vị số báo cáo thành công của bốn cửa sổ 14 ngày trước cửa sổ hiện tại là 6; cửa sổ 14 ngày vừa qua có 2 báo cáo. Nhịp điển hình là 2 ngày, lần nhận giá trị gần nhất cách 7 ngày. Hệ thống ghi nhận ba lần kết nối nguồn dữ liệu thất bại trong 48 giờ vừa qua. Tài khoản không tạm dừng, không có cảnh báo mở, chưa được chủ động liên hệ trong 7 ngày và có kênh hỗ trợ phù hợp với lựa chọn đã lưu.

### Đầu ra hoàn chỉnh: thẻ quyết định RF-RISK-v1

| Thành phần | Quy tắc được chốt cho thử nghiệm này |
|---|---|
| Điều kiện vào | Tài khoản đã kích hoạt, nhu cầu ít nhất hằng tuần, đủ 70 ngày lịch sử và tối thiểu 10 khoảng cách giữa các lần nhận giá trị trong giai đoạn cơ sở; không tạm dừng |
| Cổng chất lượng | Chỉ tính khi dữ liệu quan sát đã đầy đủ tới `t0`; nếu có độ trễ hoặc thiếu sự kiện thì chuyển `CHỜ_DỮ_LIỆU`, không gán rủi ro thấp hay cao |
| Tín hiệu | Mức giảm `1 − 2/6 ≈ 66,7% ≥ 50%` **và** tỷ số khoảng cách `7/2 = 3,5 > 2`; RF-207 vào hàng đợi xác minh |
| Giả thuyết và xác minh | Lỗi kết nối có thể chặn báo cáo; kiểm tra mã lỗi và luồng thất bại trước khi kết luận. Không đọc nội dung báo cáo khi thông tin trạng thái đã đủ |
| Hành động | Kỹ thuật xử lý lỗi nền cho mọi tài khoản bị ảnh hưởng. Với tài khoản đủ điều kiện ở nhánh thử nghiệm, bổ sung hướng dẫn khôi phục theo nguồn kết nối và một lời mời hỗ trợ theo ngữ cảnh |
| Chủ sở hữu và hạn | Nhân sự phụ trách hỗ trợ tài khoản xác minh trong ngày làm việc kế tiếp; vấn đề kỹ thuật được chuyển cho nhóm phụ trách kết nối |
| Giới hạn và dừng | Tối đa một lần chủ động liên hệ mỗi tài khoản trong 7 ngày, tính gộp mọi chiến dịch. Dừng lời nhắc khi kết nối đã phục hồi, người dùng từ chối hoặc mất điều kiện; nếu vẫn lỗi thì chuyển hỗ trợ kỹ thuật, không gửi lặp |
| Dấu vết cần lưu | Mã tài khoản, `t0`, phiên bản luật, hai phép tính, trạng thái dữ liệu, lý do đủ/không đủ điều kiện, nhóm được phân, hỗ trợ thực nhận và kết quả |

Các tiêu chí nghiệm thu cho nhóm thực thi:

- **Given** RF-207 có dữ liệu đầy đủ và các giá trị trên, **When** chấm điểm, **Then** tạo đúng một cảnh báo RF-RISK-v1 với hai phép tính và người chịu trách nhiệm, chưa tự động gửi thông điệp.
- **Given** tài khoản đang có cảnh báo mở hoặc đã được liên hệ trong 7 ngày, **When** chấm điểm lại, **Then** cập nhật hồ sơ hiện có và không tạo lần tiếp xúc mới.
- **Given** kết nối đã được khôi phục, **When** hệ thống chuẩn bị hỗ trợ chủ động, **Then** bỏ qua lời nhắc lỗi đã hết và ghi lý do dừng.
- **Given** tài khoản chỉ lập báo cáo cuối tháng hoặc không có mẫu số đường cơ sở hợp lệ, **When** chạy luật tuần, **Then** loại khỏi luật này có lý do và chuyển sang quy trình phù hợp, không suy luận từ số 0.

### Đo kết quả và chốt quyết định

Thử nghiệm giả định phân ngẫu nhiên 1.000 tài khoản đủ điều kiện, 500 mỗi nhóm. Nhóm đối chứng vẫn được sửa lỗi và hỗ trợ tiêu chuẩn; thử nghiệm chỉ đo phần hướng dẫn chủ động bổ sung. Phân theo tài khoản để các thành viên cùng nhóm không nhận hai trải nghiệm trái nhau.

Chỉ số chính là tỷ lệ tài khoản có ít nhất một lần chia sẻ thành công **trong từng cửa sổ ngày 8–21 và ngày 22–35 sau phân nhóm**. Các tài khoản ngừng dùng sớm vẫn nằm trong mẫu phân tích theo nhóm ban đầu. Kết nối phục hồi trong 7 ngày là chỉ số chẩn đoán, không thay thế chỉ số chính. Chỉ đọc kết quả cuối khi đủ 35 ngày và thời gian chờ dữ liệu đã định trước là 2 ngày.

Quy tắc quyết định của ca giả định: chỉ mở rộng từng đợt nếu chênh lệch điểm ít nhất 4 điểm phần trăm, cận dưới khoảng tin cậy 95% lớn hơn 0, không có sự cố quyền liên hệ, mức tăng tỷ lệ phàn nàn không vượt 0,5 điểm phần trăm và đội hỗ trợ xử lý không quá 25 ca/ngày. Đây là ngưỡng học tập của ca, không phải chuẩn ngành.

Kết quả minh họa sau khi dữ liệu trưởng thành: nhóm can thiệp đạt `250/500 = 50%`, nhóm đối chứng đạt `200/500 = 40%`. Chênh lệch là **10 điểm phần trăm**, tương ứng **50 tài khoản tăng thêm ước tính** trong nhóm can thiệp; khoảng tin cậy xấp xỉ theo sai số chuẩn hai tỷ lệ là **[3,9; 16,1] điểm phần trăm**. Phàn nàn ở cả hai nhóm là `2/500 = 0,4%`, không phát hiện vi phạm quyền liên hệ và tải hỗ trợ là 20 ca/ngày. Chênh lệch phàn nàn bằng 0 trong mẫu không chứng minh hoàn toàn không có tác hại hiếm gặp.

Quyết định là mở rộng **từng đợt trong cùng phân khúc**, tiếp tục theo dõi phàn nàn và tải hỗ trợ; không tuyên bố hiệu quả cho phân khúc dùng theo tháng. Đồng thời đưa lỗi kết nối lặp lại vào lộ trình sửa nguyên nhân gốc. Hồ sơ RF-207 được đóng hỗ trợ khi kết nối phục hồi; kết quả giữ chân của tài khoản vẫn được theo dõi tới hết cửa sổ, không loại khỏi phân tích vì đã đóng phiếu.

### Vì sao chọn thiết kế này và xử lý ngoại lệ thế nào?

1. **Hai tín hiệu kết hợp:** giảm sản lượng và mất nhịp cùng xuất hiện giúp ưu tiên điều tra hơn một lượt đăng nhập giảm; chúng vẫn chưa chứng minh lỗi kết nối là nguyên nhân.
2. **Cổng dữ liệu và phân khúc đi trước điểm số:** tránh biến lỗi ghi nhận hoặc lịch làm việc tháng thành cảnh báo tuần. Nếu luồng sự kiện bị chậm, tạm dừng cảnh báo liên quan rồi tính lại khi dữ liệu đủ, không gửi bù hàng loạt.
3. **Sửa lỗi khác với hỗ trợ bổ sung:** không giữ lại bản sửa lỗi thiết yếu để tạo đối chứng. So sánh hai nhóm chỉ trả lời tác dụng của phần hướng dẫn bổ sung, không phải tổng tác dụng của toàn bộ việc sửa lỗi.
4. **Điều kiện dừng kiểm tra ngay trước liên hệ:** một cảnh báo đúng ở `t0` có thể đã lỗi thời lúc xử lý. Nếu tài khoản vừa từ chối liên hệ hoặc tự phục hồi, hủy lần gửi và vẫn lưu phân nhóm ban đầu.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Gắn cờ mọi tài khoản không mở ứng dụng trong 7 ngày | Nhầm lượt mở với giá trị và bỏ qua nhịp tháng; đội hỗ trợ xử lý nhiều cảnh báo không liên quan | Sai: một ngưỡng cho mọi người. Đúng: chọn sự kiện giá trị, phân khúc theo nhịp nhu cầu rồi kiểm chứng ngưỡng riêng |
| Thấy số sự kiện giảm sau khi đổi bộ ghi nhận và lập tức gửi lời nhắc | Thiếu dữ liệu bị hiểu là suy giảm nhu cầu; người dùng đang sử dụng bình thường cũng bị làm phiền | Kiểm tra độ trễ, phiên bản sự kiện và tỷ lệ mất dữ liệu trước khi chấm điểm; chuyển hồ sơ sang chờ xác minh thay vì coi thiếu là 0 |
| Dùng lý do hủy hoặc trạng thái cập nhật sau `t0` để dự báo tại `t0` | Rò rỉ thông tin tương lai khiến kết quả đánh giá tốt nhưng triển khai thất bại | Chỉ dùng thông tin đã đến hệ thống tại thời điểm chấm điểm; dựng ảnh chụp theo thời gian và đánh giá trên giai đoạn sau |
| Chọn luật có accuracy cao nhất dù hầu hết không rời bỏ | Mất cân bằng nhãn che giấu bỏ sót; luật luôn đoán không rời bỏ có thể thắng giả tạo | Đối chiếu precision, recall, độ sớm và số ca cần xử lý; dùng ma trận dự báo để đọc cả bỏ sót lẫn cảnh báo nhầm |
| Gửi giảm giá ngay cho nhóm điểm cao | Điểm rủi ro bị coi là nguyên nhân và là khả năng được cứu; giảm giá không khắc phục lỗi sản phẩm | Xác minh rào cản trước, ghép hành động phù hợp; chỉ thử ưu đãi khi có giả thuyết giá và đo cả chi phí |
| Đếm tất cả người quay lại sau liên hệ là thành công của chiến dịch | Không tính người tự quay lại; tỷ lệ phản hồi tích cực tạo ảo giác hiệu quả | Phân nhóm so sánh phù hợp, phân tích theo nhóm ban đầu và báo chênh lệch cùng độ bất định; không chỉ phân tích người mở tin |
| Mỗi chiến dịch tự cho phép một lời nhắc mỗi tuần | Tổng tiếp xúc vẫn tăng mạnh khi một tài khoản thuộc nhiều chiến dịch; gây phiền và khó truy nguyên | Dùng giới hạn tần suất cấp tài khoản trên toàn hệ thống; kiểm tra từ chối, lịch sử hỗ trợ và trạng thái phục hồi ngay trước gửi |

## Bài thực hành

Các bài độc lập dưới đây dùng dữ liệu giả định. Giữ nguyên đơn vị phân tích và dấu so sánh được nêu trong từng đề.

### Bài 1. Áp dụng luật và đọc trường hợp sát ngưỡng

Một công cụ báo cáo cho nhóm dùng “chia sẻ thành công một báo cáo” làm hành vi giá trị. Các tài khoản dưới đây đều đã được kích hoạt, dữ liệu đã kiểm tra đầy đủ và không ở trạng thái tạm dừng. Đường cơ sở có đủ lịch sử.

Luật thử nghiệm chỉ áp dụng cho nhóm có công việc phát sinh ít nhất hằng tuần:

- Hành vi giá trị trong 14 ngày gần nhất giảm **ít nhất 50%** so với mức kỳ vọng ở kỳ tương đương.
- **Đồng thời**, tỷ số khoảng cách từ lần nhận giá trị gần nhất so với nhịp điển hình phải **lớn hơn 2**.

| Tài khoản | Kỳ vọng trong 14 ngày | Thực tế 14 ngày gần nhất | Nhịp điển hình | Ngày từ lần gần nhất | Bối cảnh |
|---|---:|---:|---:|---:|---|
| A | 8 | 2 | 3 ngày | 9 ngày | Có nhiều lần kết nối dữ liệu thất bại |
| B | 6 | 5 | 3 ngày | 4 ngày | Không ghi nhận lỗi |
| C | 4 | 2 | 7 ngày | 14 ngày | Chưa rõ nguyên nhân giảm |
| D | Không áp dụng | 0 | 30 ngày | 20 ngày | Chỉ lập báo cáo cuối tháng |

**Đầu ra:** Bảng kết luận cho A–D kèm phép tính mức giảm và tỷ số khoảng cách khi áp dụng được. Giải thích riêng vì sao C chưa thỏa luật và vì sao D không thuộc phạm vi, thay vì kết luận D không có rủi ro.

### Bài 2. Không biến dữ liệu thiếu thành rủi ro

Luật áp dụng cho tài khoản có nhu cầu ít nhất hằng tuần: mức giảm hành vi giá trị trong 14 ngày phải ít nhất 50% và tỷ số khoảng cách phải lớn hơn 2. Luật yêu cầu đường cơ sở dương, tối thiểu 8 khoảng cách lịch sử và dữ liệu quan sát đầy đủ tới `t0`. Cả ba tài khoản sau đều không tạm dừng; E chưa đủ lịch sử để xác nhận nhịp, F và G đã được xác nhận thuộc nhóm nhu cầu tuần:

| Tài khoản | Dữ kiện đã biết tại `t0` |
|---|---|
| E | Mới kích hoạt 5 ngày, đường cơ sở bằng 0, chỉ có 1 khoảng cách lịch sử |
| F | Có đủ lịch sử và nhịp tuần, nhưng nguồn sự kiện chậm 48 giờ; báo cáo tạm thời cho thấy 0 hành vi trong cửa sổ |
| G | Có đủ dữ liệu, giảm 60%, tỷ số khoảng cách 2,5; đã chủ động nhận hỗ trợ hôm qua, giới hạn chung là 1 lần liên hệ trong 7 ngày |

**Đầu ra:** Với mỗi tài khoản, chọn trạng thái xử lý, có được tính hai tỷ lệ hay không và có được chủ động liên hệ mới hay không; ghi một bước tiếp theo cụ thể. Phân biệt thiếu cơ sở, thiếu dữ liệu và bị chặn tiếp xúc.

### Bài 3. Từ tín hiệu đến giả thuyết can thiệp

Tài khoản H dùng công cụ báo cáo hằng tuần, giảm từ kỳ vọng 8 xuống 2 lần chia sẻ thành công trong 14 ngày; nhịp thường là 3 ngày nhưng lần gần nhất cách 9 ngày. Dữ liệu đầy đủ, có nhiều lần kết nối dữ liệu thất bại, không tạm dừng và đủ điều kiện nhận hỗ trợ. Sau một lần hỗ trợ, H quay lại chia sẻ báo cáo.

**Đầu ra:** Viết một thẻ ngắn có giả thuyết cần kiểm chứng, bằng chứng cần xem thêm, hành động đầu tiên, một chỉ số gần, một kết quả giữ chân có cửa sổ cụ thể và điều kiện dừng. Kết luận việc H quay lại có đủ chứng minh quan hệ nhân quả không, kèm lý do.

### Bài 4. Đọc tác động tăng thêm đúng mức chắc chắn

Một đợt thử nghiệm độc lập có 300 tài khoản mỗi nhóm, được phân ngẫu nhiên và theo dõi đầy đủ. Nhóm can thiệp có 126 tài khoản đạt hành vi giá trị theo định nghĩa, nhóm đối chứng có 114. Chưa có khoảng tin cậy hay số liệu phàn nàn trong báo cáo.

**Đầu ra:** Tính hai tỷ lệ, chênh lệch tuyệt đối, mức tăng tương đối và số tài khoản tăng thêm ước tính trong nhóm can thiệp. Viết kết luận tối đa ba câu, nêu ít nhất ba kiểm tra còn thiếu trước quyết định mở rộng; không quy toàn bộ người quay lại cho can thiệp.

### Bài 5. Thiết kế quy trình đủ sức vận hành

Một sản phẩm nhóm làm việc hằng tuần có 80 cảnh báo thô/ngày. Trong đó 20 cảnh báo do luồng dữ liệu đang chậm; 15 tài khoản khác đã từ chối nhận hỗ trợ chủ động. Hai nhóm loại trừ không giao nhau. Có 45 tài khoản còn lại đủ điều kiện; đội hỗ trợ chỉ xem xét được 30 ca/ngày. Một lỗi sản phẩm có thể ảnh hưởng cả tài khoản trong và ngoài thử nghiệm, cần được sửa cho tất cả.

**Đầu ra:** Đề xuất bảng quyết định xử lý đủ 80 cảnh báo; nêu quy tắc chọn 30 trong 45 ca, cách xử lý 15 ca chưa được xem xét, chủ sở hữu và hạn kiểm tra lại. Thiết kế một phép thử hướng dẫn bổ sung có nhóm đối chứng, đơn vị phân nhóm, chỉ số chính, chỉ số bảo vệ và điều kiện tạm dừng. Không cắt hỗ trợ thiết yếu để tạo đối chứng.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1.** Chỉ A thỏa luật: mức giảm `1 − 2/8 = 75%`, tỷ số `9/3 = 3`. B giảm `1 − 5/6 ≈ 16,7%` và có tỷ số `4/3 ≈ 1,33`, không đạt cả hai điều kiện. C giảm đúng `1 − 2/4 = 50%` nhưng tỷ số `14/7 = 2`, không **lớn hơn** 2 nên chưa vào hàng đợi theo luật này. D có nhịp 30 ngày, không thuộc nhóm nhu cầu ít nhất hằng tuần; không tính mức giảm bằng cách đặt kỳ vọng tùy ý. Hai mươi ngày chưa lập báo cáo không đủ kết luận D có vấn đề, cũng không đủ khẳng định D an toàn; cần cửa sổ và luật cho nhịp tháng.

**Bài 2.** E ở trạng thái thiếu đường cơ sở: không chia cho 0 và không dùng 1 khoảng cách thay cho tối thiểu 8; chuyển theo dõi kích hoạt và tích lũy lịch sử, không chủ động liên hệ chỉ vì luật giữ chân này. F chuyển chờ dữ liệu: dù có thể tính ra một số từ bảng tạm, không dùng nó như tỷ lệ hợp lệ; xác minh luồng ghi nhận, bổ sung sự kiện rồi chấm lại, chưa liên hệ theo cảnh báo. G có thể tính hai chỉ số và thỏa ngưỡng, nhưng bị chặn lần liên hệ mới do giới hạn 7 ngày; cập nhật hồ sơ hỗ trợ đang mở và kiểm tra kết quả xử lý. Ba trường hợp cần ba lý do khác nhau, không cùng nhãn “rủi ro thấp”.

**Bài 3.** Giả thuyết là lỗi kết nối đang ngăn H chia sẻ báo cáo. Kiểm tra mã lỗi và quan hệ giữa lần thất bại với bước chia sẻ, thay vì khẳng định mọi suy giảm đều do lỗi. Hành động đầu tiên là khôi phục kết nối hoặc hướng dẫn sửa theo lỗi đã xác minh. Chỉ số gần là tỷ lệ hoàn tất kết nối trong 7 ngày; kết quả giữ chân có thể là có ít nhất một lần chia sẻ thành công trong từng kỳ 14 ngày của 28 ngày theo dõi sau hỗ trợ. Dừng nhắc khi vấn đề đã giải quyết, người dùng từ chối hoặc chạm giới hạn tiếp xúc. H quay lại chưa chứng minh tác động nhân quả: nhu cầu có thể vừa xuất hiện lại hoặc H có thể tự khắc phục; cần nhóm so sánh phù hợp để ước lượng phần tăng thêm.

**Bài 4.** Hai tỷ lệ là `126/300 = 42%` và `114/300 = 38%`; tăng tuyệt đối **4 điểm phần trăm**, tăng tương đối `4/38 ≈ 10,5%`, tăng thêm ước tính `300 × 4% = 12` tài khoản. Kết luận mẫu: “Chênh lệch quan sát là 4 điểm phần trăm, tương ứng khoảng 12 tài khoản tăng thêm trong nhóm can thiệp, không phải toàn bộ 126 tài khoản. Chưa đủ cơ sở quyết định mở rộng khi thiếu lượng hóa bất định và số liệu phàn nàn. Cần kiểm tra thêm chất lượng phân nhóm, độ bền qua kỳ sau, khả năng hỗ trợ và chi phí.” Các phép tính mô tả ước lượng điểm, không biến 12 thành danh sách tài khoản được cứu chắc chắn.

**Bài 5.** Một phương án hợp lệ:

| Nhóm | Số ca | Cách xử lý và người chịu trách nhiệm |
|---|---:|---|
| Dữ liệu chậm | 20 | Người phụ trách dữ liệu xác minh trong ngày, chấm lại khi cửa sổ đầy đủ; không tự gửi bù lời nhắc |
| Đã từ chối | 15 | Nhân sự vận hành chặn liên hệ chủ động ngay, lưu lý do; vẫn giữ hỗ trợ tiêu chuẩn và quyền tự yêu cầu trợ giúp |
| Đủ điều kiện và được xem xét hôm nay | 30 | Người phụ trách hỗ trợ chọn theo độ sớm còn lại và rào cản có thể xử lý; cùng mức ưu tiên thì dùng thời điểm vào hàng đợi |
| Đủ điều kiện, chờ xem xét | 15 | Người phụ trách hỗ trợ kiểm tra lại ngày làm việc kế tiếp; nếu phục hồi, từ chối hoặc dữ liệu đổi thì cập nhật trước khi hành động |

Tổng là `20 + 15 + 30 + 15 = 80`, không bỏ quên ca tồn. Nếu tồn tăng liên tục, giảm phạm vi nhận mới hoặc bổ sung năng lực, không âm thầm kéo dài hạn. Trong 30 ca đã xác minh đủ điều kiện, có thể phân ngẫu nhiên theo tài khoản 1:1 để thử hướng dẫn bổ sung; kết luận chỉ áp dụng cho tập đã chọn này. Hai nhóm đều nhận bản sửa lỗi và hỗ trợ tiêu chuẩn. Chỉ số chính: nhận giá trị trong từng kỳ 14 ngày của 28 ngày sau phân nhóm; chỉ số bảo vệ: phàn nàn, từ chối và số lần tiếp xúc. Chốt trước lịch tuyển mẫu, cỡ mẫu theo mức hiệu ứng muốn phát hiện và thời điểm phân tích; một ngày có 30 ca không đủ tự kết luận. Tạm dừng phần chủ động khi phát hiện vi phạm từ chối liên hệ, lỗi dữ liệu hoặc quá tải khiến không đáp ứng hạn xử lý; ghi phân nhóm ban đầu để phân tích, không loại người không mở tin.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao nhãn “rủi ro cao” không đồng nghĩa với “nên được liên hệ trước tiên”?
2. Hủy gia hạn và gián đoạn hành vi giá trị có thể khác nhau thế nào ở cùng một tài khoản?
3. Một hệ thống báo điểm 80/100 có được diễn đạt là “80% khả năng rời bỏ” không? Cần thêm điều kiện gì?
4. Vì sao thời điểm dữ liệu đến hệ thống quan trọng, dù sự kiện mang ngày xảy ra trước `t0`?
5. Điều gì xảy ra nếu chỉ đánh giá chiến dịch trên những người đã mở thông báo?
6. Một luật có precision tốt nhưng cảnh báo sau khi quyền sử dụng bị ngắt có đáp ứng mục tiêu can thiệp sớm không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không đồng nghĩa.** Ưu tiên còn phụ thuộc rào cản có thể xử lý, thời gian còn lại, quyền liên hệ, năng lực hỗ trợ và tác động tăng thêm; người rủi ro cao có thể đã hết nhu cầu thật sự.
2. **Chúng đo hai kết quả khác nhau.** Người dùng có thể báo hủy gia hạn nhưng vẫn tạo giá trị tới cuối hợp đồng, hoặc chưa hủy nhưng đã ngừng dùng. Trộn chúng làm sai nhãn và thời điểm cần hỗ trợ.
3. **Không được tự đổi điểm thành xác suất.** Điểm có thể chỉ dùng xếp hạng; muốn diễn đạt xác suất cần định nghĩa kết quả, cửa sổ dự báo và kiểm tra hiệu chỉnh trên dữ liệu phù hợp, đủ lớn và còn đại diện cho thực tế.
4. **Hệ thống chỉ dùng được thông tin đã biết lúc quyết định.** Sự kiện xảy ra trước `t0` nhưng đến sau `t0` chưa sẵn có cho cảnh báo thật; dùng nó trong đánh giá mà không xử lý độ trễ sẽ tạo rò rỉ dữ liệu.
5. **Mất tính so sánh của phân nhóm ban đầu.** Người mở tin thường khác người không mở; chọn họ sau can thiệp có thể làm hiệu quả trông tốt giả tạo. Phân tích kết quả chính trên toàn bộ nhóm được phân, dùng mở tin để chẩn đoán luồng tiếp xúc.
6. **Không đáp ứng nếu đã hết cơ hội hỗ trợ theo mục tiêu.** Precision đo tỷ lệ đúng trong nhóm cảnh báo, không đo thời gian còn lại. Cần đo độ sớm và thời gian xử lý; sự cố khẩn cấp vẫn cần quy trình khắc phục riêng.

</details>

## Checklist nghiệm thu

- [ ] Định nghĩa rõ đơn vị tài khoản/người dùng, hành vi giá trị, rời bỏ và cửa sổ kết quả; tách kết quả thương mại nếu cần.
- [ ] Luật nêu phân khúc đủ điều kiện, lịch sử tối thiểu và cách xử lý người dùng mới, tạm dừng hoặc nhu cầu theo mùa.
- [ ] Mẫu số đường cơ sở dương; phép tính mức giảm và tỷ số khoảng cách được kiểm thử cả tại đúng ngưỡng.
- [ ] Có cổng dữ liệu đầy đủ và cách xử lý độ trễ, mất sự kiện, thay đổi bộ ghi nhận trước khi phát cảnh báo.
- [ ] Chỉ dùng thông tin sẵn có tại thời điểm chấm điểm; mẫu đánh giá đã đi hết cửa sổ và đủ thời gian chờ dữ liệu.
- [ ] Ngưỡng được rà theo precision, recall, độ sớm và tải xử lý từng phân khúc, không chỉ accuracy.
- [ ] Mỗi cảnh báo có phiên bản luật, giả thuyết cần xác minh, người xử lý, hạn và lý do đóng hoặc loại trừ.
- [ ] Can thiệp gắn với rào cản có bằng chứng; có điều kiện dừng và kiểm tra phục hồi ngay trước liên hệ.
- [ ] Kiểm tra quyền liên hệ, từ chối, quyền truy cập dữ liệu và giới hạn tần suất cấp tài khoản trên mọi chiến dịch.
- [ ] Phép thử có đơn vị phân nhóm phù hợp, chỉ số chính, chỉ số bảo vệ và kế hoạch phân tích theo nhóm ban đầu; không cắt hỗ trợ thiết yếu.
- [ ] Quyết định mở rộng dựa trên tác động tăng thêm cùng bất định, chi phí và tải hỗ trợ; rào cản lặp lại được đưa vào lộ trình sửa gốc.

## 12. Tổng kết

Cơ chế can thiệp trước rời bỏ cần nối được toàn bộ chuỗi:

```text
Định nghĩa giá trị và rời bỏ
    → Đo thay đổi đúng bối cảnh
    → Phát hiện đủ sớm
    → Kiểm chứng rào cản
    → Hỗ trợ có giới hạn
    → Đo tác động tăng thêm
    → Sửa sản phẩm và cập nhật quyết định
```

Ba nguyên tắc cần giữ là: tín hiệu phải gắn với cơ hội nhận giá trị, can thiệp phải phù hợp với nguyên nhân có bằng chứng, và thành công phải được đo so với điều sẽ xảy ra nếu không can thiệp. Khi người dùng thực sự không còn nhu cầu, tôn trọng việc họ dừng sử dụng cũng là một quyết định sản phẩm đúng.

## Tài liệu tham khảo

1. [Amplitude Docs — How the Retention Analysis chart calculates retention](https://www.amplitude.com/docs/analytics/charts/retention-analysis/retention-analysis-calculation). Tra cách xác định mẫu số, các kiểu quay lại và việc chờ cửa sổ quan sát hoàn tất khi đọc tỷ lệ giữ chân.
2. [Amplitude Docs — Interpret your Retention Analysis chart: Usage interval](https://www.amplitude.com/docs/analytics/charts/retention-analysis/retention-analysis-interpret-usage). Tra vai trò của nhịp sử dụng và trung vị khoảng cách giữa các lần thực hiện hành vi giá trị khi chọn cửa sổ phù hợp.
3. [Google for Developers — Classification: Accuracy, recall, precision, and related metrics](https://developers.google.com/machine-learning/crash-course/classification/accuracy-precision-recall). Tra công thức precision, recall, accuracy và cách đọc đánh đổi khi đổi ngưỡng trong dữ liệu mất cân bằng.
4. [Microsoft Research — Online Experimentation at Microsoft](https://www.microsoft.com/en-us/research/publication/online-experimentation-at-microsoft/). Tra cơ sở của phân ngẫu nhiên và thử nghiệm có đối chứng khi đánh giá tác động sản phẩm, thay vì chỉ so hành vi trước và sau liên hệ.
