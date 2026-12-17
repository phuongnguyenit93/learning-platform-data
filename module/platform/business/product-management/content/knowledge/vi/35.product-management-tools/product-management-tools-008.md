# Đối chiếu một nhóm người dùng trong Mixpanel với dữ liệu gốc khi số người quay lại thay đổi

> **Trọng tâm bài học:** Đối chiếu đến từng tài khoản để giải thích vì sao số người quay lại thay đổi giữa dữ liệu gốc và báo cáo Mixpanel. **Nguyên tắc cốt lõi:** Giữ cố định định nghĩa nhóm, mốc eligible, múi giờ, đơn vị đếm và độ đầy đủ quan sát trước khi so sánh hoặc kết luận về sản phẩm.

## Mục tiêu học tập

- Viết định nghĩa nhóm đủ điều kiện và nhóm chuyển đổi bằng điều kiện có thể kiểm tra trên từng tài khoản.
- Tính riêng tỷ lệ quay lại trong nhóm chuyển đổi và trong toàn bộ nhóm đủ điều kiện.
- Thiết lập đúng mốc bắt đầu, ngày lịch, múi giờ và đơn vị đếm cho báo cáo Mixpanel.
- Đối chiếu tập thành viên, chỉ ra tài khoản thừa hoặc thiếu và kiểm tra các biên thời gian.
- Xác định phần cửa sổ 24–48 giờ chưa được quan sát để hoãn công bố tỷ lệ cuối cùng.
- Bàn giao hồ sơ đủ định nghĩa, dữ liệu, cấu hình và giới hạn kết luận để người khác dựng lại.

Một báo cáo đang có hai người quay lại, nhưng sau khi đổi bộ lọc lại thành ba người. Chưa thể kết luận trải nghiệm sản phẩm đã tốt lên. Có thể báo cáo vừa chuyển từ nhóm đã xác nhận thành công sang toàn bộ nhóm đủ điều kiện, đếm lượt mở thay vì tài khoản, hoặc dùng ngày xác nhận làm mốc thay cho ngày đủ điều kiện.

Trong quản lý sản phẩm, phép đối chiếu này giúp Product Manager kiểm chứng giả thuyết trước khi ưu tiên sửa tính năng, điều chỉnh lộ trình hay công bố kết quả ra mắt. Mục tiêu không phải làm cho hai biểu đồ giống nhau bằng mọi giá. Mục tiêu là giải thích được **tài khoản nào được tính, theo quy tắc nào, với phần dữ liệu đã quan sát đến đâu**.

Bài học thuộc chương Công cụ quản lý sản phẩm của module PRODUCT_MANAGEMENT. Phần thực hành sử dụng riêng nhánh đo lường của tình huống `nghien-cuu-va-do-luong-q01`. Đây là dữ liệu giả lập để thử phép đo, không phải bằng chứng về hiệu quả của một lần ra mắt.

## 1. Phân biệt câu hỏi sản phẩm, nhóm người dùng và con số hiển thị

### Ba lớp cần giữ riêng

| Lớp | Câu hỏi cần trả lời | Sản phẩm đầu ra |
|---|---|---|
| Định nghĩa | “Quay lại” của ai, sau sự kiện nào, trong khoảng nào? | Hợp đồng chỉ số |
| Tính toán | Từng tài khoản có thỏa điều kiện không? | Bảng đối chiếu từ dữ liệu gốc |
| Hiển thị | Mixpanel đang thực hiện định nghĩa nào? | Báo cáo, cấu hình và danh sách thành viên |

**Cohort** là một nhóm tài khoản thỏa điều kiện đã định nghĩa. Trong bài này, “nhóm người dùng” được đếm ở cấp **tài khoản**, không phải một con người ngoài đời, thiết bị, phiên sử dụng hay số sự kiện. Một người có thể có nhiều tài khoản trong sản phẩm thực tế; dữ liệu đề bài không cho phép hợp nhất chúng.

