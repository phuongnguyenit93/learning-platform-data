# Nghiệm thu thêm, sửa, hoàn thành, lọc công việc, độ đáp ứng khi chạy nền và sao lưu phục hồi

> **Trọng tâm bài học:** đặc tả nghiệm thu phải nối thao tác thêm, sửa, hoàn thành và lọc với dữ liệu theo ID, metadata và kết quả giao diện mong đợi. **Nguyên tắc cốt lõi:** chỉ chấp nhận tác vụ nền và sao lưu phục hồi khi vừa có kết quả đúng vừa giữ được độ đáp ứng, ranh giới dữ liệu và đường quay lui an toàn; đáp án tham chiếu không phải bằng chứng đã chạy ứng dụng.

## Mục tiêu học tập

- Chuyển yêu cầu “thêm, sửa, hoàn thành, lọc được” thành điều kiện đầu vào, kết quả và bất biến rõ ràng.
- Dùng fixture cố định để phân biệt lỗi nghiệp vụ, lỗi hiển thị và lỗi lưu trữ.
- Đặt tiêu chí đo độ đáp ứng thay cho nhận xét “có vẻ mượt”.
- Mô tả luồng sao lưu, phục hồi và quay lui mà không đánh đổi dữ liệu hiện có.
- Phân biệt một kế hoạch nghiệm thu hoàn chỉnh với bằng chứng ứng dụng đã đạt nghiệm thu.

Một ứng dụng quản lý công việc desktop chưa thể coi là đạt chỉ vì cửa sổ mở được và nút **Lưu** hiện thông báo thành công. Cần chứng minh rằng dữ liệu được lưu đúng, thao tác thất bại không để lại thay đổi dở dang, giao diện không bị chặn bởi tác vụ nền và bản sao lưu thực sự có thể đưa ứng dụng về trạng thái đã chọn.

Bài này thuộc dự án quản lý công việc desktop trong module xây dựng và phát hành ứng dụng Python. Trọng tâm là **đặc tả nghiệm thu có thể đối chiếu**, nối hành vi giao diện với quy tắc nghiệp vụ và dữ liệu lưu bền vững. Bối cảnh giả định là ứng dụng một người dùng, thuộc quyền quản lý của người học, dùng Python, Tkinter và SQLite. Không có đồng bộ máy chủ, tài khoản, dữ liệu khách hàng hay nội dung cá nhân.

> **Phạm vi tài liệu:** mọi bảng dữ liệu, thông điệp worker, thời gian và kết quả dưới đây là fixture hoặc hành vi tham chiếu do bài học quy định. Đây không phải biên bản chạy thật. Bài không khởi chạy ứng dụng, thao tác UI, tạo cơ sở dữ liệu, chạy kiểm thử, tạo backup hay phục hồi tệp. Khi chưa có bằng chứng từ một đợt nghiệm thu được cho phép riêng, trạng thái thực thi phải là `NOT_RUN`, không được ghi `PASS`.

## 1. Hợp đồng hành vi trước khi viết ca nghiệm thu

Các quy tắc trong mục này là **lựa chọn của dự án hư cấu**, không phải mặc định của mọi ứng dụng Python. Nếu một sản phẩm chọn cách khác, cần thống nhất hợp đồng mới trước khi thay kết quả mong đợi.

### 1.1. Mô hình công việc

| Trường | Quy tắc tham chiếu |
|---|---|
| `id` | Định danh duy nhất, bất biến trong vòng đời một bản ghi; không dùng vị trí dòng trên UI làm ID |
| `title` | Chuỗi Unicode, chuẩn hóa NFC rồi bỏ khoảng trắng hai đầu; từ 1 đến 120 code point sau chuẩn hóa |
| `notes` | Chuỗi Unicode NFC, tối đa 2.000 code point; cho phép rỗng và xuống dòng; giữ khoảng trắng nội dung |
| `status` | Chỉ nhận `todo` hoặc `done` |
| `due_date` | Ngày hợp lệ theo dạng `YYYY-MM-DD` hoặc `null`; không có giờ hay múi giờ |
| `created_at` | Dấu thời gian UTC lúc tạo, không đổi khi sửa hoặc hoàn thành |
| `updated_at` | Dấu thời gian UTC của lần thay đổi dữ liệu có hiệu lực gần nhất |
| `completed_at` | `null` khi `todo`; dấu thời gian UTC khi chuyển sang `done` |
| `revision` | Số nguyên dương; bắt đầu từ 1, tăng 1 cho mỗi thay đổi có hiệu lực |

Giới hạn code point là quy tắc đếm ký tự của fixture, không phải số byte UTF-8 hay số ô hiển thị. Tiêu đề 120 chữ `a` hợp lệ; 121 chữ `a` không hợp lệ. Chuỗi chỉ chứa khoảng trắng hoặc tab không hợp lệ sau khi bỏ khoảng trắng hai đầu. Ngày không có thực như `2025-02-30` bị từ chối. Không áp đặt “hạn phải ở tương lai”, vì fixture có ngày cố định.