Mixpanel dùng `distinct_id` để nhận diện người dùng và có cơ chế nối các định danh liên quan. Vì vậy, khi áp dụng ngoài bài học, cần kiểm tra khóa tài khoản ánh xạ sang định danh phân tích như thế nào trước khi so số người. Không mặc định một mã thiết bị là một tài khoản. Xem [Identity Management Overview](https://docs.mixpanel.com/docs/tracking-methods/id-management).

## 2. Chốt hợp đồng chỉ số trước khi mở báo cáo

Hành Trình Sao đang thử cách hiển thị trạng thái nhận Q01 sau khi mất phản hồi. Trong mùa M01, mỗi tài khoản đủ điều kiện chỉ nhận Q01 một lần, trị giá 100 vàng. Sự kiện `eligible` vừa là mốc đủ điều kiện vừa là mốc phân nhóm theo dữ liệu tình huống.

Bài này cần hai tập nền:

- **E**: tất cả tài khoản có `eligible` thuộc phạm vi đề bài.
- **C**: các tài khoản trong E có ít nhất một `confirmed` xuất hiện **sau** `eligible`, cách mốc đó **không quá 60 giây**.

Gọi thời điểm đủ điều kiện của tài khoản u là `tE(u)`. Với từng sự kiện xác nhận cùng tài khoản, điều kiện là:

```text
0 < confirmed_time - tE(u) <= 60 giây
```

Đúng 60 giây được nhận. Trước mốc đủ điều kiện, bằng mốc đó hoặc quá 60 giây đều không đạt quy ước này. Sự kiện `tap` không phải điều kiện của chỉ số chính: ứng dụng có thể hiển thị lại kết quả đã có mà không cần một lần nhấn mới.

### Định nghĩa quay lại theo ngày lịch

Gọi **R** là tập tài khoản trong E có ít nhất một `app_open` vào **ngày lịch ngay sau ngày đủ điều kiện**, theo UTC+7:

```text
date_UTC+7(app_open_time) = date_UTC+7(tE(u)) + 1 ngày lịch
```

Từ đó có ba chỉ số khác nhau:

| Tên dùng trong hồ sơ | Tử số | Mẫu số | Câu hỏi |
|---|---|---|---|
| Chuyển đổi trong 60 giây | Số tài khoản thuộc C | Số tài khoản thuộc E | Bao nhiêu tài khoản đủ điều kiện có xác nhận hợp lệ? |
| Quay lại D1 lịch trong nhóm chuyển đổi | Số tài khoản thuộc C ∩ R | Số tài khoản thuộc C | Trong nhóm đã chuyển đổi hợp lệ, ai mở lại vào ngày lịch kế tiếp tính từ eligible? |
| Quay lại D1 lịch trong nhóm đủ điều kiện | Số tài khoản thuộc R | Số tài khoản thuộc E | Trong toàn bộ nhóm đủ điều kiện, ai mở lại vào ngày lịch kế tiếp? |

Tên D1 ở đây luôn đi kèm chữ **lịch**. Không dùng riêng “retention ngày 1” nếu người đọc có thể hiểu thành 24 đến dưới 48 giờ.

### Các thông tin phải cố định

| Thành phần | Quy ước của bài |
|---|---|
| Định danh | `account`, mỗi tài khoản tối đa một lần trong mỗi tập |
| Phạm vi | Q01, mùa M01, mẫu năm tài khoản của đề |
| Mốc bắt đầu | Sự kiện `eligible`, không phải `tap` hoặc `confirmed` |
| Ngày vào nhóm | Ngày địa phương của `eligible` |
| Múi giờ | UTC+7 |
| Dữ liệu sự kiện | Đầy đủ đến hết 13/04/2027 |
| Mốc chặn quan sát | Trước `2027-04-14 00:00:00+07:00` |
| Điều kiện chuyển đổi | Có xác nhận sau eligible, trong khoảng lớn hơn 0 đến hết 60 giây |
| Điều kiện quay lại chính | Có app_open vào đúng ngày lịch kế tiếp của eligible |
| Đếm lặp | Nhiều confirmed hoặc app_open không làm tăng số tài khoản |

Trong hệ thống thực, cần có thuộc tính để nhận diện mùa và phần thưởng. CSV dưới đây đã được giới hạn theo ngữ cảnh Q01/M01 nên không có hai cột đó. Không tự gán thêm biến thể thử nghiệm cho từng tài khoản khi đề chưa cung cấp.

### Luồng đối chiếu có điểm dừng

```mermaid
flowchart TD
    A["Chốt hợp đồng chỉ số và mốc dữ liệu đầy đủ"] --> B["Chuẩn hóa account và timestamp UTC+7"]
    B --> C["Tính E, C và tập quay lại từ raw"]
    C --> D{"Cửa sổ cần đo đã đủ quan sát?"}
    D -->|Chưa| E["Ghi phần thiếu và hoãn tỷ lệ cuối cùng"]
    D -->|Đã đủ| F["Dựng báo cáo giữ eligible làm mốc"]
    F --> G["Lấy thành viên đúng ô D1 để so tập"]
    G --> H{"Có tài khoản thừa hoặc thiếu?"}
    H -->|Có| I["Kiểm định nghĩa, ID và đường gửi sự kiện"]
    I --> F
    H -->|Không| J["Bàn giao bằng chứng khớp và giới hạn kết luận"]
```

Điểm dừng ở bước quan sát áp dụng theo từng chỉ số: đủ dữ liệu D1 lịch không có nghĩa đủ dữ liệu rolling. Nhánh điều tra không cho phép sửa sự kiện nguồn để ép kết quả khớp.

## 3. Dữ liệu đầu vào cho tình huống đối chiếu

### Dữ kiện được phép sử dụng

Mỗi dòng là một sự kiện. Giờ trong cột `local_time` là giờ địa phương UTC+7, không phải UTC. Dữ liệu đầy đủ đến hết ngày 13/04/2027.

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

Đây là mẫu năm tài khoản để kiểm tra cách đo, độc lập với hai đợt thử nghiệm ra mắt trong bộ tình huống. Không cộng năm tài khoản này vào cỡ mẫu của các đợt đó. Không dùng các phát biểu phỏng vấn để điền sự kiện còn thiếu.

### Bảy bước dựng hồ sơ đối chiếu

1. Lập một dòng cho mỗi tài khoản, ghi eligible, các confirmed liên quan, chênh lệch giây và lý do đạt hoặc không đạt C.
2. Ghi ngày đích quay lại từ `eligible`; đánh dấu từng `app_open` có thuộc ngày đích hay không.
3. Liệt kê E, C, R và C ∩ R, sau đó mới tính ba tỷ lệ ở mục 2.
4. Mô tả cách đặt báo cáo Mixpanel cho D1 lịch trong C. Chỉ rõ sự kiện bắt đầu và bộ lọc nhóm.
5. Thử thay mốc bắt đầu bằng `confirmed`. Tài khoản nào khiến định nghĩa này khác câu hỏi ban đầu?
6. Thử chuyển sang khoảng từ 24 đến dưới 48 giờ sau eligible. Dữ liệu hiện tại đã đủ chốt tỷ lệ chưa? Cần quan sát thêm đến đâu?
7. Viết một kết luận ngắn phân biệt thay đổi định nghĩa với thay đổi hành vi thật.

Mục 5 minh họa kết quả tính từ CSV theo các bước này; mục Bài thực hành ở cuối bài có các đề riêng để tự giải. Chưa có tài khoản Mixpanel vẫn có thể làm toàn bộ phép tính từ CSV; phần thao tác công cụ là bước kiểm chứng bổ sung, không thay thế định nghĩa.

## 4. Quy trình dựng và kiểm tra trong Mixpanel

Các bước dưới đây là hướng dẫn thực hành, không khẳng định đã có báo cáo hay dữ liệu được tải lên một dự án thực. Tên nút có thể thay đổi theo giao diện và quyền tài khoản; hãy kiểm tra ý nghĩa cấu hình thay vì chỉ nhớ vị trí nút.

### 4.1. Chuẩn bị một lần chạy có thể dựng lại

Trước khi sửa một báo cáo đang dùng chung, sao chép hoặc tạo bản phân tích riêng. Ghi lại:

- Dự án, nguồn dữ liệu, phạm vi tài khoản và phiên bản định nghĩa chỉ số.
- Khoảng ngày tuyệt đối cho nhóm đầu vào: eligible ngày 12/04/2027 tại UTC+7.
- Phạm vi sự kiện cần đọc: gồm cả app_open ngày 13/04/2027, không chỉ ngày vào nhóm.
- Thời điểm chạy và mốc dữ liệu đã đầy đủ. Thời điểm tải file không tự chứng minh dữ liệu đã đầy đủ đến thời điểm đó.
- Quy tắc ánh xạ account, sự kiện nào được dùng và cách xử lý lặp.

Kiểm tra timezone của dự án. Tài liệu Mixpanel mô tả trường Timezone trong thông tin dự án; đừng tự đổi cấu hình dự án sản xuất chỉ để khớp bài tập. Nếu khác UTC+7, cần thống nhất cách tái hiện phép đo hoặc thực hành trong môi trường riêng. Xem [Managing Projects](https://docs.mixpanel.com/docs/orgs-and-projects/managing-projects).

### 4.2. Xác minh nhóm chuyển đổi trước khi dùng nó làm bộ lọc

Không định nghĩa C bằng “đã có eligible AND đã có confirmed” vì phép AND đó chưa chứng minh đúng thứ tự hoặc giới hạn 60 giây. Dựng bảng theo từng tài khoản từ dữ liệu gốc và kiểm tra các trường hợp biên trước.

Nếu lấy nhóm ứng viên từ một funnel `eligible → confirmed`, hãy dùng thứ tự xác định, cho phép sự kiện xen giữa và cửa sổ 60 giây. Đó mới là **nhóm ứng viên**, chưa phải tập chuẩn của bài. Tài liệu [Funnels Advanced Concepts](https://docs.mixpanel.com/docs/reports/funnels/funnels-advanced) mô tả thứ tự bước và cửa sổ chuyển đổi; việc chọn hai bước không thay cho kiểm tra quy tắc nghiệp vụ.

**Bẫy một giây của U04:** [Funnels FAQ](https://docs.mixpanel.com/docs/reports/funnels/funnels-faq) nêu funnel có khoảng dung sai hai giây, trong đó các bước gần nhau có thể được coi là đổi thứ tự cho nhau. Do đó, confirmed trước eligible một giây có thể được công cụ nhận trong funnel, dù không đạt điều kiện “sau eligible” của đề. Đây là suy luận áp dụng cơ chế được tài liệu mô tả vào U04, không phải kết quả đã quan sát trên một tài khoản Mixpanel thực.

Cách xử lý là giữ định nghĩa nghiệp vụ, đánh dấu chênh lệch rồi dùng tập đã đối chiếu với raw. Kiểm tra riêng U03 ở đúng 60 giây và U02 ở 61 giây, không làm tròn số phút để buộc kết quả trùng nhau.

Với bài thực hành, có thể dùng danh sách tài khoản chuẩn làm nhóm kiểm tra cố định trong môi trường thử, hoặc dùng dữ liệu dẫn xuất đã được người phụ trách phân tích xác nhận. Nếu tạo dữ liệu dẫn xuất cho thực tế, cần lưu phiên bản quy tắc, mốc eligible gốc và nguồn tính; không đổi timestamp của confirmed thành timestamp eligible.

### 4.3. Hiểu cohort đã lưu có giữ nguyên thành viên hay không

Mixpanel cho phép tạo nhóm từ kết quả báo cáo bằng `View Users`, xem thành viên và tải danh sách cohort thành CSV. Cohort tính theo điều kiện có thể được tính lại lúc truy vấn; lưu tên nhóm không đồng nghĩa lưu ảnh chụp thành viên. Thuộc tính hồ sơ thông thường dùng giá trị mới nhất cũng có thể làm nhóm thay đổi. Nguồn: [Cohorts](https://docs.mixpanel.com/docs/users/cohorts).

Vì vậy, hồ sơ đối chiếu cần giữ **định nghĩa lẫn danh sách tại thời điểm chạy**. Nhóm “chuyển đổi trong 7 ngày gần đây” không phù hợp để thay cho danh sách cố định của ngày 12/04 nếu muốn so hai lần chạy sau này.

Nếu chọn nhập CSV để tạo nhóm trong môi trường thử, lưu ý thao tác này cập nhật thuộc tính hồ sơ, không chỉ mở một bộ lọc đọc. Tài liệu Cohorts cũng lưu ý ID chưa tồn tại có thể tạo hồ sơ mới. Không nhập danh sách vào dự án thật chỉ để làm một phép đối chiếu. Có thể giữ bảng kiểm tra ngoài công cụ nếu chưa có môi trường an toàn.

### 4.4. Giữ eligible là sự kiện bắt đầu của báo cáo quay lại

Tạo báo cáo Retention theo hợp đồng sau:

| Thành phần | Giá trị cần tái hiện |
|---|---|
| Sự kiện bắt đầu, A | `eligible` |
| Sự kiện quay lại, B | `app_open` |
| Nhóm lọc cho câu hỏi chính | C đã đối chiếu từ raw |
| Nhóm đầu vào theo ngày | eligible thuộc 12/04/2027, UTC+7 |
| Kiểu khoảng | Ngày lịch, Calendar Retention Mode |
| Tiêu chí quay lại | `On`, không phải `On or After` |
| Ô cần đọc | D1 của nhóm đầu vào ngày 12/04 |
| Đơn vị | Tài khoản duy nhất, rồi mới xem tỷ lệ |
| Dữ liệu quay lại | Có đủ ngày 13/04 theo mốc quan sát của đề |

Tài liệu [Retention](https://docs.mixpanel.com/docs/reports/retention) phân biệt `On` với `On or After`, và cửa sổ rolling với calendar. Ngày kế tiếp theo lịch không tương đương khoảng 24–48 giờ. Hãy chọn rõ hai chiều này; chỉ chọn “Day” chưa đủ mô tả chỉ số.

Lặp lại báo cáo với E làm nhóm nền để trả lời câu hỏi phụ về toàn bộ tài khoản đủ điều kiện. Đặt tên riêng cho hai báo cáo, chẳng hạn:

```text
Q01_M01_eligible-20270412_D1-calendar_converted60s_UTC+7_v1
Q01_M01_eligible-20270412_D1-calendar_all-eligible_UTC+7_v1
```

Đây là quy ước đặt tên gợi ý, không phải tên tính năng của Mixpanel. Phần mô tả báo cáo vẫn phải giải thích `converted60s` và nguồn nhóm C.

**Không thay A bằng confirmed chỉ vì đang lọc nhóm chuyển đổi.** C quyết định tài khoản nào được xét; eligible quyết định đồng hồ và ngày gốc. Đó là hai vai trò khác nhau.

### 4.5. Đối chiếu thành viên ở đúng ô chỉ số

Sau khi xem số người ở ô D1, xem danh sách người dùng của chính ô đó, không lấy toàn bộ người có app_open trong dự án. Chuẩn hóa định danh về cùng khóa account trước khi so.

Với tập chuẩn G từ raw và tập M của ô báo cáo, lập ba phần:

```text
Khớp:       M ∩ G
Thừa:       M \ G
Thiếu:      G \ M
```

Điều kiện khớp về thành viên là cả tập thừa và thiếu đều rỗng. Hai bên đều có hai tài khoản vẫn có thể sai nếu một bên chứa U02 thay U05.

Xuất danh sách thành viên cohort không thay thế việc lấy các sự kiện gốc để kiểm tra thời gian. Khi cần kiểm tra dữ liệu đã vào Mixpanel, tài liệu [Download Data](https://docs.mixpanel.com/reference/raw-event-export) mô tả khả năng xuất sự kiện thô. Chọn phạm vi và quyền tối thiểu cần thiết; phân biệt dữ liệu nguồn ban đầu với bản raw xuất từ Mixpanel để tìm sự kiện bị mất trong khâu gửi hoặc nhập.

## 5. Sản phẩm mẫu: hồ sơ đối chiếu Q01/M01

**Kịch bản đầu-cuối:** Product Manager cần giải thích vì sao báo cáo số người quay lại chuyển từ hai thành ba trước khi dùng số liệu để ưu tiên sửa luồng nhận Q01. Đầu vào là CSV của năm tài khoản ở mục 3, hợp đồng ở mục 2 và mốc đầy đủ hết 13/04/2027 UTC+7. Người phân tích tính bảng chuẩn dưới đây, thiết kế báo cáo theo mục 4, rồi bàn giao kết luận và trạng thái kiểm chứng riêng; không giả định đã thao tác trên Mixpanel.

### 5.1. Nhóm chuyển đổi trong 60 giây

| Tài khoản | eligible UTC+7 | confirmed liên quan UTC+7 | Chênh lệch với eligible | Thuộc C? | Lý do |
|---|---|---|---|---|---|
| U01 | 12/04 09:00:00 | 12/04 09:00:30 và 09:00:35 | +30 và +35 giây | Có | Có xác nhận hợp lệ; một tài khoản chỉ tính một lần |
| U02 | 12/04 09:02:00 | 12/04 09:03:01 | +61 giây | Không | Trễ hơn giới hạn một giây |
| U03 | 12/04 09:04:00 | 12/04 09:05:00 | +60 giây | Có | Biên trên được bao gồm; không cần tap |
| U04 | 12/04 09:06:00 | 12/04 09:05:59 | −1 giây | Không | Xác nhận trước lúc đủ điều kiện |
| U05 | 12/04 23:59:30 | 13/04 00:00:10 | +40 giây | Có | Qua nửa đêm nhưng vẫn trong cửa sổ |

Tất cả các ngày trong bảng thuộc năm 2027.

```text
E = {U01, U02, U03, U04, U05}
C = {U01, U03, U05}
Chuyển đổi hợp lệ = 3/5 = 60%
```

Nếu chèn tap thành bước bắt buộc, U03 bị loại và tập chuyển đổi chỉ còn U01, U05. Đó là một **định nghĩa khác**, không phải “sửa lỗi thiếu sự kiện” cho chỉ số chính.

### 5.2. Người quay lại vào ngày lịch kế tiếp

Ngày eligible của cả năm tài khoản đều là 12/04/2027 tại UTC+7, nên ngày đích là 13/04/2027.

| Tài khoản | Thuộc C? | app_open vào 13/04 UTC+7 | Thuộc R? | Thuộc C ∩ R? |
|---|---|---|---|---|
| U01 | Có | 08:30 | Có | Có |
| U02 | Không | 09:00 | Có | Không |
| U03 | Có | Không có trong dữ liệu đầy đủ của ngày | Không | Không |
| U04 | Không | Không có trong dữ liệu đầy đủ của ngày | Không | Không |
| U05 | Có | 10:00 và 10:05 | Có | Có, chỉ một lần |

```text
R = {U01, U02, U05}
C ∩ R = {U01, U05}

D1 lịch trong C = 2/3 ≈ 66,7%
D1 lịch trong E = 3/5 = 60%
```

U02 không đạt chuyển đổi trong 60 giây nhưng vẫn mở lại ngày kế tiếp. Vì thế U02 thuộc tử số của câu hỏi trên E, không thuộc tử số của câu hỏi trên C. Không xóa app_open của U02 khỏi nguồn chỉ vì tài khoản này không thuộc nhóm chuyển đổi.

Trong E có bốn dòng app_open nhưng ba tài khoản quay lại. Trong C có ba dòng app_open nhưng hai tài khoản quay lại. Nếu đếm lượt, cả hai câu hỏi đều bị đổi đơn vị.

### 5.3. Tại sao dùng confirmed làm ngày gốc làm mất U05?

Với U05:

```text
eligible:   2027-04-12 23:59:30+07:00
confirmed:  2027-04-13 00:00:10+07:00
app_open:   2027-04-13 10:00:00+07:00
```

- Tính từ ngày eligible: 13/04 là ngày kế tiếp, nên U05 được tính D1 lịch.
- Tính từ ngày confirmed: 13/04 vẫn là cùng ngày, nên lần mở này là ngày 0 theo mốc mới.

Nếu tổng hợp cùng danh sách C nhưng chuyển ngày gốc sang confirmed, chỉ U01 có app_open vào ngày kế tiếp của confirmed trong dữ liệu hiện có. Tuy nhiên, **không được công bố 1/3 là D1 hoàn chỉnh theo mốc confirmed**: ngày D1 của U05 lúc đó là 14/04, chưa được quan sát. Báo cáo còn có thể tách C thành các nhóm đầu vào ngày 12 và 13, với nhóm sau chưa đủ thời gian. Không so hàng tổng hợp hoặc trung bình của các nhóm đó với ô eligible ngày 12 rồi quy nguyên nhân cho sản phẩm.

Sự khác biệt này cho thấy phải giữ cả ngày gốc lẫn độ đầy đủ quan sát, không chỉ giữ nguyên danh sách tài khoản.

### 5.4. Điều kiện nghiệm thu của hồ sơ mẫu

Đầu ra hoàn chỉnh gồm hai bảng theo tài khoản ở trên, định nghĩa E/C/R, ba tỷ lệ, cấu hình Retention ở mục 4.4 và quy tắc chấp nhận sau. Người khác có thể dùng chúng để kiểm tra một báo cáo thật mà không phải đoán ý nghĩa của con số.

| Mã | Given — Đầu vào | When — Kiểm tra | Then — Kết quả phải đạt |
|---|---|---|---|
| AC01 | Dữ liệu gốc Q01/M01, một eligible mỗi account | Xét `0 < delta <= 60 giây`, không bắt buộc tap | C là U01, U03, U05; U01 không nhân đôi; U04 bị loại dù funnel có thể chấp nhận do dung sai |
| AC02 | C đã đối chiếu, eligible ngày 12/04 UTC+7 | Xét app_open đúng ngày lịch 13/04, đếm account duy nhất | Tử số là U01, U05, kết quả 2/3; đổi mẫu nền sang E tạo chỉ số riêng 3/5 |
| AC03 | Một ô Mixpanel cũng hiển thị hai tài khoản | So danh sách ô với tập chuẩn U01, U05 | Chỉ đạt khi không thừa, không thiếu; trùng tổng số chưa đủ |
| AC04 | Dữ liệu chỉ đầy đủ trước 14/04 00:00 UTC+7 | Chuyển sang cửa sổ từ 24 đến dưới 48 giờ | Ghi chưa đủ quan sát cho cả C và E, không ký duyệt tỷ lệ rolling cuối cùng |

**Ba lựa chọn thiết kế và lý do:**

1. **Tách chọn nhóm khỏi mốc thời gian.** C chọn ai được phân tích, eligible đặt ngày gốc; nhờ vậy U05 không bị chuyển nhầm từ D1 sang D0 chỉ vì confirmed qua nửa đêm.
2. **Bảng account là chứng cứ chính.** Phép kiểm tra tồn tại và đếm duy nhất giữ nguyên U01 dù có hai confirmed, giữ U05 một lần dù có hai app_open; bảng tổng hợp không che mất nguyên nhân chênh lệch.
3. **Tách kết quả raw khỏi xác minh công cụ.** Các giá trị 3/5 và 2/3 có thể chốt trong mẫu, nhưng trạng thái “Mixpanel đã khớp” còn cần danh sách đúng ô. Nhánh chưa đủ quan sát hoặc chưa có quyền xem danh sách phải được ghi là chờ, không coi là không quay lại hoặc đã nghiệm thu.

U04 là nhánh ngoại lệ về thứ tự; U03 là biên bao gồm đúng 60 giây; U05 kiểm tra ngày lịch và cửa sổ chưa trưởng thành. Bảng cửa sổ ở mục 6 xác định chính xác phần còn thiếu để hoàn tất hồ sơ rolling.

## 6. Múi giờ và cửa sổ 24 đến dưới 48 giờ

### 6.1. Chuyển timestamp, không gắn nhãn UTC lên giờ địa phương

Một thời điểm có thể có hai biểu diễn tương đương:

```text
2027-04-12 23:59:30+07:00 = 2027-04-12 16:59:30Z
2027-04-13 00:00:10+07:00 = 2027-04-12 17:00:10Z
```

Nếu tính ngày trực tiếp trên hai timestamp UTC ở bên phải, cả eligible và confirmed của U05 cùng thuộc 12/04 UTC. Nếu tính ngày địa phương UTC+7, chúng nằm ở hai ngày khác nhau. Phải đổi sang múi giờ đã thống nhất **trước khi lấy ngày**.

Không thêm ký tự `Z` vào chuỗi `2027-04-12 23:59:30` của CSV vì như vậy sẽ diễn giải giờ địa phương thành UTC và đổi thời điểm thật đi bảy giờ. Khi bàn giao dữ liệu, ưu tiên timestamp có offset rõ ràng hoặc mô tả bắt buộc múi giờ của cột.

### 6.2. Một ngày lịch không dài bằng thời gian chờ từ eligible đến app_open

Các lần mở được quan sát có thời gian trôi qua như sau:

| Tài khoản | app_open UTC+7 | Thời gian sau eligible | Thuộc ngày lịch kế tiếp? | Thuộc [24 giờ, 48 giờ)? |
|---|---|---|---|---|
| U01 | 13/04 08:30 | 23 giờ 30 phút | Có | Không |
| U02 | 13/04 09:00 | 23 giờ 58 phút | Có | Không |
| U05 | 13/04 10:00 | 10 giờ 00 phút 30 giây | Có | Không |
| U05 | 13/04 10:05 | 10 giờ 05 phút 30 giây | Có | Không |

Khoảng `[24 giờ, 48 giờ)` bao gồm đúng mốc 24 giờ, không bao gồm đúng mốc 48 giờ. Tất cả app_open được cung cấp đều sớm hơn 24 giờ. Điều đó chỉ nói **chưa quan sát được lần mở phù hợp cửa sổ mới**, không chứng minh tỷ lệ cuối cùng bằng 0%.

### 6.3. Xác định chính xác dữ liệu còn thiếu

Lấy eligible làm mốc, cửa sổ rolling của từng tài khoản là:

| Tài khoản | Cửa sổ cần quan sát, UTC+7 | Phần chưa có tại mốc chặn 14/04 00:00 |
|---|---|---|
| U01 | [13/04 09:00, 14/04 09:00) | [14/04 00:00, 14/04 09:00) |
| U02 | [13/04 09:02, 14/04 09:02) | [14/04 00:00, 14/04 09:02) |
| U03 | [13/04 09:04, 14/04 09:04) | [14/04 00:00, 14/04 09:04) |
| U04 | [13/04 09:06, 14/04 09:06) | [14/04 00:00, 14/04 09:06) |
| U05 | [13/04 23:59:30, 14/04 23:59:30) | [14/04 00:00, 14/04 23:59:30) |

Năm 2027 áp dụng cho toàn bộ bảng. U05 mới được quan sát 30 giây đầu của cửa sổ 24–48 giờ; không thể đối xử như đã có đủ một ngày quay lại.

- Với D1 **lịch** từ eligible ngày 12, ngày 13 đã đầy đủ, nên có thể chốt kết quả mô tả của mẫu.
- Với cửa sổ **24–48 giờ** từ eligible, chưa tài khoản nào có đủ toàn bộ cửa sổ. Không báo tỷ lệ cuối cùng cho C hay E từ dữ liệu hiện tại.
- Muốn hoàn tất cửa sổ cho cả mẫu, cần dữ liệu đầy đủ cho các sự kiện trước `2027-04-14 23:59:30+07:00`, đồng thời kiểm tra sự kiện gửi đến muộn. Dữ liệu đầy đủ đến hết ngày 14/04 là một mốc thu thập đơn giản đáp ứng yêu cầu này.

Trong dữ liệu thật, “đã qua đủ 48 giờ trên đồng hồ” và “nguồn sự kiện đã đầy đủ đến hết cửa sổ” là hai kiểm tra riêng. Có thể giữ chỉ số tạm thời, nhưng phải ghi rõ cửa sổ chưa trưởng thành, không tự coi phần chưa quan sát là không quay lại. Tài liệu [Retention](https://docs.mixpanel.com/docs/reports/retention) cũng mô tả các ô còn chưa hoàn tất; hãy kiểm tra ô chi tiết thay vì chỉ đọc số tổng.

## 7. Khi con số thay đổi, điều tra theo thứ tự nào?

Bắt đầu bằng bản cấu hình và dữ liệu của hai lần chạy. Nếu chỉ có ảnh chụp 66,7% và 60% mà không biết mẫu số, chưa đủ để xác định lỗi.

### 7.1. So định nghĩa trước, rồi mới so nguồn

| Dấu hiệu hoặc phép thử trên cùng mẫu | Điều cần kiểm tra | Cách phân biệt |
|---|---|---|
| Từ hai người quay lại thành ba | C có bị thay bằng E không? | Kiểm tra U02; nếu được thêm thì câu hỏi đã đổi |
| Từ hai tài khoản thành ba lượt trong C | Đếm tài khoản hay số app_open? | U05 có hai lượt nhưng chỉ một tài khoản |
| U05 không còn ở ô D1 | Mốc là eligible hay confirmed? Có đổi ngày/múi giờ không? | Xem cả ba timestamp của U05 |
| Nhóm chuyển đổi xuất hiện U04 | Có dùng trực tiếp funnel với dung sai thứ tự không? | So −1 giây với quy tắc `0 < delta` |
| U03 bị loại | Có bắt buộc tap hoặc loại biên đúng 60 giây không? | Kiểm tra định nghĩa và timestamp nguyên gốc |
| Chỉ số thay đổi ở lần chạy sau dù không sửa báo cáo | Bộ lọc ngày tương đối, dữ liệu đến muộn hoặc ánh xạ ID có thay đổi không? | Giữ cùng mốc chặn, cùng danh sách tài khoản rồi chạy lại |
| Đổi sang rolling và số giảm | Cửa sổ đã hoàn tất chưa? | So mốc dữ liệu đầy đủ với cuối cửa sổ từng tài khoản |

Các dòng trên là tình huống chẩn đoán, không phải nhật ký đã quan sát trên một dự án Mixpanel cụ thể.

Nếu sửa định nghĩa bằng cách bắt buộc tap, nhóm C chỉ còn hai tài khoản và cả hai đều có D1 lịch. Tỷ lệ trong nhóm nhỏ này có thể thành 2/2. Không diễn giải thành “tỷ lệ giữ chân tăng lên 100%”: chính tiêu chuẩn chọn mẫu đã đổi và U03 đã bị loại sau hành vi cần đo.

### 7.2. Phân biệt thay đổi nhóm với thay đổi hành vi

Lưu danh sách của hai lần chạy, ký hiệu C_trước và C_sau:

```text
Thành viên mới vào: C_sau \ C_trước
Thành viên rời nhóm: C_trước \ C_sau
Thành viên giữ nguyên: C_sau ∩ C_trước
```

Sau đó so danh sách quay lại của **cùng nhóm giữ nguyên** và cùng định nghĩa thời gian. Cách này giúp biết chênh lệch đến từ mẫu nền, sự kiện quay lại mới hay cả hai. Vẫn phải ghi lý do có thêm dữ liệu; một sự kiện cũ đến muộn khác với hành vi mới xảy ra sau mốc chặn.

Nếu dữ liệu nguồn ban đầu có một app_open mà raw xuất từ Mixpanel không có, điều tra đường gửi, nhập và bộ lọc. Nếu cả hai raw đều có nhưng ô báo cáo không tính, điều tra định nghĩa, ID, phạm vi thời gian và độ đầy đủ. Không sửa bút toán thưởng, xóa sự kiện hoặc gộp ID chỉ để làm hai số bằng nhau.

### 7.3. Giữ thuộc tính tại mốc phân nhóm

Ngoài bài tập, tài khoản có thể đổi gói, quốc gia hoặc phiên bản ứng dụng. Nếu câu hỏi là “những ai thuộc nhóm lúc eligible”, ưu tiên dữ kiện gắn với lần eligible đó hoặc bảng phân nhóm lịch sử đã được xác thực. Không thay bằng giá trị hồ sơ hiện tại mà không nói rõ.

Dữ liệu đối chiếu chỉ cần khóa giả danh, tên sự kiện, thời gian và thuộc tính thiết yếu. Không xuất email, số điện thoại hay dữ liệu cá nhân không phục vụ phép đo. Giới hạn người được xem danh sách và không bật chia sẻ công khai để tiện gửi báo cáo.

## 8. Mã giả để người phân tích kiểm lại độc lập

Mã dưới đây mô tả quy tắc, không phải cú pháp nhập trực tiếp vào Mixpanel. Trong mẫu có đúng một eligible cho mỗi tài khoản. Nếu dữ liệu thật có nhiều lần eligible, phải định nghĩa khóa lần đủ điều kiện và cách chọn mốc trước khi áp dụng; không tự lấy lần gần nhất để làm đẹp kết quả.

```text
E = tập account có eligible đúng phạm vi Q01/M01
C = tập rỗng
R_calendar = tập rỗng
R_rolling_observed = tập rỗng

cho mỗi account trong E:
    t0 = timestamp eligible đã được hiểu đúng theo UTC+7
    eligible_date = lấy ngày địa phương UTC+7 của t0

    valid_confirmations = các confirmed cùng account mà:
        confirmed_time > t0
        và confirmed_time <= t0 + 60 giây
    nếu valid_confirmations không rỗng:
        thêm account vào C

    nếu tồn tại app_open cùng account mà:
        ngày địa phương UTC+7 của app_open = eligible_date + 1 ngày:
        thêm account vào R_calendar

    nếu tồn tại app_open cùng account mà:
        app_open_time >= t0 + 24 giờ
        và app_open_time < t0 + 48 giờ:
        thêm account vào R_rolling_observed

    rolling_complete(account) =
        dữ liệu nguồn đã đầy đủ cho toàn bộ khoảng [t0 + 24 giờ, t0 + 48 giờ)

xuất một dòng mỗi account:
    eligible_time, eligible_date,
    valid_confirmation_times, in_C,
    calendar_return_times, in_R_calendar,
    rolling_window_start, rolling_window_end, rolling_complete

chỉ tính tỷ lệ rolling cuối cùng khi mẫu nền cần báo cáo đã đủ quan sát
```

Phép kiểm tra “tồn tại” tránh nhân dòng khi U01 có hai confirmed và U05 có hai app_open. Nếu dùng phép nối bảng, phải kiểm soát quan hệ một-nhiều trước khi cộng số người; không đếm số dòng sau nối rồi gọi đó là tài khoản duy nhất.

Bảng kết quả theo tài khoản là căn cứ giải thích. Phần trăm là lớp tổng hợp cuối, không phải đầu vào để suy ngược ai đã được tính.

## 9. Bàn giao kết quả đủ để ra quyết định

Một hồ sơ đối chiếu ngắn nên có:

1. Câu hỏi sản phẩm và định nghĩa chỉ số có phiên bản.
2. Dự án, bộ lọc, mốc eligible, kiểu ngày, timezone, đơn vị đếm và thời điểm chạy.
3. Mốc dữ liệu đầy đủ, phạm vi nguồn và bảng theo từng tài khoản.
4. Danh sách chuẩn, danh sách công cụ, phần thừa/thiếu và giải thích.
5. Kết luận nào đã chốt, phần nào đang chờ dữ liệu hoặc chờ kiểm tra cấu hình.
6. Người phụ trách phân tích xác nhận phép đo và Product Manager duyệt phạm vi sử dụng kết quả.

### Mẫu kết luận cho tình huống này

> Với dữ liệu Q01/M01 của mẫu năm tài khoản, đầy đủ đến hết 13/04/2027 theo UTC+7, nhóm chuyển đổi hợp lệ trong 60 giây từ eligible gồm U01, U03 và U05, đạt 3/5. Giữ eligible làm mốc ngày, hai trong ba tài khoản chuyển đổi mở lại vào ngày lịch kế tiếp, đạt 2/3. Nếu xét toàn bộ nhóm đủ điều kiện, ba trong năm tài khoản mở lại, đạt 3/5. U05 được tính một lần dù có hai app_open. Chưa chốt kết quả theo cửa sổ 24 đến dưới 48 giờ vì quan sát chưa đủ. Các số này kiểm tra cách đo của mẫu giả lập, không chứng minh thay đổi giao diện gây tăng quay lại.

Đoạn trên là kết quả tính từ CSV, không phải xác nhận đã đối chiếu xong một dự án Mixpanel thực. Khi thực hành trên công cụ, thêm trạng thái riêng: “đã khớp thành viên”, “còn chênh U04 do quy tắc funnel”, hoặc “chưa có quyền xem danh sách”. Không biến cấu hình dự định thành thao tác đã hoàn tất.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Gọi 2/3 và 3/5 là hai phiên bản của cùng một tỷ lệ | Đã thay C bằng E; U02 được thêm nên không thể quy chênh lệch cho hành vi sản phẩm | Ghi tên mẫu nền và danh sách tử số, mẫu số. Sai: “retention giảm”. Đúng: “D1 lịch trên C là 2/3; trên E là 3/5” |
| Đếm ba lượt mở trong C thành ba người quay lại | U05 mở hai lần; đếm dòng hoặc phép nối một-nhiều làm phình tử số | Dùng account duy nhất hoặc phép kiểm tra tồn tại. Ba dòng app_open trong C chỉ tương ứng U01 và U05 |
| Đổi sự kiện bắt đầu thành confirmed khi lọc C | Nhầm điều kiện chọn người với mốc ngày; U05 bị chuyển lần mở 13/04 sang D0 | Giữ A=eligible, B=app_open; dùng C làm bộ lọc riêng, đọc ô eligible ngày 12/04 |
| Nhận toàn bộ ứng viên funnel làm C, kể cả U04 | Dung sai thứ tự hai giây của Mixpanel khác quy tắc raw nghiêm ngặt | Kiểm `0 < delta <= 60` trên raw; loại U04 có delta −1 giây và ghi khác biệt công cụ, không sửa timestamp |
| Bắt buộc tap hoặc loại xác nhận đúng 60 giây | Đã thay hợp đồng chỉ số, làm mất U03 dù hợp lệ | Không thêm tap vào chỉ số chính; dùng biên trên bao gồm 60, đối chiếu U03=60 và U02=61 giây |
| Gắn `Z` vào giờ UTC+7, hoặc lấy ngày UTC để so D1 địa phương | Diễn giải sai thời điểm hoặc ngày, nhất là ở U05 qua nửa đêm | Gắn offset đúng `+07:00`, chuyển thời điểm nếu cần rồi lấy ngày theo UTC+7; không đổi cấu hình dự án thật để ép khớp |
| Công bố rolling bằng 0% vì chưa thấy app_open hợp lệ | Phần cuối cửa sổ còn thiếu bị coi là không quay lại | Ghi “chưa đủ quan sát”; thu đủ phần còn thiếu đến trước 14/04 23:59:30 UTC+7 cho cả mẫu, kiểm cả sự kiện đến muộn rồi mới chốt |
| Lưu cohort rồi coi đó là danh sách đóng băng của lần chạy | Điều kiện ngày tương đối hoặc thuộc tính hồ sơ mới nhất có thể làm thành viên đổi | Lưu phiên bản điều kiện, mốc đầy đủ và danh sách account tại lần chạy; so phần vào/rời nhóm trước khi so tỷ lệ |

## Bài thực hành

Bốn bài dưới đây giải độc lập. Chỉ dùng mẫu năm tài khoản Q01/M01 ở mục 3; không nối với hồ sơ phỏng vấn hoặc hai đợt ra mắt. Mọi danh sách “mô phỏng công cụ” dưới đây chỉ là dữ kiện của bài kiểm tra, không phải kết quả đã quan sát trên Mixpanel.

### Bài 1. Sửa đơn vị đếm và tên chỉ số

**Đầu vào:** E gồm U01–U05; C gồm U01, U03, U05. Ngày 13/04 UTC+7 có app_open của U01 lúc 08:30, U02 lúc 09:00, U05 lúc 10:00 và 10:05. Bản nháp viết: “Ba người trong C quay lại nên D1 là 100%; tính toàn bộ E thì bốn người quay lại, đạt 80%.”

**Đầu ra:** Viết bảng hai dòng cho D1 lịch trên C và trên E, có tập tài khoản quay lại, tử số, mẫu số và tỷ lệ; thêm một câu chỉ rõ lỗi đếm trong bản nháp.

### Bài 2. Kiểm tra nhóm funnel ở các biên

**Đầu vào:** Trong CSV, chênh lệch confirmed so với eligible lần lượt là U01: +30/+35 giây; U02: +61; U03: +60; U04: −1; U05: +40. U03 không có tap. Một danh sách ứng viên funnel mô phỏng gồm U01, U03, U04, U05; quy tắc nghiệp vụ vẫn là `0 < delta <= 60`.

**Đầu ra:** Lập bảng năm dòng đánh dấu thuộc C hay không và lý do; nêu tài khoản thừa trong danh sách ứng viên, cơ chế Mixpanel cần kiểm tra và cách xử lý mà không sửa sự kiện nguồn. Tính riêng tập C nếu người khác thêm tap bắt buộc, rồi giải thích vì sao không được gọi đó là sửa chỉ số chính.

### Bài 3. Kiểm toán mốc thời gian và độ đầy đủ

**Đầu vào:** U01 eligible lúc `2027-04-12 09:00:00+07:00`, app_open lúc `2027-04-13 08:30:00+07:00`. U05 eligible lúc `2027-04-12 23:59:30+07:00`, confirmed lúc `2027-04-13 00:00:10+07:00`, app_open lúc 13/04 10:00 và 10:05 UTC+7. Dữ liệu chỉ đầy đủ trước `2027-04-14 00:00:00+07:00`.

**Đầu ra:** Chuyển eligible và confirmed của U05 sang UTC có `Z`; xác định ngày D1 lịch vẫn theo UTC+7. Ghi cửa sổ rolling và phần chưa quan sát của U01, U05; kết luận có được công bố tỷ lệ rolling cuối cùng cho cả mẫu hay không. Nêu mốc thu thập tối thiểu để toàn bộ năm tài khoản đủ cửa sổ.

### Bài 4. Thiết kế gói nghiệm thu khi tổng số vẫn bằng nhau

**Đầu vào:** Theo raw Q01/M01 đầy đủ ngày 13/04 UTC+7, tập chuẩn của ô D1 lịch trong C là G={U01,U05}. Trong một phép kiểm thử mô phỏng, danh sách ô công cụ là M={U01,U02}; cả hai bên cùng hiển thị số 2. Chưa có bằng chứng về nguyên nhân sai lệch hoặc đã chạy trên dự án thật.

**Đầu ra:** Tính phần khớp/thừa/thiếu. Viết gói bàn giao sáu dòng gồm định nghĩa, cấu hình, mốc đầy đủ, bằng chứng chênh lệch, thứ tự điều tra và trạng thái duyệt; thêm ba điều kiện nghiệm thu Given–When–Then. Phân biệt nhánh nguồn ban đầu khác raw xuất từ Mixpanel với nhánh cả hai raw có sự kiện nhưng báo cáo bỏ sót. Không đề xuất nhập CSV, gộp ID hay đổi timezone sản xuất chỉ để hai số giống nhau.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.**

| Chỉ số | Tập quay lại | Tử số / mẫu số | Tỷ lệ |
|---|---|---|---|
| D1 lịch trên C | U01, U05 | 2/3 | Khoảng 66,7% |
| D1 lịch trên E | U01, U02, U05 | 3/5 | 60% |

U05 có hai app_open nhưng là một account; số dòng sự kiện không phải số tài khoản. U02 chỉ được tính ở câu hỏi trên E vì không thuộc C.

**Bài 2.**

| Tài khoản | Thuộc C? | Giải thích |
|---|---|---|
| U01 | Có | +30 và +35 đều hợp lệ, nhưng tính một account |
| U02 | Không | +61 vượt giới hạn đúng một giây |
| U03 | Có | +60 thuộc biên trên; chỉ số không yêu cầu tap |
| U04 | Không | −1 là trước eligible, vi phạm biên dưới nghiêm ngặt |
| U05 | Có | +40 hợp lệ dù đổi ngày lịch |

Ứng viên thừa U04. Kiểm cơ chế dung sai thứ tự hai giây được mô tả trong [Funnels FAQ](https://docs.mixpanel.com/docs/reports/funnels/funnels-faq); đây là lời giải thích khả dĩ theo tài liệu, không phải xác nhận một lần chạy. Giữ nhóm chuẩn từ raw, lưu chênh lệch và điều kiện lọc; không dịch timestamp. Thêm tap bắt buộc làm C còn U01, U05, loại U03 bởi một yêu cầu mới, nên phải đặt phiên bản và tên chỉ số khác.

**Bài 3.** Eligible U05 là `2027-04-12 16:59:30Z`; confirmed là `2027-04-12 17:00:10Z`. Đây là chuyển biểu diễn thời điểm, không đổi ngày gốc nghiệp vụ: eligible thuộc 12/04 UTC+7, nên D1 lịch là 13/04 UTC+7 và app_open đã cho thuộc ngày đích.

| Tài khoản | Cửa sổ rolling UTC+7 | Phần chưa quan sát UTC+7 |
|---|---|---|
| U01 | [13/04 09:00, 14/04 09:00) | [14/04 00:00, 14/04 09:00) |
| U05 | [13/04 23:59:30, 14/04 23:59:30) | [14/04 00:00, 14/04 23:59:30) |

Năm 2027 áp dụng cho bảng. Các app_open đã cho đều sớm hơn 24 giờ; chưa có lần mở thuộc cửa sổ rolling nhưng chưa được chốt 0%. Cần nguồn đầy đủ cho toàn bộ sự kiện trước `2027-04-14 23:59:30+07:00`, là cuối cửa sổ muộn nhất trong mẫu, và xác nhận xử lý sự kiện đến muộn. Lấy dữ liệu đầy đủ hết ngày 14/04 là cách thu thập đơn giản đáp ứng mốc này.

**Bài 4.** Phần khớp M ∩ G={U01}; thừa M \\ G={U02}; thiếu G \\ M={U05}. Tổng bằng nhau che giấu việc thay sai một thành viên. Gói bàn giao có thể viết:

1. **Định nghĩa:** Q01/M01, account duy nhất, C thỏa `0 < delta <= 60`, ngày gốc eligible, D1 lịch đúng ngày kế tiếp.
2. **Cấu hình:** A=eligible ngày 12/04/2027 UTC+7, B=app_open, lọc C đã đối chiếu, Calendar, On; đọc đúng ô D1.
3. **Mốc đầy đủ:** trước 14/04/2027 00:00 UTC+7; đủ D1 lịch nhưng chưa đủ rolling.
4. **Bằng chứng:** giữ hai danh sách cùng khóa account và phiên bản; ghi thừa U02, thiếu U05, không chỉ ghi “hai bên đều bằng 2”.
5. **Điều tra:** so mẫu nền E/C và ánh xạ ID, rồi mốc eligible/confirmed, timezone và phạm vi. Nếu nguồn ban đầu có nhưng raw Mixpanel không có, kiểm đường gửi/nhập; nếu cả hai raw có mà ô không tính, kiểm cấu hình báo cáo, ID và phạm vi quan sát.
6. **Duyệt:** phép thử chưa khớp; không ghi đã hoàn tất trên công cụ thật. Người phân tích xác nhận sau khi khớp thành viên, Product Manager duyệt phạm vi kết luận mô tả.

Ba điều kiện nghiệm thu:

- **Given** G và M đã quy về cùng khóa và cùng mốc, **When** tính hiệu tập, **Then** chỉ đạt khi cả thừa lẫn thiếu đều rỗng. Cùng số 2 chưa đạt vì không chứng minh cùng người.
- **Given** cùng C có U05 xác nhận qua nửa đêm, **When** dựng D1 lịch, **Then** mốc vẫn là eligible và app_open 13/04 của U05 được xét ở D1. Điều này ngăn bộ lọc làm đổi đồng hồ.
- **Given** dữ liệu chỉ hết 13/04, **When** yêu cầu ký duyệt rolling 24–48 giờ, **Then** ghi chờ dữ liệu thay vì tỷ lệ cuối cùng. Điều này giữ phần chưa quan sát tách khỏi kết quả không quay lại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao phải so danh sách tài khoản ở đúng ô D1 thay vì chỉ so tổng phần trăm trên biểu đồ?
2. Lưu tên cohort có bảo đảm thành viên không đổi giữa hai lần chạy không? Thuộc tính hồ sơ mới nhất ảnh hưởng thế nào?
3. `On` và `On or After` trả lời hai câu hỏi quay lại khác nhau như thế nào?
4. Vì sao không được dùng một mã thiết bị thay trực tiếp cho account khi đối chiếu?
5. CSV thành viên cohort và raw event export phục vụ hai bước kiểm chứng khác nhau nào? Nhập CSV cohort có hoàn toàn chỉ đọc không?
6. D1 lịch của nhóm C bằng 2/3 có chứng minh cách hiển thị Q01 mới gây tăng giữ chân không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Tổng hoặc phần trăm có thể bằng nhau dù thành viên khác; danh sách đúng ô giúp tìm người thừa/thiếu theo cùng mốc và mẫu nền. Danh sách toàn dự án không chứng minh ai thuộc ô đang so.
2. Không. Cohort theo điều kiện có thể thay đổi khi thời gian hoặc dữ kiện thay đổi; thuộc tính hồ sơ thông thường dùng giá trị mới nhất có thể đưa account vào/rời nhóm dù sự kiện cũ không đổi. Cần giữ định nghĩa, thời điểm, mốc đầy đủ và danh sách lần chạy, hoặc dùng cách phân nhóm lịch sử phù hợp đã xác thực.
3. `On` đòi hỏi quay lại đúng khoảng đã chọn; `On or After` tính cả các khoảng sau đó. Vì bài hỏi đúng ngày lịch kế tiếp nên chọn `On` cùng chế độ calendar, không dùng câu hỏi “từng quay lại về sau” thay thế. Xem [Retention](https://docs.mixpanel.com/docs/reports/retention).
4. Một account có thể liên quan nhiều thiết bị hoặc định danh phân tích. Dùng khóa khác nhau có thể tách một account hoặc gộp nhầm các account, làm sai cả mẫu nền lẫn tử số; phải kiểm ánh xạ trước khi đếm duy nhất.
5. CSV thành viên cho biết ai nằm trong nhóm; raw event export cho phép kiểm sự kiện, thứ tự và thời gian của họ. Nhập CSV để tạo cohort có thể cập nhật thuộc tính hoặc tạo hồ sơ mới theo [Cohorts](https://docs.mixpanel.com/docs/users/cohorts), nên không phải một thao tác đọc vô hại trên dự án thật.
6. Không. Đây là mẫu giả lập năm tài khoản để kiểm phép đo, không có căn cứ so sánh nhân quả về thay đổi giao diện. Không cộng mẫu này với các đợt ra mắt hay nối với người phỏng vấn; Product Manager chỉ duyệt phạm vi mô tả mà bằng chứng hỗ trợ.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi phiên bản định nghĩa, phạm vi Q01/M01 và mẫu năm account; không trộn với dữ liệu phỏng vấn hoặc đợt ra mắt.
- [ ] Ghi riêng danh sách E, C, tử số và mẫu số của từng chỉ số; không gọi 2/3 và 3/5 là cùng câu hỏi.
- [ ] Kiểm C bằng raw với `0 < delta <= 60`, gồm U01 lặp, U02=61, U03=60, U04=−1 và U05 qua nửa đêm; không thêm tap.
- [ ] Chuẩn hóa account với định danh Mixpanel và lưu danh sách tại lần chạy, không mặc định tên cohort là ảnh chụp cố định.
- [ ] Giữ eligible là A và app_open là B; lọc C riêng, Calendar + On và đúng ô eligible ngày 12/04/2027.
- [ ] Kiểm timestamp và ngày theo UTC+7; phân biệt chuyển UTC với gắn sai ký tự Z; không đổi timezone dự án sản xuất để thử.
- [ ] Đếm account duy nhất; đối chiếu tập thừa/thiếu của ô, không chỉ so tổng hoặc số dòng sau nối.
- [ ] Ghi mốc dữ liệu đầy đủ trước 14/04 00:00 UTC+7; hoãn rolling cuối cùng và liệt kê phần thiếu đến cuối cửa sổ từng account.
- [ ] Chỉ lưu trường giả danh cần thiết, kiểm quyền người xem và tránh nhập CSV, gộp ID hoặc sửa raw để ép khớp.
- [ ] Ghi rõ kết quả tính từ CSV, phần đã/chưa kiểm chứng trên công cụ, người xác nhận phân tích và phạm vi Product Manager duyệt; không kết luận nhân quả.

## Tổng kết

Một hồ sơ đáng tin phải chỉ ra được ai được tính, theo mốc nào và dữ liệu đã đầy đủ đến đâu. Khi các điều này có thể dựng lại, Product Manager mới có nền tảng để bàn tiếp về giả thuyết, ưu tiên sửa luồng và kế hoạch thu thập thêm bằng chứng.

## Tài liệu tham khảo

1. [Mixpanel — Cohorts](https://docs.mixpanel.com/docs/users/cohorts): Tra cách xem thành viên từ ô báo cáo, dùng cohort làm bộ lọc, thuộc tính hồ sơ hiện tại và tác động khi tạo cohort qua CSV.
2. [Mixpanel — Retention](https://docs.mixpanel.com/docs/reports/retention): Tra `On` so với `On or After`, chế độ calendar/rolling và cách đọc các khoảng quay lại.
3. [Mixpanel — Funnels FAQ](https://docs.mixpanel.com/docs/reports/funnels/funnels-faq): Tra dung sai thứ tự hai giây để giải thích vì sao ứng viên U04 có thể khác quy tắc raw của bài.
4. [Mixpanel — Identity Management Overview](https://docs.mixpanel.com/docs/tracking-methods/id-management): Tra `distinct_id` và ánh xạ định danh trước khi đối chiếu tài khoản duy nhất.
5. [Mixpanel — Download Data](https://docs.mixpanel.com/reference/raw-event-export): Tra xuất sự kiện thô để phân biệt sai lệch nguồn gửi/nhập với sai lệch báo cáo.
6. [Mixpanel — Managing Projects](https://docs.mixpanel.com/docs/orgs-and-projects/managing-projects): Tra cấu hình timezone và môi trường dự án; không tự đổi cấu hình sản xuất phục vụ bài kiểm tra.