NFC giúp đưa những biểu diễn Unicode tương đương về cùng dạng chuẩn; Python cung cấp thao tác này qua `unicodedata.normalize()`. Quy tắc NFC của bài không đồng nghĩa với bỏ dấu tiếng Việt. [Tài liệu Python về chuẩn hóa Unicode](https://docs.python.org/3.13/library/unicodedata.html#unicodedata.normalize).

### 1.2. Thêm, sửa và hoàn thành

- Tạo mới luôn có `status=todo`, `completed_at=null`, `revision=1`. `created_at` và `updated_at` bằng thời điểm tạo.
- Sửa cho phép đổi `title`, `notes`, `due_date`; giữ nguyên `id`, `created_at`, trạng thái và thời điểm hoàn thành. Lưu nội dung không thay đổi sau chuẩn hóa là thao tác không có hiệu lực, không tăng `revision`.
- Hoàn thành là lệnh **đặt trạng thái thành `done`**, không phải lệnh đảo trạng thái. Lần chuyển đầu tiên gán `completed_at=updated_at=thời điểm chuyển`, tăng `revision` một lần.
- Lặp lệnh hoàn thành trên bản ghi đã `done` không đổi dữ liệu và không đổi dấu thời gian. Bài không yêu cầu tính năng mở lại công việc.
- Hai công việc khác nhau được phép trùng tiêu đề. Chống gửi lặp khi một yêu cầu còn đang chờ không có nghĩa là đặt ràng buộc tiêu đề duy nhất.
- Chỉ báo lưu thành công khi thay đổi đã được xác nhận lưu bền vững. Nếu có lỗi trước commit, dữ liệu giữ nguyên, bản nháp vẫn còn để người dùng sửa hoặc thử lại. Lỗi sau commit nhưng trước xác nhận UI được xử lý riêng ở mục 4.

### 1.3. Lọc, thứ tự và bộ đếm

Hợp đồng lọc của bài gồm hai điều kiện kết hợp bằng **AND**:

1. Trạng thái chọn một trong `all`, `todo`, `done`.
2. Từ khóa tìm chuỗi con trong **tiêu đề**, không tìm trong ghi chú. Từ khóa được bỏ khoảng trắng hai đầu, chuẩn hóa NFC và so sánh không phân biệt hoa thường bằng quy tắc `casefold` trên cả hai phía. Dấu tiếng Việt được giữ.

Từ khóa rỗng khớp mọi tiêu đề. `%`, `_` và dấu nháy được hiểu là ký tự thông thường, không phải ký tự đại diện hay câu lệnh. Kết quả luôn xếp theo `id` tăng dần trong fixture. Khi triển khai bằng truy vấn, thứ tự phải được chỉ định, không dựa vào thứ tự ngẫu nhiên của kho lưu trữ.

```text
QUY TẮC THAM CHIẾU, KHÔNG PHẢI MÃ CHẠY

khóa_tìm(s) = NFC(casefold(NFC(s)))
q = khóa_tìm(bỏ_khoảng_trắng_hai_đầu(từ_khóa))

khớp(t) = (bộ_lọc = all HOẶC t.status = bộ_lọc)
          VÀ (q là chuỗi con của khóa_tìm(t.title))

kết_quả = các t khớp, sắp theo id tăng dần
```

UI hiển thị riêng `đang thấy / tổng số`, cùng tổng số `todo` và `done` của toàn bộ dữ liệu. Kết quả rỗng phải có lời giải thích và cách xóa lọc; không được giống lỗi tải dữ liệu. Sau thêm, sửa hoặc hoàn thành, các bộ đếm và danh sách được tính lại theo bộ lọc hiện hành. Một dòng biến mất khỏi bộ lọc không có nghĩa là bản ghi đã bị xóa.

## 2. Fixture B0: một điểm xuất phát duy nhất

Tên ứng dụng hư cấu là **Mộc Việc**, mã nhận diện dữ liệu `fictional.mocviec`, phiên bản lược đồ 1. Tất cả dữ liệu sau đều do bài học đặt ra.

Các ca độc lập ở mục 3 đến mục 5 đều bắt đầu từ **B0**, trừ khi ghi rõ trạng thái khác. “Về B0” chỉ là quy ước trong tài liệu, không phải chỉ dẫn ghi đè dữ liệu trên máy đang sử dụng.

| ID | Tiêu đề | Ghi chú | Trạng thái | Hạn |
|---|---|---|---|---|
| T001 | Soạn kế hoạch | Bản mẫu cho bài học. | todo | 2025-01-15 |
| T002 | Kiểm tra API | Đã đọc phản hồi mẫu. | done | 2025-01-16 |
| T003 | Đọc tài liệu Python | API chỉ nằm trong ghi chú. | todo | 2025-01-17 |
| T004 | Sao lưu thử nghiệm | Dữ liệu hư cấu. | done | null |
| T005 | Gửi bản nháp | Bản nháp không có người nhận thật. | todo | 2025-01-18 |
| T006 | Dọn bàn | Chuẩn bị góc học tập. | todo | null |

Metadata của B0:

- Mọi dòng có `created_at=2025-01-10T01:00:00Z`.
- T001, T003, T005, T006 có `revision=1`, `updated_at=created_at`, `completed_at=null`.
- T002 có `revision=2`, `updated_at=completed_at=2025-01-10T01:05:00Z`.
- T004 có `revision=2`, `updated_at=completed_at=2025-01-10T01:07:00Z`.
- Tổng cộng 6 công việc: 4 `todo`, 2 `done`. Mặc định `all`, từ khóa rỗng, chưa chọn dòng.

ID T007 ở các ca tạo mới là **bí danh cho ID mới được cấp trong fixture**. Sản phẩm dùng UUID có thể lập bảng ánh xạ bí danh; không cần đổi thuật toán cấp ID để bắt chước số thứ tự. Điều kiện cần là ID mới duy nhất và không làm thay đổi ID đã tồn tại.

Các thời điểm tham chiếu, không lấy từ đồng hồ thật:

| Ký hiệu | Giá trị UTC | Dùng cho |
|---|---|---|
| C | 2025-01-10T02:00:00Z | Tạo T007 |
| E | 2025-01-10T02:10:00Z | Sửa T003 hoặc T002 trong ca tương ứng |
| D | 2025-01-10T02:20:00Z | Hoàn thành T005 |
| D2 | 2025-01-10T02:21:00Z | Gửi lặp lệnh hoàn thành T005 |

Nếu triển khai không hỗ trợ đồng hồ giả lập, lần nghiệm thu thật phải đối chiếu quan hệ thời gian và khoảng cho phép đã thống nhất, không buộc đồng hồ thực trả về năm 2025. Các bảng trong bài vẫn là đáp án tham chiếu với C, E, D cố định.

## 3. Nghiệm thu thêm và sửa

Một ca đầy đủ cần có: mã ca, tiền điều kiện, hành động, thay đổi dữ liệu mong đợi, kết quả UI, bất biến và bằng chứng cần thu. “Nhấn nút không báo lỗi” chưa phải đáp án.

### 3.1. Thêm công việc

**A01 — Thêm hợp lệ**

- Xuất phát B0, bộ lọc `all`, từ khóa rỗng.
- Nội dung nhập: tiêu đề `  Ôn Python  `, ghi chú `Bài tập giả lập.`, hạn `2025-01-20`.
- Yêu cầu lưu tại C, chỉ có một yêu cầu đang chờ cho lần lưu này.
- Trạng thái tham chiếu: xuất hiện đúng một T007 với tiêu đề `Ôn Python`, ghi chú và hạn như đã nhập, `todo`, `revision=1`, `created_at=updated_at=C`, `completed_at=null`.
- Tổng số thành 7, `todo=5`, `done=2`; bộ lọc hiện tại thấy 7 dòng.
- Sáu dòng B0 không đổi bất kỳ trường nào. Giao diện kết thúc trạng thái “đang lưu” và chỉ thông báo thành công sau xác nhận lưu.

Biến thể của A01 với bộ lọc `done`: T007 vẫn phải được lưu nhưng không xuất hiện trong danh sách đã hoàn thành. Bộ đếm tổng là 7, đang thấy 2. Thông báo nên giải thích công việc mới chưa khớp bộ lọc, thay vì tự ý đổi trạng thái T007 thành `done`.

| Mã | Đầu vào hoặc tình huống từ B0 | Kết quả tham chiếu |
|---|---|---|
| A02 | Tiêu đề rỗng, hoặc chỉ khoảng trắng và tab | Báo lỗi tại tiêu đề; không có T007; tổng vẫn 6 |
| A03 | Tiêu đề gồm đúng 120 chữ `a`, ghi chú rỗng, không hạn | Hợp lệ; một bản ghi mới `todo`; không tự đặt hạn |
| A04 | Tiêu đề gồm 121 chữ `a` | Từ chối; không cắt cụt rồi tự lưu |
| A05 | Ghi chú 2.000 chữ `a` / 2.001 chữ `a` | Trường hợp đầu hợp lệ, trường hợp sau bị từ chối; đây là hai ca độc lập |
| A06 | Hạn `2025-02-30` | Từ chối ngày không hợp lệ, giữ bản nháp |
| A07 | Nhập hợp lệ rồi chọn Hủy | Không tạo bản ghi; B0 giữ nguyên |
| A08 | Hai tín hiệu Lưu cho cùng biểu mẫu trong lúc lần đầu còn chờ | Chỉ một yêu cầu có hiệu lực, chỉ một T007 |
| A09 | Một lần tạo bị lỗi ghi trước khi commit | Không báo thành công; B0 giữ nguyên; giữ nội dung đã nhập để thử lại |

Không dùng A08 để cấm người dùng tạo hai công việc trùng tiêu đề ở **hai lần gửi riêng biệt đã hoàn tất**. Hai hành vi này khác nhau. Cũng không đánh dấu A09 đạt chỉ vì UI không hiện dòng mới: còn phải có bằng chứng rằng kho lưu trữ không có bản ghi “mồ côi”.

### 3.2. Sửa công việc theo ID

**E01 — Sửa công việc chưa hoàn thành**

Từ B0, chọn T003 theo ID và thay:

```text
title = Đọc tài liệu ASGI
notes = Đọc mục máy chủ.
due_date = null
thời điểm lưu = E
```

Kết quả tham chiếu:

- Chỉ T003 thay đổi ba trường trên, `updated_at=E`, `revision=2`.
- `created_at` vẫn là `2025-01-10T01:00:00Z`, `status=todo`, `completed_at=null`.
- Tổng vẫn 6, `todo=4`, `done=2`.
- Nếu đang lọc `python`, T003 biến mất sau lưu; đổi sang `asgi` thấy T003. Không dùng chỉ số dòng cũ để vô tình sửa T004 khi danh sách đổi thứ tự hoặc đổi lọc.

Các ca bổ sung:

| Mã | Tình huống | Kết quả tham chiếu |
|---|---|---|
| E02 | Đổi nội dung T003 rồi Hủy | T003 khớp B0 hoàn toàn |
| E03 | Xóa trắng tiêu đề T003 rồi Lưu | Lỗi nhập liệu; không cập nhật riêng ghi chú hoặc hạn |
| E04 | Lưu lại T003 không có thay đổi sau chuẩn hóa | Không tăng revision, không đổi updated_at |
| E05 | Từ B0, sửa tiêu đề T002 thành `Kiểm tra API v2` tại E | T002 vẫn done, completed_at vẫn 01:05:00Z, created_at không đổi; revision=3, updated_at=E |
| E06 | Lỗi ghi trước commit của yêu cầu sửa hợp lệ | Không có trạng thái “tiêu đề mới, hạn cũ”; toàn bộ thay đổi bị hủy, bản nháp còn |
| E07 | Bản nháp dựa trên revision cũ nhưng dữ liệu đã thay đổi | Báo xung đột và cho tải lại; không âm thầm ghi đè thay đổi mới hơn |

E07 là tình huống mô phỏng lớp lưu trữ trả về xung đột, không yêu cầu mở nhiều phiên bản thật của ứng dụng. Thông báo lỗi nên nói việc gì chưa lưu được và người dùng có thể làm gì; chi tiết kỹ thuật nằm trong bằng chứng chẩn đoán, không thay bằng một hộp thoại traceback khó hiểu.

## 4. Nghiệm thu hoàn thành và tính nhất quán

**D01 — Hoàn thành một lần** bắt đầu từ B0:

1. Bộ lọc là `todo`, từ khóa rỗng; danh sách tham chiếu `[T001, T003, T005, T006]`.
2. Yêu cầu hoàn thành T005 tại D.
3. T005 chuyển thành `done`, `completed_at=updated_at=D`, `revision=2`; tiêu đề, ghi chú, hạn, ID và thời điểm tạo giữ nguyên.
4. Bộ lọc `todo` còn `[T001, T003, T006]`; bộ đếm tổng vẫn 6, chưa xong 3, đã xong 3.
5. Đổi sang `done` thấy `[T002, T004, T005]`; chọn `all` thấy đủ 6 dòng.

**D02 — Hoàn thành lặp** tiếp tục đúng trạng thái sau D01. Yêu cầu hoàn thành lại T005 tại D2 không đổi bất kỳ trường nào. Đặc biệt, `completed_at` vẫn D, không phải D2; `revision` vẫn 2. Đây là tính lũy đẳng của lệnh hoàn thành trong hợp đồng này.

**D03 — Không lưu được trạng thái** bắt đầu lại từ B0. Nếu kho lưu trữ từ chối yêu cầu hoàn thành T005 trước commit, T005 vẫn `todo`, `completed_at=null`, `revision=1`; bộ lọc `todo` vẫn có bốn dòng. UI không được giữ dấu tích thành công sau khi báo lỗi.

**D04 — Không chọn công việc**: nút hoàn thành bị vô hiệu hóa hoặc có hướng dẫn chọn một công việc, không tự chọn dòng đầu. Sau khi dòng vừa hoàn thành biến mất khỏi bộ lọc, một cú nhấn lặp không được áp dụng nhầm cho dòng kế tiếp. Việc chọn đối tượng thao tác phải gắn với ID và trạng thái yêu cầu, không chỉ với vị trí thị giác.

Các bất biến dùng chung:

```text
Tổng số = số todo + số done
Số ID duy nhất = số bản ghi
todo => completed_at là null
done => completed_at có giá trị
Thao tác chỉ đổi trạng thái => tổng số không đổi
Một lệnh thất bại trước commit => dữ liệu nghiệp vụ không đổi
```

Nếu dữ liệu đã commit nhưng UI chưa nhận được kết quả, đó không còn là lỗi “trước commit”. Thiết kế phải có cách đối chiếu lại yêu cầu hoặc tải lại trạng thái đã lưu trước khi cho gửi lại, tránh tạo hai bản ghi hoặc báo thất bại sai. Không giả định mọi lỗi giao diện đều đồng nghĩa với rollback dữ liệu.

## 5. Ma trận lọc có đáp án cố định

Mỗi dòng sau là một ca độc lập trên B0. Danh sách ID trong cột cuối là đáp án, không phải kết quả đo được.

| Mã | Trạng thái | Từ khóa | ID phải hiện theo thứ tự |
|---|---|---|---|
| F01 | all | rỗng | T001, T002, T003, T004, T005, T006 |
| F02 | todo | rỗng | T001, T003, T005, T006 |
| F03 | done | rỗng | T002, T004 |
| F04 | all | `PYTHON` | T003 |
| F05 | todo | `  Python  ` | T003 |
| F06 | done | `Python` | Không có |
| F07 | all | `API` | T002 |
| F08 | all | `sao lưu` | T004 |
| F09 | todo | `sao lưu` | Không có |
| F10 | all | `sao luu` | Không có |
| F11 | all | `GỬI` | T005 |
| F12 | all | Chỉ khoảng trắng và tab | Như F01 |
| F13 | all | `%` | Không có |
| F14 | all | `_` | Không có |
| F15 | all | `' OR 1=1 --` | Không có, không lỗi và không thay dữ liệu |
| F16 | all | `việc không tồn tại` | Không có, hiển thị trạng thái rỗng rõ ràng |

F07 cố ý phân biệt tìm trong tiêu đề với tìm cả ghi chú: T003 có chữ API trong ghi chú nhưng không được xuất hiện. F10 kiểm tra hợp đồng **giữ dấu**, không phải yêu cầu tự thêm tìm kiếm không dấu.

Bổ sung trường hợp Unicode: từ khóa được biểu diễn dưới dạng JSON `"Soa\u0323n ke\u0302\u0301 hoa\u0323ch"` phải khớp T001 sau NFC, tương đương tiêu đề `Soạn kế hoạch`. Chuỗi escape ở đây mô tả mã Unicode, không phải các ký tự gạch chéo cần gõ vào ô tìm kiếm.

Hai chuỗi tham chiếu cần đọc cùng ma trận:

- Sau E01, từ khóa `python` không còn kết quả trên tập sáu dòng; từ khóa `asgi` trả T003.
- Sau D01, bộ lọc `todo` và từ khóa `gửi` rỗng; đổi `done` với cùng từ khóa trả T005.

Nếu truy vấn lọc chạy bất đồng bộ, kết quả phải gắn với phiên truy vấn. Ví dụ yêu cầu Q1 tìm `python` được gửi trước Q2 tìm `API`, nhưng Q1 trả về sau Q2: UI phải giữ kết quả của Q2. Đúng từng truy vấn riêng lẻ nhưng hiển thị kết quả cũ cuối cùng vẫn là lỗi.

## 6. Độ đáp ứng: đo việc UI còn phục vụ người dùng

### 6.1. Nguyên nhân cần tách công việc nền

Tkinter xử lý sự kiện qua vòng lặp sự kiện. Trình xử lý kéo dài sẽ ngăn các sự kiện khác được phục vụ; tài liệu Python khuyên chia nhỏ công việc bằng timer hoặc chuyển công việc dài sang luồng khác. [Mô hình luồng của Tkinter](https://docs.python.org/3.13/library/tkinter.html#threading-model).

Quy ước kiến trúc của dự án này:

```text
UI thread: nhận thao tác -> gửi yêu cầu có ID -> quay lại vòng lặp
Worker: nhận dữ liệu thuần -> xử lý -> gửi progress/result/error
UI thread: nhận thông điệp hợp lệ -> cập nhật widget và trạng thái
```

### Sơ đồ vòng đời yêu cầu và hàng rào dữ liệu

Sơ đồ sau là mô hình tham chiếu tĩnh, không mô tả một lần chạy đã diễn ra. Nhánh loại bỏ thông điệp giữ cho kết quả của job cũ hoặc thế hệ dữ liệu cũ không quay lại thay đổi UI hiện hành.

```mermaid
flowchart TD
    A["UI nhận yêu cầu hợp lệ"] --> B["Gắn job_id và data_epoch"]
    B --> C["Worker xử lý dữ liệu thuần"]
    B --> D["UI trở lại vòng lặp sự kiện"]
    C --> E["Thông điệp tiến độ, kết quả hoặc lỗi"]
    E --> F{"Đúng job, epoch và vòng đời?"}
    F -->|Có| G["UI cập nhật widget và trạng thái"]
    F -->|Không| H["Bỏ thông điệp cũ"]
    G --> I{"Đã có trạng thái cuối?"}
    I -->|Chưa| D
    I -->|Rồi| J["Thoát bận, không nhận tiến độ muộn"]
    K["Yêu cầu phục hồi đã xác nhận"] --> L["Chặn ghi và dừng worker cũ"]
    L --> M["Đóng connection và chuyển thế hệ an toàn"]
    M --> N["Xác minh, tăng epoch và tải lại UI"]
    N --> D
```

Chỉ UI thread cập nhật widget theo quy ước dự án. Worker không nhận widget, không hiển thị hộp thoại và không cầm connection do UI thread tạo. Khi cần truy cập SQLite ở luồng khác, thiết kế phải có quyền sở hữu connection rõ ràng; không coi việc tắt cơ chế kiểm tra luồng là bằng chứng đã an toàn.

Không đợi công việc chưa xong bằng `future.result()` hoặc `join()` ngay trong callback UI. `Future.result()` có thể chờ; `Future.cancel()` không dừng được một callable đã chạy. Vì vậy, yêu cầu hủy tác vụ đang chạy cần giao thức hợp tác riêng. [Tài liệu Python về Future](https://docs.python.org/3.13/library/concurrent.futures.html#future-objects).

### 6.2. Tải tham chiếu và tiêu chí

Tải hư cấu W là tác vụ đọc và tổng hợp bản xem trước, không sửa dữ liệu: 30 phần việc, mỗi phần có thời lượng mô phỏng 200 ms, tổng dự kiến khoảng 6 giây. Đây là **đặc tả tải**, không phải đoạn mã ngủ đã chạy. Kết quả mong đợi là tổng hợp từ B0: tổng 6, `todo=4`, `done=2`.

Trong một đợt nghiệm thu thực tế được cho phép riêng, thiết kế đo gồm khoảng rỗi 5 giây, giai đoạn W và khoảng hồi phục 5 giây. Cần ghi hệ điều hành, phần cứng, nguồn điện, phiên bản Python/Tk/SQLite, bản build và cấu hình tải. Không suy rộng kết quả từ sáu dòng sang mọi kích thước dữ liệu.

| Chỉ số | Cách định nghĩa | Ngưỡng do bài học chọn |
|---|---|---|
| Trễ heartbeat | `max(0, thời_điểm_callback_thật - thời_điểm_hẹn)`; lịch hẹn cố định mỗi 100 ms, dùng đồng hồ đơn điệu | p95 không quá 100 ms, lớn nhất không quá 300 ms |
| Phản hồi thao tác được phép | Từ lúc ứng dụng nhận sự kiện gõ/lọc/chọn đến khi trạng thái tương ứng được phản ánh trên UI | p95 không quá 150 ms, lớn nhất không quá 300 ms |
| Phản hồi nút Hủy W | Từ lúc ứng dụng nhận Hủy đến khi hiển thị “đang hủy” | Không quá 150 ms |
| Dừng W hợp tác | Từ lúc nhận Hủy đến thông điệp kết thúc đã hủy | Không quá 1.000 ms với tải W đã định nghĩa |
| Kết thúc | Worker hết chạy, UI thoát bận, kết quả đúng hoặc lỗi rõ ràng | Không có tác vụ treo và không báo thành công giả |

Đây là ngân sách trải nghiệm riêng của bài, không phải cam kết của Tkinter hay giới hạn phổ quát. p95 dùng cách lấy phần tử ở vị trí `ceil(0,95 × n)` sau khi sắp tăng, với vị trí bắt đầu từ 1. Phải ghi số mẫu; không xóa mẫu chậm chỉ vì làm xấu kết quả. Đo đủ các sự kiện đã lên kế hoạch, không chỉ các lần UI kịp xử lý nhanh.

Ví dụ tính tay với trace **giả định**:

| Hẹn, ms | Callback, ms | Trễ, ms |
|---|---|---|
| 0 | 0 | 0 |
| 100 | 112 | 12 |
| 200 | 218 | 18 |
| 300 | 650 | 350 |
| 400 | 660 | 260 |

Dãy trễ tăng dần là `[0, 12, 18, 260, 350]`; p95 ở vị trí 5 bằng 350 ms. Trace này **không đạt ngưỡng tham chiếu**, dù trung bình chỉ 128 ms. Nó chỉ minh họa phép tính, không chứng minh ứng dụng nào bị chậm. Heartbeat còn phải đi cùng quan sát gõ, chọn và vẽ lại: callback hẹn giờ chạy được chưa chắc mọi chức năng UI đều dùng được.

### 6.3. Ma trận vòng đời worker

| Mã | Tình huống hư cấu | Hành vi phải có |
|---|---|---|
| W01 | W đang chạy; gõ tìm kiếm, đổi lọc, chọn dòng, đổi kích thước cửa sổ | UI tiếp tục phản hồi trong ngân sách; dữ liệu B0 không đổi |
| W02 | Bấm khởi động W nhiều lần khi W đang bận | Chỉ một W chạy; không tạo hàng đợi không giới hạn |
| W03 | Worker báo lỗi ở phần 12/30 | Có trạng thái thất bại, không có kết quả thành công; UI hết bận, có thể thử lại |
| W04 | Hủy W ở phần 10/30 | Có phản hồi đang hủy rồi đã hủy; không tiếp nhận kết quả thành công đến muộn |
| W05 | Yêu cầu đóng cửa sổ khi W còn chạy | Có quy tắc hủy/chờ rõ ràng, không chặn cứng UI và không để callback đụng widget đã hủy |
| W06 | Tiến độ cũ đến sau kết quả cuối | Không đưa UI từ hoàn tất về đang chạy |
| W07 | Tác vụ từ thế hệ dữ liệu cũ trả kết quả sau phục hồi | Bỏ kết quả cũ, không ghi đè dữ liệu hoặc bộ đếm mới |

Thông điệp tham chiếu có ít nhất `job_id`, `data_epoch`, `sequence`, `kind` và phần dữ liệu kết quả. Ví dụ dưới đây chỉ là dữ liệu mô tả:

```json
{
  "job_id": "W-demo-01",
  "data_epoch": 4,
  "sequence": 12,
  "kind": "progress",
  "completed_units": 12,
  "total_units": 30
}
```

UI chỉ nhận thông điệp của job và epoch hiện hành, không nhận tiến độ sau trạng thái cuối. Tăng `data_epoch` khi chuyển thế hệ dữ liệu giúp vô hiệu hóa kết quả cũ; vẫn phải dừng worker cũ trước khi chuyển nguồn lưu trữ, không chỉ bỏ phần hiển thị của nó.

Đối với W chỉ đọc, dự án có thể cho phép xem, lọc và soạn bản nháp. Trong giai đoạn chụp backup hoặc chuyển dữ liệu phục hồi, các thao tác ghi có thể tạm khóa với lý do rõ ràng, nhưng cửa sổ vẫn cần vẽ lại và nhận thao tác được phép. “Vô hiệu hóa toàn bộ UI trong sáu giây” không đáp ứng mục tiêu này. Luồng nền cũng không tự bảo đảm mọi tải CPU sẽ mượt; phải đối chiếu tải thực tế với tiêu chí thay vì suy luận từ việc đã dùng thread.

## 7. Sao lưu: định nghĩa bản chụp và mốc thành công

### 7.1. Sao lưu cái gì?

Bản sao lưu tham chiếu K0 gồm toàn bộ dữ liệu công việc đã commit của B0, metadata nhận diện ứng dụng, phiên bản lược đồ và thông tin cần để khôi phục định danh. Nó không gồm bản nháp chưa lưu, vị trí cửa sổ, bộ lọc đang chọn, log hay tài khoản bên ngoài.

K0 phải chứa đủ tiêu đề, ghi chú Unicode, trạng thái, ngày hạn, thời điểm tạo/cập nhật/hoàn thành và revision. Chỉ xuất danh sách tiêu đề ra CSV không đáp ứng hợp đồng sao lưu này.

Trong ca tham chiếu, ứng dụng tạm chặn yêu cầu ghi mới, giải quyết giao dịch đang chạy rồi mới chụp dữ liệu. Mốc sao lưu được xác định là trạng thái đã commit sau khi hàng rào ghi này có hiệu lực. Nhờ đó K0 có đáp án duy nhất là B0. Nếu sản phẩm chọn cho ghi đồng thời, cần quy định mốc snapshot khác và ca đối chiếu khác, không tùy ý chấp nhận dữ liệu pha trộn.

Python có `Connection.backup(target)` để sao chép nội dung SQLite sang connection đích; SQLite Online Backup API được thiết kế cho bản chụp nhất quán. Đích backup không được là nguồn đang dùng. [Python sqlite3 backup](https://docs.python.org/3.13/library/sqlite3.html#sqlite3.Connection.backup), [SQLite Online Backup API](https://www.sqlite.org/backup.html).

Với WAL, tệp `-wal` có thể chứa thay đổi đã commit và là một phần trạng thái bền vững. Tách tệp cơ sở dữ liệu khỏi WAL có thể làm mất giao dịch hoặc hỏng dữ liệu; không lấy việc sao chép riêng tệp `.db` đang mở làm quy trình sao lưu. [Tài liệu SQLite về WAL](https://www.sqlite.org/wal.html#the_wal_file).

### 7.2. Luồng tham chiếu, không phải lệnh thực thi

```text
IDLE
  -> nhận yêu cầu và đích mới, xác nhận phạm vi
  -> khóa yêu cầu ghi mới, chờ giao dịch hiện tại kết thúc
  -> tạo bản chụp tại vùng tạm do ứng dụng sở hữu
  -> kiểm tra bản chụp và metadata
  -> hoàn tất tài nguyên, công bố bộ backup hoàn chỉnh
  -> báo thành công và mở lại thao tác ghi

Lỗi/hủy trước công bố
  -> không công bố backup là hợp lệ
  -> giữ nguyên nguồn và mọi backup hợp lệ trước đó
  -> kết thúc bận, thông báo lỗi/hủy rõ ràng
```

Đích phải tách biệt nguồn và có chính sách không ghi đè âm thầm bản sao trước. Một tệp tạm có kích thước khác 0 chưa phải backup thành công. Nếu bộ backup gồm dữ liệu và manifest, chỉ nhận là hoàn chỉnh sau khi cả hai khớp nhau và có dấu hoàn tất; không để người dùng chọn một manifest cũ trỏ vào dữ liệu mới dở dang.

Manifest minh họa, không phải tệp đã được tạo:

```json
{
  "application": "fictional.mocviec",
  "schema_version": 1,
  "backup_id": "K0-demo",
  "snapshot": "B0",
  "task_count": 6,
  "todo_count": 4,
  "done_count": 2,
  "payload_sha256": "<giá trị sẽ được tính từ payload hoàn chỉnh>",
  "complete": true
}
```

Giá trị trong dấu `<...>` là chỗ trống có chủ ý, **không phải checksum hợp lệ**. Checksum phát hiện lệch nội dung so với manifest, không tự chứng minh nguồn gốc đáng tin hay mã hóa dữ liệu. Bài chỉ xét backup từ ứng dụng và dữ liệu hư cấu thuộc quyền sở hữu của người học.

| Mã | Tình huống | Điều kiện chấp nhận |
|---|---|---|
| B01 | Sao lưu B0 không có lỗi | K0 hoàn chỉnh, mô tả đủ 6 bản ghi và mọi trường; nguồn vẫn B0 |
| B02 | Hủy chọn nơi lưu | Không bắt đầu tác vụ, không tạo backup được công bố |
| B03 | Đích thiếu quyền ghi hoặc hết dung lượng trước hoàn tất | Báo lỗi; nguồn và backup cũ còn nguyên; không có thông báo thành công |
| B04 | Hủy giữa lúc chụp | Không có K0 hợp lệ mới; trạng thái UI trở về dùng được |
| B05 | Đích trùng nguồn hoặc trùng backup trước | Từ chối trường hợp trùng nguồn; không ghi đè backup trước khi có quyết định rõ ràng |
| B06 | Có bản nháp chưa lưu | Giải thích bản nháp không nằm trong backup; không tự lưu bản nháp |
| B07 | Thao tác ghi đến trong lúc chụp theo hợp đồng này | Bị chặn có giải thích; snapshot không lẫn một phần thay đổi |

Các lỗi B03 và B04 là điều kiện mô phỏng trong kế hoạch, không phải chỉ dẫn làm đầy ổ đĩa hay cắt tiến trình thật. Khả năng chịu mất điện còn đòi hỏi thiết kế độ bền tệp và cơ chế phục hồi riêng; thông báo backup thành công trên UI không đủ để tự suy ra bảo đảm đó.

## 8. Phục hồi: thay thế có kiểm tra và có đường quay lui

### 8.1. Không nhầm phục hồi với trộn dữ liệu

Hợp đồng ở đây là **phục hồi toàn bộ dữ liệu về snapshot**, không nhập thêm hay trộn theo ID. Các thay đổi sau K0 sẽ không có trong tập dữ liệu được phục hồi. Giao diện phải mô tả rõ điều này trước bước chuyển đổi; Hủy ở bước xác nhận không làm thay đổi dữ liệu hiện hành.

Tệp có phần mở rộng `.db` hoặc header SQLite đúng chưa đủ để được phục hồi. Trước chuyển đổi, cần xác nhận:

- Tồn tại payload hoàn chỉnh, manifest và checksum khớp nếu định dạng yêu cầu.
- Mã ứng dụng đúng `fictional.mocviec`; chỉ hỗ trợ lược đồ 1 trong bài này. Lược đồ 99 bị từ chối, không tự hạ phiên bản.
- Đúng cấu trúc và kiểu dữ liệu mong đợi; ID không trùng; các trường và quan hệ trạng thái thỏa hợp đồng mục 1.
- Kết quả kiểm tra cấu trúc dữ liệu đạt; bản ghi và số đếm khớp nội dung dự kiến, không chỉ khớp tên tệp.
- Có thể chuẩn bị một thế hệ dữ liệu độc lập và giữ điểm quay lui của dữ liệu hiện hành trước khi thay thế.

SQLite phân biệt kiểm tra cấu trúc với kiểm tra khóa ngoại: `integrity_check` không phát hiện lỗi khóa ngoại; cần `foreign_key_check` nếu lược đồ có quan hệ khóa ngoại. `quick_check` bỏ qua một số kiểm tra so với `integrity_check`. Không dùng một chữ `ok` để thay cho mọi tầng xác minh. [Tài liệu SQLite về integrity_check](https://www.sqlite.org/pragma.html#pragma_integrity_check), [foreign_key_check](https://www.sqlite.org/pragma.html#pragma_foreign_key_check).

B0 không có bảng quan hệ phụ. Nếu phiên bản thực tế bổ sung nhãn hoặc bảng con, cần mở rộng fixture và tiêu chí khóa ngoại. Công việc có `status=done` nhưng `completed_at=null` vẫn phải bị từ chối theo nghiệp vụ, dù cấu trúc SQLite không báo hỏng.

### 8.2. Tách kiểm tra, chuẩn bị và chuyển đổi

Một thiết kế tham chiếu là giữ mỗi thế hệ dữ liệu trong vùng riêng, với một con trỏ xác định thế hệ đang hoạt động. Đây là mô hình để lập luận về an toàn, không phải yêu cầu viết hệ thống quản lý tệp trong bài.

```text
ĐANG DÙNG G1
  -> kiểm tra K0 ở vùng biệt lập, chưa sửa G1
  -> chuẩn bị G2 từ K0, kiểm tra G2
  -> xác nhận phục hồi và xử lý bản nháp chưa lưu
  -> chặn ghi; dừng worker; hoàn tất giao dịch; đóng mọi connection G1
  -> giữ G1 làm điểm quay lui; chuyển con trỏ sang G2
  -> mở lại G2, kiểm tra đọc và dữ liệu nghiệp vụ
  -> tăng data_epoch, xóa cache cũ, tải lại UI
  -> chỉ lúc này mới báo phục hồi thành công
```

Trong giai đoạn kiểm tra dài, UI vẫn cần phản hồi. Nếu người dùng có thể sửa dữ liệu khi chuẩn bị G2, điểm quay lui G1 phải phản ánh trạng thái **tại hàng rào chuyển đổi**, không chỉ trạng thái cũ lúc vừa mở hộp thoại.

Các yêu cầu an toàn ở ranh giới chuyển đổi:

1. Worker cũ không còn khả năng ghi vào dữ liệu đang chuyển; thông điệp cũ bị vô hiệu hóa theo epoch.
2. Không đổi tệp dữ liệu ngay bên dưới một connection còn mở. Tất cả connection, kể cả connection của worker, phải được giải quyết theo vòng đời.
3. Không trộn sidecar WAL của G1 với G2, không xóa WAL thủ công để “hết lỗi khóa”. Giữ nguyên thế hệ cũ cho đến khi xác minh xong.
4. Nếu lỗi trước chuyển con trỏ, tiếp tục dùng G1. Nếu lỗi sau chuyển nhưng trước mở lại thành công, khôi phục con trỏ và mở lại G1; không tuyên bố thành công với G2 chưa xác minh.
5. Nếu không xác định được thế hệ an toàn sau lỗi, dừng thao tác ghi và báo cần phục hồi, không tự tạo một cơ sở dữ liệu rỗng để che lỗi.
6. Đổi con trỏ nguyên tử không làm toàn bộ luồng phục hồi tự động nguyên tử hoặc bền trước mất điện. Cần trạng thái chuyển đổi đủ để lần mở kế tiếp chọn thế hệ đã xác minh; mức bảo đảm phải được nghiệm thu riêng.

Bộ lọc và lựa chọn dòng của UI được đặt về `all`, từ khóa rỗng, chưa chọn dòng sau phục hồi thành công. Đây là quyết định của bài để không hiển thị “không có dữ liệu” chỉ vì giữ một từ khóa không còn khớp. Bản nháp chưa lưu không bị tự ý nhập vào snapshot mới.

### 8.3. Chuỗi B0 → K0 → B1 → phục hồi K0

Đây là **một chuỗi ca có phụ thuộc**, khác các ca độc lập trước đó:

| Mốc | Hành động theo đặc tả | Trạng thái tham chiếu |
|---|---|---|
| S0 | Chọn B0 làm xuất phát | 6 dòng, todo 4, done 2 |
| S1 | Sao lưu B0 thành K0 | K0 biểu diễn B0; nguồn vẫn B0 |
| S2 | Thêm T007 theo A01 tại C | 7 dòng, todo 5, done 2 |
| S3 | Sửa T003 theo E01 tại E | 7 dòng, todo 5, done 2; T003 có tiêu đề ASGI |
| S4 | Hoàn thành T005 theo D01 tại D | B1: 7 dòng, todo 4, done 3 |
| S5 | Chuẩn bị điểm quay lui từ B1, phục hồi toàn bộ K0 | Trạng thái nghiệp vụ phải bằng B0 |

Các dấu phân biệt bắt buộc ở S5:

- T007 không còn; nếu vẫn còn thì có thể ứng dụng đã trộn chứ chưa phục hồi toàn bộ.
- T003 trở lại `Đọc tài liệu Python`, ghi chú `API chỉ nằm trong ghi chú.`, hạn `2025-01-17`, `revision=1`, `updated_at=created_at`.
- T005 trở lại `todo`, `completed_at=null`, `revision=1`, `updated_at=created_at`.
- T002 và T004 giữ nguyên metadata hoàn thành của B0.
- Tổng 6, `todo=4`, `done=2`; lọc `python` trả T003; lọc `done` trả T002 và T004.
- Định danh dữ liệu và phiên bản lược đồ đúng; nguồn K0 không bị thay đổi bởi quá trình phục hồi.

B1 trước phục hồi có các công việc `todo` là T001, T003, T006, T007 và `done` là T002, T004, T005. Từ khóa `python` trên B1 chỉ trả T007. Các dấu phân biệt này giúp nhận ra ứng dụng còn đang hiển thị cache B1 sau khi nguồn đã đổi.

Không chỉ so số lượng 6 với 6. Phải đối chiếu toàn bộ các trường nghiệp vụ của từng ID. Một bản phục hồi có sáu dòng nhưng sai tiêu đề hoặc thiếu ghi chú vẫn không đạt. Không yêu cầu tệp SQLite có byte giống hệt trước đây nếu cách lưu vật lý thay đổi; yêu cầu là dữ liệu và metadata nằm trong phạm vi backup bằng nhau.

Sau phục hồi, đặc tả còn cần một ca tạo mới: ID được cấp phải không va chạm bất kỳ ID đang tồn tại nào, tạo rồi đọc lại được. Không bắt buộc phải lớn hơn mọi ID từng tồn tại **sau mốc snapshot**, vì snapshot có thể quay cả trạng thái cấp ID về trước. T007 trong chuỗi sau phục hồi không được hiểu nhầm là bằng chứng T007 cũ còn sống.

### 8.4. Các trường hợp phục hồi phải chặn hoặc quay lui

| Mã | Fixture hoặc lỗi mô phỏng | Kết quả tham chiếu |
|---|---|---|
| R01 | Hủy chọn backup hoặc Hủy xác nhận | Dữ liệu hiện hành và bản nháp không đổi |
| R02 | Payload thiếu, tệp rỗng 0 byte, hoặc bộ backup chưa hoàn tất | Từ chối trước chuyển đổi; không tạo nhầm DB rỗng |
| R03 | Checksum không khớp | Từ chối; giữ nguyên hiện trạng và backup nguồn |
| R04 | SQLite hỏng hoặc cấu trúc thiếu trường bắt buộc | Từ chối; không báo phục hồi một phần |
| R05 | Backup của ứng dụng khác hoặc schema_version=99 | Từ chối với lý do tương thích; không tự migration |
| R06 | Dữ liệu vi phạm nghiệp vụ, ví dụ done nhưng thiếu completed_at | Từ chối dù kiểm tra cấu trúc không báo lỗi |
| R07 | Không đủ chỗ cho G2 hoặc không giữ được điểm quay lui G1 | Không chuyển con trỏ; hiện trạng vẫn dùng được |
| R08 | Worker chưa dừng hoặc connection chưa được giải phóng | Chưa chuyển dữ liệu; UI hiển thị đang chờ/hủy theo chính sách, không treo cứng |
| R09 | Lỗi sau chuyển con trỏ, trước xác minh mở lại G2 | Quay về G1 đã giữ; không báo thành công; nếu quay lui lỗi thì khóa ghi và báo rõ |
| R10 | Thông điệp từ job cũ đến sau phục hồi | Không đổi dữ liệu, cache hoặc bộ đếm của snapshot mới |
| R11 | Backup đúng ứng dụng, đúng lược đồ nhưng có 0 công việc | Cho xem trước dữ liệu rỗng và yêu cầu xác nhận; không nhầm với tệp 0 byte bị hỏng |

Các fixture lỗi ở đây là nhãn tình huống tĩnh, không kèm tệp thật. Không cần phá tệp backup, giết tiến trình hay gây hết dung lượng trên máy người dùng để đọc và giải bài. Phục hồi lên dữ liệu thật là hành động có thể mất thay đổi, nằm ngoài phạm vi này.

## 9. Bằng chứng và quyết định nghiệm thu

### 9.1. Bằng chứng nào trả lời câu hỏi nào?

| Tầng | Câu hỏi | Dạng bằng chứng cần có ở đợt nghiệm thu thật |
|---|---|---|
| Nghiệp vụ | Quy tắc đổi trạng thái và lọc có đúng? | Đối chiếu đầu vào với ID, trường và revision mong đợi |
| Lưu trữ | Dữ liệu đã commit và còn sau mở lại? | Bản đọc độc lập qua lớp lưu trữ, không chỉ cache UI |
| Giao diện | Người dùng thao tác đúng đối tượng và thấy lỗi rõ ràng? | Dấu vết thao tác hoặc hình ảnh theo mã ca |
| Tác vụ nền | Có chặn UI, nhận kết quả cũ hoặc treo khi hủy? | Trace thời gian, job_id, epoch và trạng thái cuối |
| Sao lưu phục hồi | Có quay lại đúng snapshot, xử lý lỗi an toàn? | So sánh B0/B1/sau phục hồi, kiểm tra backup và điểm quay lui |

Kiểm thử lớp nghiệp vụ không thay cho thao tác người dùng; ảnh màn hình đúng cũng không chứng minh ghi bền vững. Bài này chỉ cung cấp thiết kế của các bằng chứng, không tạo chúng. Những thao tác mở lại, truy cập DB hay phục hồi được nêu trong bảng là yêu cầu cho một lần nghiệm thu được cấp phép riêng sau này.

Mẫu bản ghi chưa thực thi:

```text
case_id: R09
specification: Lỗi sau chuyển con trỏ, trước xác minh mở lại
baseline: B1
expected: Quay về B1 nguyên vẹn; không báo phục hồi thành công
build: chưa xác định
environment: chưa xác định
observed: chưa có
execution_status: NOT_RUN
evidence: chưa có
release_effect: bắt buộc có bằng chứng trước khi phát hành
```

Không điền “observed giống expected” chỉ từ việc đọc thiết kế. Có thể kết luận **đặc tả đã có đáp án** trong khi ứng dụng vẫn chưa được nghiệm thu.

### 9.2. Phân loại kết quả và mức lỗi

Trạng thái của từng ca:

- `PASS`: đã thực thi đúng tiền điều kiện, quan sát khớp đáp án và có bằng chứng.
- `FAIL`: đã thực thi, có sai khác được ghi cụ thể.
- `BLOCKED`: chưa thể thực thi vì thiếu build, môi trường hoặc tiền điều kiện; ghi nguyên nhân.
- `NOT_RUN`: chưa thực thi. Đây là trạng thái của các ca trong tài liệu này.

Mức độ ảnh hưởng tham chiếu:

| Mức | Ví dụ trong dự án | Cách xử lý |
|---|---|---|
| Chặn phát hành do dữ liệu | Phục hồi xóa nhầm nguồn, báo thành công khi backup thiếu, mất thay đổi sau sửa | Chặn phát hành; cần sửa và có bằng chứng lại |
| Chặn phát hành do chức năng cốt lõi | Thêm trùng do gửi lặp, lọc sai, hoàn thành nhầm ID, UI treo quá ngân sách | Chặn phát hành chức năng liên quan |
| Lỗi trình bày nhỏ | Câu chữ chưa gọn nhưng không làm hiểu sai trạng thái hay phạm vi thao tác | Ghi rõ ảnh hưởng và quyết định xử lý |

Điều kiện phát hành tham chiếu: mọi ca bắt buộc A/E/D/F/W/B/R phù hợp với hợp đồng đều có bằng chứng đạt, không còn lỗi chặn, chuỗi S0–S5 đã chứng minh phục hồi và đường quay lui đã được xác minh. Một chức năng chưa hỗ trợ phải được quyết định lại ở yêu cầu, không âm thầm đổi ca bắt buộc thành “không áp dụng”. Không lấy tỷ lệ phần trăm cao để bù cho một ca mất dữ liệu.

## 10. Sản phẩm mẫu: hồ sơ nghiệm thu tham chiếu Mộc Việc

**Bối cảnh và đầu vào:** nhóm phát triển ứng dụng hư cấu một người dùng cần bàn giao bộ tiêu chí cho thêm, sửa, hoàn thành, lọc, worker và phục hồi. Hồ sơ dùng đúng B0, C/E/D/D2, tải W và chuỗi S0–S5 của bài; phiên bản lược đồ là 1. Đầu ra dưới đây là **bộ Acceptance Criteria Given–When–Then hoàn chỉnh cho một hành trình**, không phải mã ứng dụng, log thực thi hay tệp backup.

Quy ước của hồ sơ: mã `MC` chỉ định thứ tự của hành trình; mỗi dòng tiếp tục trạng thái dòng trước. Ngoại lệ MC-X là nhánh độc lập bắt đầu lại từ B1. Tất cả trường `observed` là “chưa có”, `evidence` là “chưa có” và `execution_status=NOT_RUN`.

| Mã | Given: tiền điều kiện | When: hành động giả định | Then: đầu ra phải có |
|---|---|---|---|
| MC-01 | B0, chưa có worker; lọc all/rỗng | Yêu cầu tải W đọc bản xem trước | Kết quả tham chiếu 6/4/2, B0 không đổi; UI tiếp tục nhận thao tác được phép trong ngân sách mục 6.2; worker kết thúc, UI hết bận |
| MC-02 | B0 sau MC-01, không bản nháp chưa lưu | Yêu cầu sao lưu theo B01 | K0 biểu diễn mọi trường của B0, manifest đúng ứng dụng/lược đồ và bộ backup hoàn chỉnh; B0 không đổi; chỉ báo thành công sau công bố |
| MC-03 | B0 và K0 được chọn làm mốc tham chiếu | Thêm A01 tại C | Đúng một T007: Ôn Python, ghi chú Bài tập giả lập., hạn 2025-01-20, todo, revision 1, created_at=updated_at=C, completed_at=null; tổng/todo/done là 7/5/2 |
| MC-04 | Trạng thái sau MC-03 | Sửa T003 theo E01 tại E | T003 có tiêu đề Đọc tài liệu ASGI, ghi chú Đọc mục máy chủ., hạn null, revision 2, updated_at=E; created_at và trạng thái giữ nguyên; số đếm 7/5/2 |
| MC-05 | Trạng thái sau MC-04; lọc todo/rỗng | Hoàn thành T005 tại D rồi lặp tại D2 | B1 có 7/4/3; T005 done, revision 2, completed_at=updated_at=D cả sau lần lặp; danh sách todo là T001, T003, T006, T007 |
| MC-06 | B1 sau MC-05 | Đặt all/python, rồi todo/gửi, rồi done/gửi | Ba danh sách lần lượt là [T007], rỗng, [T005]; đang thấy lần lượt 1, 0, 1; số đếm toàn bộ vẫn 7/4/3 |
| MC-07 | B1; chọn K0 hợp lệ và xác nhận thay thế | Phục hồi theo S5, giữ B1 làm điểm quay lui | Dữ liệu nghiệp vụ bằng B0 theo từng ID và mọi trường; không còn T007; số đếm 6/4/2; UI all/rỗng/chưa chọn dòng; worker cũ không còn ghi, epoch mới loại kết quả cũ |
| MC-X | Nhánh riêng: B1 và K0 hợp lệ, đã giữ G1=B1 | Giả định lỗi R09 sau chuyển sang G2 nhưng trước xác minh mở lại | Quay lại G1=B1 nguyên vẹn, số đếm 7/4/3; không báo phục hồi thành công; nếu không xác định được thế hệ an toàn thì khóa ghi và báo rõ |

**Đối chiếu cuối hành trình:** MC-07 phải thỏa toàn bộ dấu phân biệt ở mục 8.3, không chỉ đếm 6 dòng. T001/T006 và metadata hoàn thành của T002/T004 vẫn khớp B0; T003 và T005 trở lại đúng giá trị B0. K0 không đổi bởi phục hồi. Hồ sơ chỉ được đánh giá là “đủ điều kiện đối chiếu”; nó không cho phép ghi ứng dụng đã đạt nghiệm thu.

**Phân tích lựa chọn thiết kế:**

1. **Một chuỗi có mốc rõ ràng:** đặt W trước khi tạo T007 để kết quả 6/4/2 của tải W không bị trộn với B1 có 7/4/3. Các ca A/E/D độc lập khác vẫn bắt đầu lại từ B0 như quy định.
2. **Đối chiếu ID, revision và dấu thời gian:** nhãn done hoặc số đếm đúng có thể che lỗi sửa nhầm đối tượng và hoàn thành lặp. MC-04/05 giữ các bất biến để nhận ra hai nhóm lỗi đó.
3. **Tách mốc thành công lưu trữ khỏi thông báo UI:** MC-02 và MC-07 đòi hỏi công bố/xác minh xong trước thông báo. UI hết bận không tự chứng minh backup đầy đủ hay snapshot đã được mở đúng.
4. **Có đầu ra ngoại lệ không mất dữ liệu:** MC-X giữ B1 tại hàng rào chuyển đổi, thay vì cố tiếp tục dùng G2 chưa xác minh. Bỏ thông điệp cũ theo epoch là lớp bảo vệ UI bổ sung, không thay việc dừng worker và đóng connection.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Báo “6 dòng sau phục hồi nên đạt” dù T003 còn ASGI | Chỉ kiểm đếm nên bỏ sót cache B1 hoặc dữ liệu phục hồi sai trường | Sai: so số lượng. Đúng: so mọi trường theo ID với B0 và các dấu phân biệt S5, gồm revision và completed_at |
| Dùng số thứ tự dòng để hoàn thành, bấm lặp làm xong cả dòng kế tiếp | Lọc todo làm dòng trước biến mất; vị trí hiển thị không phải định danh | Giữ ID của yêu cầu đang chờ, ngăn gửi lặp đang xử lý và xác nhận lại đối tượng; D04 không được tác động dòng kế tiếp |
| Hoàn thành lần hai đổi completed_at thành D2 | Triển khai lệnh đảo/ghi lại trạng thái thay vì lệnh đặt done lũy đẳng | Áp dụng D02: nếu đã done thì không đổi revision, updated_at và completed_at; chỉ lần chuyển đầu được tăng revision |
| Có thread nhưng UI vẫn đứng hoặc hủy không tác dụng | Callback UI chờ join/result; hoặc coi cancel là buộc dừng tác vụ đang chạy | Không chờ công việc chưa xong trong callback; dùng thông điệp và hủy hợp tác, đối chiếu riêng phản hồi Hủy và thời gian dừng W ở mục 6.2 |
| Nhận kết quả tổng 7 của worker cũ sau phục hồi B0 | Chỉ xét kết quả hợp lệ về dữ liệu mà không xét job/epoch/vòng đời | Lọc thông điệp theo job_id, data_epoch và trạng thái cuối; dừng worker trước chuyển dữ liệu; dùng W07/R10 làm tiêu chí đối chiếu |
| Coi sao chép riêng tệp .db đang mở hoặc có checksum là đủ | Bỏ qua trạng thái WAL, bộ backup chưa hoàn tất, hoặc bất biến nghiệp vụ | Đặc tả snapshot nhất quán, manifest khớp và kiểm tra nhiều tầng; từ chối R03/R06 trước chuyển đổi, không thay checksum cho kiểm tra nghiệp vụ |
| Đánh dấu PASS từ bảng expected hay trace giả định | Nhầm đáp án thiết kế với quan sát thực tế nên quyết định phát hành sai | Giữ execution_status=NOT_RUN, observed/evidence chưa có; chỉ một đợt nghiệm thu được cho phép riêng mới cung cấp quan sát để phân loại PASS/FAIL |

## Bài thực hành

Chỉ tạo câu trả lời bằng văn bản từ fixture đã cho. Không chạy app, UI, worker, DB, kiểm thử hay sao lưu/phục hồi thật. Bốn bài độc lập, không lấy trạng thái cuối bài trước làm đầu vào bài sau.

1. **Cơ bản, sửa bản ghi đã hoàn thành.** Đầu vào B0; áp dụng E05 tại E cho T002, chỉ đổi tiêu đề thành `Kiểm tra API v2`, rồi đặt lọc done với từ khóa `API`. Lập một dòng trạng thái T002 đủ 9 trường của mục 1.1, danh sách ID phải hiện, số đang thấy/tổng và hai số đếm trạng thái. Nêu những trường không được đổi.
2. **Biên nhập liệu và thất bại ghi.** Ba ca riêng đều bắt đầu B0, ghi chú rỗng, hạn null và thời điểm tạo tham chiếu C: (a) tiêu đề đúng 120 chữ a; (b) tiêu đề 121 chữ a; (c) tiêu đề `Việc mẫu` hợp lệ nhưng lỗi ghi trước commit. Lập bảng chấp nhận/từ chối, trạng thái dữ liệu, số đếm và cách xử lý bản nháp cho mỗi ca; nêu metadata của bản ghi mới nếu có.
3. **Độ đáp ứng và thông điệp muộn.** Trace trễ heartbeat giả định có 10 mẫu, đơn vị ms: `[0, 5, 8, 12, 15, 18, 20, 35, 90, 250]`. Tính p95, max và kết luận theo hai ngưỡng heartbeat ở mục 6.2. Độc lập với phép tính, giả sử job hiện hành W-demo-02, epoch 5, đang chạy, sequence cuối đã nhận 28. Bốn thông điệp đến theo thứ tự: M1 result của W-demo-01/epoch 4/sequence 30; M2 progress của W-demo-02/epoch 5/sequence 29; M3 result của W-demo-02/epoch 5/sequence 30 với tổng 6, todo 4, done 2; M4 progress của W-demo-02/epoch 5/sequence 31. Lập quyết định nhận/bỏ từng thông điệp và trạng thái UI cuối.
4. **Tổng hợp quyết định phục hồi.** Cho hiện trạng B1 đúng mục 8.3 và G1 phản ánh B1 tại hàng rào chuyển đổi. Ba nhánh độc lập: K0 bị checksum không khớp (R03); K0 hợp lệ nhưng lỗi sau chuyển con trỏ trước xác minh G2, quay lui G1 thành công (R09); snapshot đúng ứng dụng/lược đồ và mọi kiểm tra nhưng có 0 công việc (R11), người dùng chọn Hủy xác nhận. Viết mỗi nhánh một tiêu chí Given–When–Then nêu thế hệ hoạt động và số đếm cuối. Hoàn thiện bản ghi chưa thực thi cho R09 với baseline, expected, observed, execution_status và evidence; không điền dữ kiện thực thi không có trong đề.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. T002 có `id=T002`, `title=Kiểm tra API v2`, `notes=Đã đọc phản hồi mẫu.`, `status=done`, `due_date=2025-01-16`, `created_at=2025-01-10T01:00:00Z`, `updated_at=E`, `completed_at=2025-01-10T01:05:00Z`, `revision=3`. Hiện [T002], đang thấy/tổng 1/6, todo 4, done 2. Sửa tiêu đề không mở lại công việc; ID, ngày tạo, thời điểm hoàn thành, ghi chú và hạn giữ nguyên vì E05 chỉ đổi tiêu đề.
2. (a) Chấp nhận đúng một T007, title là 120 chữ a, notes rỗng, due_date=null, todo, revision 1, created_at=updated_at=C, completed_at=null; B0 còn nguyên, tổng/todo/done 7/5/2. (b) Từ chối nhập liệu, không cắt cụt rồi lưu; không có T007, dữ liệu 6/4/2 và giữ bản nháp để sửa. (c) Từ chối lưu do lỗi trước commit; B0 và 6/4/2 giữ nguyên, không có bản ghi mới, bản nháp Việc mẫu còn để thử lại. Đây là ba ca độc lập: không cộng dồn bản ghi hợp lệ ở (a) sang (b)/(c).
3. Vị trí p95 là `ceil(0,95 × 10)=10`, giá trị 250 ms; max cũng 250 ms. p95 vượt 100 ms nên trace không đạt, dù max không vượt 300 ms. M1 bỏ vì sai job/epoch; M2 nhận tiến độ; M3 nhận kết quả cuối 6/4/2 và thoát bận; M4 bỏ vì đã có trạng thái cuối, dù sequence cao hơn. Trace và thông điệp đều là dữ kiện giả định, không tạo bằng chứng ứng dụng chạy nhanh hay chậm.
4. R03: Given B1/G1 và checksum sai, When kiểm tra K0, Then từ chối trước chuyển con trỏ, vẫn G1=B1 với 7/4/3, không báo phục hồi thành công. R09: Given B1/G1 đã giữ, When lỗi sau chuyển G2 trước xác minh và quay lui thành công, Then mở lại G1=B1 với 7/4/3; không dùng G2 chưa xác minh. R11: Given snapshot rỗng hợp lệ và B1 hiện hành, When xem trước rồi Hủy xác nhận, Then không chuyển, B1 vẫn 7/4/3; rỗng hợp lệ không buộc phải phục hồi. Bản ghi R09: baseline=B1; expected=quay về B1 nguyên vẹn, không báo thành công; observed=chưa có; execution_status=NOT_RUN; evidence=chưa có. Expected đủ rõ để đối chiếu nhưng không biến thành kết quả quan sát.

</details>

## Câu hỏi tự kiểm tra

Các câu hỏi sau chỉ yêu cầu phân tích dữ liệu trên giấy hoặc trong tài liệu, không yêu cầu chạy chương trình.

### Đề bài

1. Từ B0, tạo T007 theo A01 rồi hoàn thành T005 theo D01, không sửa T003. Bộ lọc `todo` với từ khóa `python` phải thấy gì? Bộ đếm tổng/todo/done là bao nhiêu?
2. Một báo cáo ghi: “Sau phục hồi K0 có 6 dòng nên PASS”, nhưng T003 vẫn có tiêu đề `Đọc tài liệu ASGI`. Báo cáo thiếu tiêu chí nào?
3. Worker cũ gửi kết quả tổng 7 sau khi phục hồi K0. UI hiển thị 7 dù truy vấn mới cho 6. Cần đối chiếu nhóm ca nào và bất biến gì?
4. Trên B0, từ khóa `API` trả T002 và T003. Vì sao đó là lỗi trong hợp đồng này, dù người dùng có thể thấy cách tìm này hữu ích?
5. Sau D01, gửi lệnh hoàn thành lần nữa tại D2 làm T005 tăng revision từ 2 lên 3. Dữ liệu hiển thị vẫn `done`. Có chấp nhận không?
6. Một backup có payload đầy đủ, checksum khớp và 0 bản ghi. Nó có nhất thiết là tệp hỏng không? Trước khi phục hồi cần điều gì?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Thấy `[T003, T007]`; tổng 7, `todo=4`, `done=3`. T005 chuyển nhóm nhưng tổng số không đổi. Đây là chuỗi riêng, không kế thừa E01.
2. Thiếu đối chiếu toàn bộ trường theo ID và dấu phân biệt snapshot. Số lượng đúng không làm tiêu đề sai trở thành hợp lệ; trạng thái phục hồi không bằng B0.
3. Đối chiếu W07 và R10, cùng quy tắc `job_id/data_epoch`. Kết quả từ thế hệ cũ không được thay trạng thái của thế hệ mới. Cũng cần bảo đảm worker cũ đã dừng trước chuyển đổi, không chỉ bỏ thông điệp UI.
4. T003 chỉ có API trong ghi chú; hợp đồng chỉ tìm tiêu đề. Muốn mở rộng phạm vi tìm kiếm phải đổi yêu cầu và đáp án trước, không hợp thức hóa kết quả sau.
5. Không. D02 yêu cầu lệnh lặp không đổi revision, updated_at hoặc completed_at. Đúng nhãn hiển thị chưa đủ để đạt.
6. Không nhất thiết. R11 là snapshot rỗng hợp lệ nếu đúng định dạng, ứng dụng, lược đồ và các kiểm tra còn lại. Cần xem trước rõ sẽ thay thế dữ liệu bằng tập rỗng và xác nhận có chủ ý; không nhầm với payload 0 byte của R02.

</details>

## Checklist nghiệm thu

Checklist này rà soát **hồ sơ đặc tả trước khi bàn giao**, không phải tuyên bố app đã chạy đạt. Việc cho phép phát hành ứng dụng vẫn cần bằng chứng thật theo mục 9.

- [ ] Mỗi ca có baseline B0 hoặc mốc phụ thuộc ghi rõ; không cộng dồn các ca độc lập.
- [ ] Thêm hợp lệ có ID duy nhất, title chuẩn hóa, revision 1 và số đếm đúng; ca sai không tạo bản ghi.
- [ ] Sửa theo ID bảo toàn created_at/status/completed_at và phân biệt thay đổi thật với lưu không đổi.
- [ ] Hoàn thành lần đầu và lặp có đáp án metadata riêng; không vô tình hoàn thành dòng kế tiếp.
- [ ] Ma trận lọc ghi AND, chỉ tìm tiêu đề, quy tắc NFC/casefold/giữ dấu và thứ tự ID; có kết quả rỗng.
- [ ] Hồ sơ W định nghĩa tải, đơn vị, p95/max, số mẫu và các mốc Hủy; không dùng “có thread” thay bằng chứng đáp ứng.
- [ ] Có tiêu chí loại thông điệp sai job/epoch và tiến độ sau trạng thái cuối; ghi rõ dừng worker khi chuyển dữ liệu.
- [ ] K0 có phạm vi snapshot, hàng rào ghi, manifest/bộ backup hoàn chỉnh và mốc công bố; không bao gồm bản nháp chưa lưu.
- [ ] Phục hồi có kiểm tra tương thích, cấu trúc/nghiệp vụ, xác nhận thay thế, đóng connection, điểm quay lui và xử lý lỗi R09.
- [ ] S5 so mọi trường theo ID với B0; nhận ra T007 còn sót, T003 sai tiêu đề hoặc cache B1, không chỉ so số lượng.
- [ ] Mọi kết quả trong tài liệu là expected giả định; observed/evidence chưa có và execution_status=NOT_RUN khi chưa chạy.
- [ ] Quyết định phát hành nêu bằng chứng còn thiếu và lỗi chặn; không dùng tỷ lệ ca đạt để bỏ qua nguy cơ mất dữ liệu.

## Kết luận

Nghiệm thu desktop phải nối được ba điều: **người dùng thấy đúng, dữ liệu lưu đúng và thao tác thất bại vẫn an toàn**. Với tác vụ nền, cần thêm tiêu chí về độ đáp ứng và vòng đời kết quả. Với backup, cần chứng minh cả chiều tạo bản chụp lẫn chiều phục hồi đúng snapshot và quay lui khi lỗi.

Đầu ra của bài là fixture, hợp đồng hành vi, ma trận ca và quy tắc quyết định. Chúng giúp một đợt nghiệm thu sau này có câu hỏi rõ và đáp án không tùy hứng; chúng không thay thế bằng chứng chạy ứng dụng thực tế.

## Tài liệu tham khảo

- [Python 3.13: Tkinter, Threading model](https://docs.python.org/3.13/library/tkinter.html#threading-model). Tra cứu vòng lặp sự kiện, callback kéo dài và quan hệ giữa Tkinter với luồng xử lý.
- [Python 3.13: concurrent.futures, Future Objects](https://docs.python.org/3.13/library/concurrent.futures.html#future-objects). Tra cứu hành vi chờ của result và giới hạn cancel khi callable đã bắt đầu chạy.
- [Python 3.13: sqlite3.Connection.backup](https://docs.python.org/3.13/library/sqlite3.html#sqlite3.Connection.backup). Tra cứu cơ chế backup giữa connection nguồn và đích khi thiết kế bản chụp SQLite.
- [SQLite: Online Backup API](https://www.sqlite.org/backup.html). Tra cứu nguyên tắc bản chụp nhất quán và vòng đời backup để phân biệt với sao chép tệp đang mở.
- [SQLite: PRAGMA integrity_check](https://www.sqlite.org/pragma.html#pragma_integrity_check). Tra cứu phạm vi kiểm tra cấu trúc và giới hạn so với kiểm tra khóa ngoại; bổ sung kiểm tra nghiệp vụ như done/completed_at của bài.
