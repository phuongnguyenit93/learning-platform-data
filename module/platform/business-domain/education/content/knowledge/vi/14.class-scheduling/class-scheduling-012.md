# Nghiệm thu lịch khác tuần, buổi giao nhau và lịch qua ngày

> **Trọng tâm bài học:** Chứng minh lịch lớp học phần hợp lệ bằng các buổi học có ngày giờ cụ thể, kể cả lịch cách tuần và phần buổi kéo qua nửa đêm. **Nguyên tắc cốt lõi:** Chỉ kết luận xung đột khi các khoảng thực tế giao nhau và dùng chung tài nguyên hoặc người phải tham dự theo chính sách đang áp dụng; tập tuần bắt đầu hay tên ca không thay thế được bằng chứng này.

## Mục tiêu học tập

- Phân biệt mẫu lịch, buổi học cụ thể, lớp học phần và lần đăng ký để chọn đúng đối tượng nghiệm thu.
- Chuyển tập tuần của kỳ và các ngoại lệ thành các ngày diễn ra thực tế, chứng minh lịch khác tuần không bị chặn sai.
- Tính khoảng giao và thời lượng giao, phân biệt chạm biên với thiếu thời gian đệm.
- Thiết kế ca nghiệm thu lịch qua ngày, qua tuần và vượt phạm vi kỳ mà không mất buổi hoặc nhân đôi thời lượng.
- Lập bằng chứng công bố lịch và xác nhận đăng ký khớp phiên bản lịch, chương trình theo khóa và chính sách còn hiệu lực.

### Phạm vi

Phạm vi thuộc nghiệp vụ quản lý đào tạo: lịch của lớp học phần, lịch bận của giảng viên, phòng học và người học. Bài không trình bày lại kỹ thuật BA tổng quát. Việc không trùng lịch chỉ là một điều kiện để mở lớp hoặc chấp nhận đăng ký; không thay thế kiểm tra chương trình, tiên quyết, chỉ tiêu và tình trạng học vụ.

Toàn bộ tên cơ sở, mã chính sách, lớp và người học dưới đây là dữ liệu mô phỏng. Khi dùng vào dự án thật, phải thay bằng quy định đã được cơ sở đào tạo phê duyệt, kèm phiên bản và phạm vi áp dụng. Không coi ví dụ là quy định chung cho mọi trường.

## 1. Chốt đối tượng trước khi viết ca nghiệm thu

| Đối tượng | Ý nghĩa trong bài | Điều không được suy diễn |
|---|---|---|
| Học phần | Đơn vị trong chương trình, ví dụ HP-DATA101 | Hai lớp của cùng học phần không nhất thiết cùng lịch |
| Lớp học phần | Một lần tổ chức dạy học phần trong một kỳ, ví dụ DATA101-A | Không lấy mã học phần làm khóa duy nhất của lịch |
| Kỳ học | Phạm vi tổ chức đào tạo với lịch học vụ được định nghĩa | Tuần 1 của kỳ không mặc nhiên là tuần 1 của năm |
| Lần đăng ký | Một giao dịch tham gia lớp của một người học, có trạng thái và lịch sử | Một đăng ký đã hủy không còn chặn lịch như đăng ký đang hiệu lực |
| Buổi học cụ thể | Một lần lớp diễn ra với thời điểm bắt đầu và kết thúc xác định | Hai đoạn hiển thị ở hai ngày không nhất thiết là hai buổi |
| Lần thi | Một lần dự thi gắn với quy định thi và đối tượng dự thi | Không dùng lần đăng ký học hoặc lần học lại làm mã lần thi |

Một lớp học phần có thể gồm nhiều mẫu lịch: lý thuyết thứ Ba, thực hành thứ Sáu cách tuần và một buổi học bù. Mỗi mẫu sinh ra nhiều buổi học cụ thể. Nghiệm thu phải truy được từ kết quả xung đột về đúng buổi, mẫu lịch và phiên bản lớp, không chỉ báo chung “học phần bị trùng”.

Lịch bận của người học được suy ra từ các lần đăng ký đang hiệu lực theo chính sách. Với người học lại, cần giữ riêng lần đăng ký mới và lịch sử lần cũ. Công nhận tín chỉ có thể thay đổi nghĩa vụ học theo quyết định của trường, nhưng một tín chỉ được công nhận không tự động xóa lịch đăng ký đang hiệu lực. Phúc khảo thuộc xử lý kết quả của lần thi; không được đồng nhất với việc sửa lịch học.

## 2. Bộ quy tắc mô phỏng dùng để nghiệm thu

### 2.1. Phạm vi và phiên bản

Bài sử dụng cơ sở đào tạo Minh Sơn, viết tắt MS, với các dữ liệu:

| Thành phần | Giá trị |
|---|---|
| Kỳ học | HK1-2027 |
| Lịch học vụ | MS-CAL-2027.1 |
| Chính sách xếp lịch | MS-LICH-2027.1 |
| Múi giờ của lịch | Asia/Ho_Chi_Minh, UTC+07:00 trong bộ dữ liệu này |
| Phạm vi kỳ cho ví dụ | Từ 2027-01-04 00:00 đến trước 2027-02-01 00:00 |
| Chương trình khóa 2027 | CT-CNTT-K27-v1 |
| Chương trình khóa 2026 | CT-CNTT-K26-v2 |

Một người học khóa 2026 đăng ký học lại trong HK1-2027 vẫn phải được xác định chương trình áp dụng theo hồ sơ và quyết định chuyển đổi của MS. Không tự gán chương trình khóa 2027 chỉ vì lớp mở trong năm 2027.

Trong bộ kiểm thử này, người học được ghi là “đủ điều kiện” đã đạt điều kiện tiên quyết theo đúng chương trình của mình. Các ca kiểm thử lịch giữ điều kiện đó cố định, trừ ca chủ động kiểm tra tích hợp đăng ký. Nhờ vậy, một ca bị chặn do tiên quyết không bị hiểu nhầm là bộ kiểm tra trùng lịch đã hoạt động đúng.

### 2.2. Định nghĩa tuần học

MS-CAL-2027.1 định nghĩa tuần từ thứ Hai đến hết Chủ nhật:

| Tuần học vụ | Ngày đầu tuần | Ngày cuối tuần |
|---|---|---|
| T1 | 2027-01-04 | 2027-01-10 |
| T2 | 2027-01-11 | 2027-01-17 |
| T3 | 2027-01-18 | 2027-01-24 |
| T4 | 2027-01-25 | 2027-01-31 |

“Tuần lẻ” trong bài là T1 và T3 của kỳ này. Không dùng số tuần ISO hoặc chẵn/lẻ theo tuần trong năm để thay thế. Nếu trường có tuần định hướng, tuần nghỉ hoặc đánh lại số tuần sau một giai đoạn, dữ liệu lịch học vụ phải thể hiện rõ quy tắc đó.

### 2.3. Quy tắc thời gian và trạng thái

Theo MS-LICH-2027.1:

1. Mỗi buổi chiếm khoảng nửa mở `[bắt đầu, kết thúc)`. Buổi kết thúc lúc 10:00 không chiếm thời điểm bắt đầu của buổi kế tiếp lúc 10:00.
2. Bộ ca cơ sở không áp dụng thời gian đệm đổi phòng, vệ sinh hoặc di chuyển. Khi có đệm phải ghi rõ chính sách bổ sung; không lặng lẽ coi mọi buổi liền nhau đều hợp lệ.
3. Phòng và giảng viên không được đồng thời phục vụ hai buổi khác nhau. Người học không được có hai buổi bắt buộc giao nhau từ các lần đăng ký đã xác nhận.
4. Danh sách chờ chưa tạo nghĩa vụ tham dự và chưa chiếm suất lớp. Khi được chuyển sang đăng ký đã xác nhận, phải kiểm tra lại cả lịch và điều kiện đăng ký.
5. Chỉ các buổi đã hiệu lực mới chặn tài nguyên trong bộ ca cơ sở. Buổi hủy được giữ để truy vết nhưng không chặn. Lịch nháp được kiểm tra để duyệt nhưng chưa tự thay thế lịch đã công bố.
6. Nghỉ học và học bù phải có quan hệ rõ ràng. Buổi gốc đã hủy không được giữ như một buổi đang diễn ra khi buổi bù thay thế được công bố.
7. Lịch qua ngày phải có ngày kết thúc hoặc độ lệch ngày được khai báo rõ. Không tự hiểu giờ kết thúc nhỏ hơn giờ bắt đầu là “ngày hôm sau”.
8. Trong kỳ mô phỏng, buổi qua đêm chỉ được công bố khi có phê duyệt ngoài giờ phù hợp. Các ví dụ qua đêm hợp lệ bên dưới giả định đã có phê duyệt MS-NIGHT-01. Phê duyệt ngoài giờ không cho phép bỏ qua xung đột tài nguyên.
9. Buổi bắt đầu trong kỳ nhưng kết thúc ngoài kỳ bị chặn nếu chưa có phê duyệt mở rộng phạm vi. Không cắt bỏ phần ngoài kỳ để biến buổi đó thành hợp lệ.

Các quy tắc trên có phạm vi MS và phiên bản 2027.1. Nếu MS đổi cách tính tuần, trạng thái chặn lịch hoặc thời gian đệm, kết quả nghiệm thu phải chỉ rõ đang kiểm chứng phiên bản nào.

## 3. Dữ liệu tối thiểu để kết luận đúng

Không thể nghiệm thu chỉ với “thứ Ba, ca sáng, tuần lẻ”. Hồ sơ đầu vào cần đủ ba lớp dữ liệu:

### 3.1. Mẫu lịch của lớp

- Cơ sở, kỳ học, lớp học phần và phiên bản lịch.
- Ngày bắt đầu, ngày kết thúc hiệu lực; tập tuần áp dụng.
- Thứ học, giờ bắt đầu, giờ kết thúc, độ lệch ngày kết thúc.
- Phòng, giảng viên và các nhóm người học phải tham dự.
- Loại hình học: trực tiếp, trực tuyến đồng bộ hoặc hoạt động khác.
- Phạm vi chương trình, khóa, nhóm thực hành và điều kiện phân nhóm có liên quan.

Học trực tuyến đồng bộ vẫn chiếm thời gian của giảng viên và người học theo MS-LICH-2027.1; không dùng phòng vật lý không đồng nghĩa là không thể trùng lịch. Hoạt động tự học không có giờ bắt buộc cần được phân loại riêng, không giả lập thành một ca đồng bộ.

### 3.2. Ngoại lệ và ràng buộc

- Ngày nghỉ, ngày phòng không sử dụng được, ngày giảng viên bận.
- Buổi hủy, học bù, đổi phòng, đổi giảng viên, đổi giờ.
- Mốc hiệu lực và quyết định phê duyệt của mỗi thay đổi.
- Lịch bận từ kỳ khác hoặc hoạt động khác, nếu dùng chung tài nguyên.
- Quan hệ giữa buổi gốc và buổi thay thế.

Một ngày nghỉ áp dụng cho cả ngày phải được biểu diễn theo múi giờ của cơ sở. Khi buổi kéo qua ngày nghỉ, phải kiểm tra cả phần thời gian nằm trong ngày nghỉ, không chỉ ngày bắt đầu.

### 3.3. Trạng thái người học và tài nguyên

- Các lần đăng ký đã xác nhận tại thời điểm kiểm tra.
- Phân nhóm thực hành thực tế, không mặc nhiên coi toàn lớp cùng tham dự mọi nhóm.
- Các lần đăng ký hủy, chờ hoặc học lại với định danh riêng.
- Chương trình áp dụng và phiên bản chính sách xét điều kiện.
- Tình trạng hiệu lực của phòng, giảng viên và lịch đã công bố.

Một học phần có hai nhóm thực hành P1 và P2 chỉ gây trùng lịch cho người học được phân vào nhóm tương ứng. Ngược lại, nếu chưa phân nhóm nhưng đang công bố lịch cho toàn lớp, không được kết luận từng người đều “không trùng” bằng cách bỏ qua các nhóm chưa biết. Phải báo dữ liệu chưa đủ hoặc áp dụng quy tắc phân nhóm đã được MS phê duyệt.

## 4. Chuẩn hóa thành buổi cụ thể rồi mới so sánh

### 4.1. Quy trình nghiệp vụ

1. Chốt phiên bản lịch học vụ, chính sách và lịch lớp đang được kiểm tra.
2. Sinh ngày cụ thể từ mẫu lịch, tập tuần, thứ học và khoảng hiệu lực.
3. Áp dụng nghỉ, hủy, học bù và thay đổi đã có hiệu lực.
4. Gắn ngày giờ bắt đầu, kết thúc đầy đủ; kiểm tra độ dài và phạm vi.
5. Gắn tài nguyên, người tham dự và nguồn gốc của từng buổi.
6. So sánh với toàn bộ lịch bận liên quan, kể cả buổi bắt đầu ở ngày trước hoặc thuộc kỳ khác.
7. Trả kết quả có bằng chứng; khi công bố hoặc xác nhận đăng ký, kiểm tra lại trên phiên bản dữ liệu còn hiệu lực.

```mermaid
flowchart TD
    A["Chốt cơ sở, kỳ và phiên bản chính sách"] --> B["Kiểm tra đủ ngày giờ, trạng thái và nhóm tham dự"]
    B --> C{"Dữ liệu hợp lệ và đủ?"}
    C -->|Không| D["Trả lỗi đầu vào hoặc yêu cầu bổ sung"]
    C -->|Có| E["Sinh buổi cụ thể và áp dụng nghỉ, hủy, bù"]
    E --> F["Đối chiếu lịch bận kể cả phần từ ngày trước"]
    F --> G{"Có giao thời gian và dùng chung bị cấm?"}
    G -->|Có| H["Chặn quyết định và ghi lý do cùng bằng chứng"]
    G -->|Không| I["Kiểm tra đệm, ngoài giờ và phạm vi kỳ"]
    I --> J{"Mọi ràng buộc đạt?"}
    J -->|Không| H
    J -->|Có| K{"Phiên bản còn hiện hành khi quyết định?"}
    K -->|Không| A
    K -->|Có| L["Cho phép bước lịch và lưu bằng chứng"]
```

“Cho phép bước lịch” không tự xác nhận đăng ký: quy trình đăng ký còn phải kiểm tra tiên quyết, chương trình, trạng thái học vụ và suất theo chính sách MS-REG-2027.1. Nhánh quay lại giúp tránh dùng kết quả kiểm tra lịch cũ sau một thay đổi đã công bố.

Không chỉ so hai mẫu lịch định kỳ rồi dừng. Tập tuần là bước lọc hữu ích, nhưng học bù hoặc phần buổi kéo sang tuần kế tiếp có thể tạo giao nhau ngoài tập tuần bắt đầu.

### 4.2. Công thức giao nhau

Hai khoảng thời gian A và B giao nhau khi:

```text
max(A.bắt_đầu, B.bắt_đầu) < min(A.kết_thúc, B.kết_thúc)
```

Kết luận xung đột còn cần một tài nguyên hoặc người tham dự chung, và quy tắc của MS không cho phép sự dùng chung đó. Hai lớp khác phòng, khác giảng viên, không có người học chung có thể học cùng giờ mà không xung đột.

Khoảng giao nhau cũng chính là:

```text
[max(A.bắt_đầu, B.bắt_đầu), min(A.kết_thúc, B.kết_thúc))
```

Ví dụ A từ 08:00 đến 10:00 và B từ 09:30 đến 11:00 cùng ngày có phần giao 09:30 đến 10:00, dài 30 phút. Nếu B bắt đầu đúng 10:00 thì không có phần giao trong bộ quy tắc không đệm.

### 4.3. Dữ liệu buổi chuẩn hóa

Ví dụ minh họa, không quy định cấu trúc cơ sở dữ liệu bắt buộc:

```yaml
coSo: MS
kyHoc: HK1-2027
lichHocVu: MS-CAL-2027.1
chinhSach: MS-LICH-2027.1
lopHocPhan: LAB101-D
phienBanLich: 3
buoiHoc: D-20270110
tuanBatDau: T1
batDau: "2027-01-10T23:30:00+07:00"
ketThuc: "2027-01-11T00:30:00+07:00"
phong: P-LAB
giangVien: GV03
nguon: mau-lich-D
trangThai: DA_HIEU_LUC
```

Đây là một buổi dài 60 phút. Nếu giao diện chia thành đoạn Chủ nhật 23:30–24:00 và thứ Hai 00:00–00:30, cả hai đoạn vẫn thuộc cùng mã buổi. Không cộng thành hai buổi, không tính hai lần thời lượng, và không báo xung đột của buổi với chính các đoạn hiển thị của nó.

## 5. Ba nhóm lỗi cần nghiệm thu riêng

### 5.1. Lịch khác tuần nhưng cùng thứ, cùng giờ

Lớp DATA101-A học thứ Ba 08:00–10:00 ở T1 và T3. Lớp DB101-B dùng cùng phòng và giảng viên vào thứ Ba 08:00–10:00 ở T2 và T4.

Các ngày thực tế:

| Lớp | Ngày diễn ra |
|---|---|
| DATA101-A | 2027-01-05, 2027-01-19 |
| DB101-B | 2027-01-12, 2027-01-26 |

Theo MS-LICH-2027.1, hai lớp này không trùng nhau. Chặn chỉ vì cùng “thứ Ba, 08:00–10:00” là báo trùng sai.

Tuy nhiên, nếu DATA101-A được thêm buổi bù ngày 2027-01-12 từ 09:00 đến 10:00, buổi bù giao với DB101-B trong ngày đó. Kết quả phải thay đổi dù mẫu tuần lẻ ban đầu của A chưa thay đổi. Bộ ca nghiệm thu cần cả trường hợp không trùng và trường hợp ngoại lệ làm xuất hiện trùng.

### 5.2. Buổi giao nhau nhưng mang nhãn khác

Một trường có thể gọi 08:00–10:00 là “ca 1” và 09:30–11:00 là “ca tăng cường”. Hai nhãn khác nhau không chứng minh hai khoảng tách biệt.

Cần kiểm tra ít nhất:

- Giao nhau một phần ở đầu hoặc cuối.
- Một buổi nằm hoàn toàn trong buổi khác.
- Hai buổi có cùng thời điểm bắt đầu hoặc kết thúc.
- Hai buổi giống hệt nhau nhưng là hai hoạt động khác nhau.
- Hai buổi liền kề, không giao nhau.
- Cùng giờ nhưng không có tài nguyên hoặc người học chung.

Mã tiết cũng phải được ánh xạ sang giờ thực tế theo đúng cơ sở, ngày và phiên bản bảng tiết. Không dùng “tiết 3” ở hai cơ sở như một thời điểm tuyệt đối nếu hai cơ sở có giờ vào tiết khác nhau.

### 5.3. Lịch qua ngày và qua tuần

Buổi LAB101-D bắt đầu Chủ nhật T1, ngày 2027-01-10 lúc 23:30, kết thúc thứ Hai T2 lúc 00:30. Buổi LAB102-E bắt đầu ngày 2027-01-11 lúc 00:15 và kết thúc lúc 01:00, cùng phòng P-LAB.

Phần giao là:

```text
2027-01-11 00:15 đến 2027-01-11 00:30
Thời lượng: 15 phút
Tài nguyên bị trùng: phòng P-LAB
```

D có tuần bắt đầu T1, E có tuần bắt đầu T2, nhưng vẫn xung đột. Nếu hệ thống chỉ so những buổi có cùng ngày bắt đầu hoặc cùng tuần bắt đầu, nó sẽ bỏ sót ca này.

Khi lọc lịch ngày 2027-01-11, điều kiện cần là buổi giao với khoảng ngày đó, không chỉ `ngày bắt đầu = 2027-01-11`. Tương tự, khi kiểm tra tài nguyên đầu kỳ mới, phải xét phần kéo dài của buổi từ kỳ trước.

## 6. Bộ dữ liệu và ma trận nghiệm thu

### 6.1. Dữ liệu nền

Các mã trong bảng là mã lớp học phần. Mỗi lớp gắn với học phần có cùng phần tên trước dấu gạch cuối; chúng không phải lần đăng ký hoặc lần thi.

| Mã lớp | Lịch | Phòng | Giảng viên | Người học trong bộ ca |
|---|---|---|---|---|
| DATA101-A | Thứ Ba, T1/T3, 08:00–10:00 | P101 | GV01 | SV01 |
| DB101-B | Thứ Ba, T2/T4, 08:00–10:00 | P101 | GV01 | SV01 |
| NET101-C | Thứ Ba, T2/T4, 09:30–11:00 | P102 | GV02 | SV01 |
| LAB101-D | 2027-01-10 23:30 đến 2027-01-11 00:30 | P-LAB | GV03 | SV02 |
| LAB102-E | 2027-01-11 00:15–01:00 | P-LAB | GV04 | SV03 |

SV01 và SV03 thuộc khóa 2027, áp dụng CT-CNTT-K27-v1. SV02 thuộc khóa 2026, áp dụng CT-CNTT-K26-v2 và đang đăng ký học lại bằng một lần đăng ký mới. Các hồ sơ này đủ điều kiện học theo chương trình tương ứng. Lịch sử đăng ký cũ của SV02 đã hủy và không chặn lịch theo chính sách mô phỏng.

Cột người học biểu thị người tham dự dùng để kiểm tra phương án. Khi kiểm thử xác nhận đăng ký, SV01 đã được xác nhận vào A và B; C vẫn là lớp dự kiến đăng ký. Không tạo sẵn một đăng ký đã xác nhận trái quy tắc vào C để rồi coi hệ thống đăng ký đã đạt yêu cầu.

Các ca dưới đây độc lập: luôn khôi phục dữ liệu nền, rồi chỉ áp dụng thay đổi của ca đang chạy. Không cộng dồn mọi buổi bù, đổi phòng và đăng ký giữa các dòng.

### 6.2. Ma trận kết quả mong đợi

| Mã | Tình huống | Kết quả theo MS-LICH-2027.1 và bằng chứng |
|---|---|---|
| T01 | Kiểm tra A với B, cùng thứ/giờ/phòng/giảng viên nhưng khác tập tuần | Không xung đột; bốn ngày thực tế tách biệt |
| T02 | Thêm buổi bù A ngày 2027-01-12, 09:00–10:00 tại P101, GV01 | Chặn công bố; giao với B 09:00–10:00, trùng phòng và giảng viên, đồng thời ảnh hưởng SV01 |
| T03 | SV01 đã xác nhận B, xin đăng ký C | Chặn xác nhận C; giao 09:30–10:00 vào 2027-01-12 và 2027-01-26, dù phòng và giảng viên khác |
| T04 | B và một lớp khác cùng P101 ngày 2027-01-12, 10:00–11:00 | Không xung đột thời gian phòng; hai khoảng chỉ chạm biên 10:00 |
| T05 | B và lớp khác cùng P101 ngày 2027-01-12, 09:00–09:15 | Chặn; buổi mới nằm trong B, phần giao 15 phút |
| T06 | B và lớp khác cùng P101 ngày 2027-01-12, 08:00–10:00 | Chặn; hai hoạt động khác nhau trùng toàn bộ 120 phút, không được loại như dữ liệu tự trùng |
| T07 | B và lớp khác học cùng giờ nhưng phòng, giảng viên, người học đều khác | Không xung đột trong ba nhóm tài nguyên đang xét |
| T08 | Kiểm tra D với E | Chặn do P-LAB giao 00:15–00:30 ngày 2027-01-11, mặc dù khác tuần bắt đầu |
| T09 | Chỉ xét D, mở lịch ngày 2027-01-11 | Hiển thị phần 00:00–00:30; mã buổi D không đổi |
| T10 | Chỉ xét D trên báo cáo toàn kỳ | Một buổi, 60 phút; không tự trùng và không nhân đôi thời lượng |
| T11 | Nhập 23:30–00:30 nhưng không có ngày kết thúc/độ lệch ngày | Báo thiếu dữ liệu kết thúc; không tự chuyển thành buổi qua đêm |
| T12 | Nhập buổi có thời điểm kết thúc bằng hoặc trước bắt đầu sau khi đã xác định ngày | Từ chối dữ liệu thời gian không hợp lệ; không coi là buổi 0 phút hay tự cộng 24 giờ |
| T13 | Đổi trạng thái D thành đã hủy, sau đó kiểm tra E | E không bị D chặn; lịch sử D vẫn truy xuất được |
| T14 | Hủy buổi B ngày 2027-01-12 và thay bằng buổi 2027-01-13, 08:00–10:00; SV01 xin đăng ký C | Ngày 12 hết xung đột B/C, nhưng ngày 26 vẫn giao 30 phút nên C vẫn bị chặn |
| T15 | Buổi mới 2027-01-31 23:30 đến 2027-02-01 00:30, chưa được mở rộng phạm vi kỳ | Chặn vì vượt phạm vi HK1-2027; không bỏ phần sau 00:00 để cho qua |
| T16 | Chỉ xét D; thêm quyết định cấm dùng P-LAB cả ngày 2027-01-11 | Chặn D vì phần 00:00–00:30 nằm trong thời gian phòng bị cấm |
| T17 | Người học mới đang chờ C, đã xác nhận B | Chờ chưa chiếm suất và chưa tạo lịch bắt buộc; khi xét chuyển lên C phải kiểm tra lại và chặn do B |
| T18 | Lịch B đổi phiên bản sau khi đã kiểm tra đăng ký vào một lớp khác | Không xác nhận trên kết quả kiểm tra cũ; phải kiểm tra theo lịch B hiện hành rồi mới quyết định |

T04 chỉ đạt theo chính sách không đệm của bộ ca cơ sở. Nếu thêm chính sách MS-ROOM-BUFFER-2027.1 quy định phòng P101 cần 10 phút sau buổi trước, khoảng chặn của B kéo đến 10:10. Lớp bắt đầu 10:00 khi đó bị chặn do thiếu đệm, không phải do hai buổi học giao nhau. Phải báo đúng loại vi phạm và phiên bản chính sách bổ sung.

T02 có thể sinh nhiều vi phạm tài nguyên cho cùng một cặp buổi. Báo cáo nên gom chúng theo cặp buổi và liệt kê phòng, giảng viên, người học bị ảnh hưởng; không dùng ba dòng vi phạm để kết luận có ba buổi bị trùng.

### 6.3. Kiểm chứng thay đổi lịch và đăng ký đồng thời

Ngoài dữ liệu tĩnh, cần nghiệm thu ít nhất hai chuỗi nghiệp vụ:

**Chuỗi A: thay đổi sau khi đăng ký**

1. B đang ở phiên bản 1; một người học có lịch cá nhân hợp lệ.
2. Người có quyền đề xuất B phiên bản 2 với giờ mới giao lịch của người học.
3. Hệ thống phải chỉ rõ ai bị ảnh hưởng trước khi công bố.
4. Nếu quy trình MS yêu cầu không công bố khi còn xung đột chưa xử lý, không cho vượt qua bằng cách chỉ kiểm tra phòng và giảng viên.
5. Nếu đề xuất bị từ chối, lịch phiên bản 1 vẫn là lịch hiệu lực. Lịch nháp không được âm thầm sửa lịch cá nhân.

**Chuỗi B: tranh suất cuối và danh sách chờ**

Theo MS-LICH-2027.1 kết hợp quy tắc đăng ký mô phỏng MS-REG-2027.1, C còn một suất và hai người học đủ điều kiện cùng xin đăng ký. Chỉ một người được xác nhận; người còn lại được đưa vào danh sách chờ nếu đã chọn phương án đó.

Khi suất được giải phóng, người đứng đầu danh sách chờ có thể đã đăng ký B hoặc lịch C có thể đã đổi. Phải xét lại lịch, chương trình áp dụng và tiên quyết ở thời điểm chuyển trạng thái. Không lấy kết quả “không trùng” lúc vào danh sách chờ làm bảo đảm vĩnh viễn.

Nghiệm thu chuỗi này phải chứng minh không vượt chỉ tiêu, không xác nhận người đang trùng lịch và không làm mất vị trí chờ ngoài quy tắc đã phê duyệt. Cách khóa hay tổ chức giao dịch là quyết định thiết kế; bằng chứng nghiệp vụ là trạng thái cuối nhất quán với lịch và số suất thực tế.

## 7. Viết tiêu chí nghiệm thu có thể quan sát được

Ví dụ cho trường hợp khác tuần:

```gherkin
Given kỳ HK1-2027 dùng MS-CAL-2027.1 và MS-LICH-2027.1
And DATA101-A dùng P101 và GV01 vào thứ Ba 08:00–10:00 ở T1, T3
And DB101-B dùng P101 và GV01 vào thứ Ba 08:00–10:00 ở T2, T4
When người có quyền kiểm tra phương án xếp lịch
Then không có xung đột giữa hai lớp
And bằng chứng kiểm tra liệt kê đúng các ngày 05, 12, 19, 26 tháng 01/2027
```

Ví dụ cho trường hợp qua tuần:

```gherkin
Given LAB101-D dùng P-LAB từ 2027-01-10 23:30 đến 2027-01-11 00:30
And LAB102-E dùng P-LAB ngày 2027-01-11 từ 00:15 đến 01:00
And cả hai buổi đã hiệu lực, dùng múi giờ Asia/Ho_Chi_Minh
When kiểm tra lịch P-LAB cho T2
Then phát hiện xung đột D/E ngày 2027-01-11 từ 00:15 đến 00:30
And không loại D chỉ vì D bắt đầu ở T1
And kết quả ghi MS-CAL-2027.1, MS-LICH-2027.1 và phiên bản hai lịch
```

Thông báo có ích cho người xếp lịch:

> Phòng P-LAB bị trùng ngày 11/01/2027, 00:15–00:30 giữa LAB101-D và LAB102-E. LAB101-D bắt đầu từ 23:30 ngày 10/01/2027. Kiểm tra theo MS-LICH-2027.1.

Thông báo “trùng tuần” hoặc “lỗi ca học” chưa đủ để người vận hành sửa đúng. Kết quả cần phân biệt lỗi đầu vào, xung đột thời gian, thiếu thời gian đệm, vượt phạm vi kỳ và dữ liệu chưa đủ.

## Sản phẩm mẫu: hồ sơ nghiệm thu công bố lịch qua tuần

### Bối cảnh và đầu vào

Ca mẫu MS-NT-08 độc lập với các dòng T01–T18. Tại MS, HK1-2027, dùng MS-CAL-2027.1 và MS-LICH-2027.1, không có đệm và không có lịch bận liên quan nào khác ngoài D. LAB101-D phiên bản 3 đã hiệu lực, mã buổi D-20270110, từ 2027-01-10 23:30 đến 2027-01-11 00:30. LAB102-E phiên bản 1 đang nháp, mã buổi E-20270111, từ 2027-01-11 00:15 đến 01:00. Cả hai dùng P-LAB, có phê duyệt ngoài giờ MS-NIGHT-01; giảng viên và người học không chung nhau. Mọi thời điểm dưới đây dùng Asia/Ho_Chi_Minh, UTC+07:00.

Người có quyền đề nghị công bố E. Sau khi bị chặn, họ sửa nháp thành E phiên bản 2 từ 00:30 đến 01:15 cùng ngày, giữ nguyên 45 phút và được phê duyệt ngoài giờ cho khoảng mới. Đây là sửa giờ của cùng buổi E, không phải thêm một buổi rồi giữ cả giờ cũ.

### Sản phẩm đầu ra hoàn chỉnh

Hồ sơ dưới đây ghi **kết quả mong đợi để đối chiếu nghiệm thu**, không khẳng định đã chạy trên một hệ thống thật:

| Thành phần hồ sơ MS-NT-08 | Kết quả phải lưu/quan sát được |
|---|---|
| Căn cứ | MS, HK1-2027, MS-CAL-2027.1, MS-LICH-2027.1, MS-NIGHT-01; chưa áp dụng chính sách đệm |
| Lần quyết định 1 | Đối chiếu D phiên bản 3 đang hiệu lực với E phiên bản 1 được đề nghị công bố |
| Bằng chứng vi phạm | Hai buổi khác nhau dùng P-LAB; giao ngày 2027-01-11, khoảng 00:15–00:30, dài 15 phút |
| Quyết định 1 và trạng thái | Chặn công bố E phiên bản 1; D phiên bản 3 không đổi; E phiên bản 1 không tạo lịch đã công bố |
| Hành động khắc phục | Tạo nháp E phiên bản 2, ngày 2027-01-11, 00:30–01:15; lưu quan hệ thay thế đề xuất E phiên bản 1 và phê duyệt giờ mới |
| Lần quyết định 2 | Kiểm tra lại D phiên bản 3 và E phiên bản 2, xác nhận chúng vẫn là các phiên bản hiện hành và không phát sinh lịch bận khác |
| Bằng chứng đạt | D kết thúc đúng lúc E bắt đầu nên không giao theo khoảng nửa mở; đủ phê duyệt ngoài giờ, nằm trong kỳ và không có đệm |
| Quyết định 2 và trạng thái | Cho công bố E phiên bản 2; nháp E phiên bản 1 không hiệu lực, giữ lịch sử đề xuất bị chặn |
| Đối chiếu hiển thị | Ngày 11/01 có D 00:00–00:30 và E 00:30–01:15; D vẫn là một buổi 60 phút, E là một buổi 45 phút |
| Dấu vết và quyền truy cập | Mỗi lần kiểm tra lưu thời điểm thực tế, người kiểm tra, phiên bản đầu vào và quyết định; báo cáo phòng chỉ cung cấp dữ liệu cần thiết, không lộ toàn bộ hồ sơ học vụ |

Tiêu chí quan sát cho cả chuỗi:

```gherkin
Given D phiên bản 3 đã hiệu lực tại P-LAB từ 2027-01-10 23:30 đến 2027-01-11 00:30
And E phiên bản 1 đang nháp tại P-LAB ngày 2027-01-11 từ 00:15 đến 01:00
And bộ ca dùng MS-CAL-2027.1, MS-LICH-2027.1 và không áp dụng đệm
When người có quyền yêu cầu công bố E phiên bản 1
Then yêu cầu bị chặn với khoảng giao 00:15–00:30 ngày 2027-01-11
And D phiên bản 3 vẫn hiệu lực và E phiên bản 1 chưa được công bố
When người có quyền sửa E thành phiên bản 2 từ 00:30 đến 01:15 cùng ngày
And phê duyệt ngoài giờ bao phủ khoảng mới và kiểm tra lại không có lịch bận mới
And D phiên bản 3 cùng các chính sách kiểm tra vẫn hiện hành
Then E phiên bản 2 được công bố, còn đề xuất phiên bản 1 không hiệu lực
And lịch ngày 2027-01-11 hiển thị đúng phần cuối của D và toàn bộ E
And báo cáo toàn kỳ tính D một buổi 60 phút và E một buổi 45 phút
```

### Phân tích thiết kế và nhánh ngoại lệ

1. **Kiểm tra buổi cụ thể thay vì tuần bắt đầu:** D bắt đầu ở T1 nhưng còn chiếm phòng trong T2. Nếu chỉ lấy buổi bắt đầu trong T2, quyết định 1 sẽ sai. Hồ sơ vì thế giữ ngày kết thúc và khoảng giao cụ thể.
2. **Tách đề xuất khỏi lịch hiệu lực:** E phiên bản 1 bị chặn không được làm thay đổi lịch công bố hoặc xóa D. Lưu cả hai quyết định giúp phân biệt một đề xuất sai đã được sửa với một lịch sai đã công bố.
3. **Giữ định danh buổi qua các góc nhìn:** D xuất hiện trên hai ngày nhưng chỉ có một mã buổi; E phiên bản 2 thay giờ đề xuất cũ. Cách này ngăn nhân đôi thời lượng hoặc tự báo trùng với đoạn hiển thị của chính buổi đó.
4. **Ràng buộc quyết định với phiên bản:** Kết quả của lần kiểm tra trước không thay thế kiểm tra cho đề xuất mới; chính sách, lịch bận và phê duyệt phải được đối chiếu lại. Với đăng ký, còn cần chương trình theo khóa và các điều kiện học vụ độc lập với lịch.

**Ngoại lệ độc lập:** Nếu trước lần quyết định 2, MS ban hành MS-ROOM-BUFFER-2027.1 yêu cầu P-LAB trống 10 phút sau D, E bắt đầu 00:30 vẫn phải bị chặn vì thiếu đệm đến 00:40. Không gán lý do “giao giờ học” và không sử dụng kết quả đạt của chính sách không đệm. Đề xuất E 00:40–01:25 cần kiểm tra lại toàn bộ ràng buộc, gồm phê duyệt ngoài giờ; không tự công bố chỉ vì đã dịch đủ 10 phút.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chặn A/B vì cùng thứ Ba 08:00–10:00 | Bỏ qua tập tuần theo kỳ, gây mất phương án dùng phòng hợp lệ | Sai: so thứ/ca. Đúng: sinh ngày T1/T3 và T2/T4, chứng minh không có ngày giao; bổ sung ca học bù làm thay đổi kết quả |
| Cho qua hai “ca” tên khác nhau | Tên ca che phần 09:30–10:00 bị giao, người học có thể không dự đủ cả hai | Ánh xạ ca sang giờ thực tế theo cơ sở và phiên bản bảng tiết; dùng điều kiện giao khoảng, không so tên ca |
| Chỉ tìm buổi bắt đầu ở ngày 11/01 | D bắt đầu ngày 10/01 bị lọt, dẫn đến hai lớp cùng dùng P-LAB | Lấy mọi buổi giao khoảng ngày 11/01 rồi kiểm tra D/E; bằng chứng phải nêu phần D 00:00–00:30 |
| Tách D thành hai buổi hoặc bỏ đoạn sau 00:00 | Nhầm đoạn hiển thị với buổi nghiệp vụ, làm tăng số buổi hoặc thiếu thời lượng | Giữ một mã D-20270110 và ngày kết thúc đầy đủ; kiểm tra lịch hai ngày nhưng báo cáo kỳ chỉ tính một buổi 60 phút |
| Tự cộng 24 giờ khi nhập 23:30–00:30 thiếu ngày kết thúc | Đoán ý người nhập có thể biến lỗi dữ liệu thành buổi qua đêm chưa duyệt | Yêu cầu ngày kết thúc/độ lệch ngày và phê duyệt ngoài giờ; chỉ tính sau khi kết thúc thực sự sau bắt đầu |
| Dùng kết quả kiểm tra lúc vào danh sách chờ để xác nhận sau | Lịch hoặc chương trình áp dụng đã thay đổi; có thể xác nhận người trùng lịch hoặc vượt suất | Xét lại phiên bản lịch, lần đăng ký còn hiệu lực, chương trình theo khóa, tiên quyết và suất tại quyết định; không dùng lịch sử đăng ký đã hủy để chặn |
| Báo chạm biên là trùng, hoặc bỏ qua đệm do hai khoảng không giao | Trộn hai quy tắc khác nhau, vừa chặn sai bộ ca cơ sở vừa có thể cho qua phòng cần chuẩn bị | Theo MS-LICH không đệm, 10:00 chạm 10:00 là hợp lệ; nếu MS-ROOM-BUFFER yêu cầu 10 phút thì chặn đến 10:10 với đúng lý do và phiên bản |

## 8. Bằng chứng và quyết định nghiệm thu

Một kết quả đạt cần đủ bằng chứng ở ba nơi:

| Nơi kiểm tra | Điều phải khớp |
|---|---|
| Kết quả kiểm tra xung đột | Ngày giờ giao nhau, nguồn lịch, tài nguyên và chính sách |
| Lịch theo ngày/tuần của phòng, giảng viên, người học | Có cả phần kéo từ ngày trước; không mất buổi, không nhân đôi |
| Trạng thái công bố/đăng ký | Thực sự bị chặn hoặc được chấp nhận đúng kỳ vọng, không chỉ có cảnh báo trên màn hình |

Hồ sơ nghiệm thu nên giữ mã ca, dữ liệu nền, thay đổi riêng của ca, thời điểm kiểm tra, phiên bản lịch, kết quả thực tế và quyết định xử lý. Danh sách người học bị ảnh hưởng chỉ cung cấp cho người có quyền phù hợp; báo cáo xung đột phòng không cần công khai toàn bộ hồ sơ học vụ.

### Các lỗi cần xử lý trước khi chấp nhận phạm vi này

- Bỏ sót xung đột thực tế làm một phòng, giảng viên hoặc người học bị xếp đồng thời.
- Xác nhận đăng ký dù còn xung đột bị cấm theo chính sách.
- Cho phép công bố lịch qua ngày bằng cách tự đoán hoặc cắt mất thời gian.
- Kiểm tra đúng nhưng lưu lịch, tính thời lượng hoặc hiển thị khác kết quả đã kiểm tra.
- Chặn sai lịch cách tuần, làm mất các phương án sử dụng phòng hợp lệ.
- Dùng kết quả của lịch cũ để công bố hoặc xác nhận trên lịch mới.

Nếu cơ sở cho phép một số ngoại lệ trùng lịch, hồ sơ phải có căn cứ, người có quyền duyệt, đối tượng và thời hạn áp dụng. Không biến nút “bỏ qua cảnh báo” thành ngoại lệ ngầm. Bộ ca mô phỏng của bài không cho phép ngoại lệ đối với việc phòng bị sử dụng đồng thời.

## Checklist nghiệm thu

- [ ] Đúng cơ sở, kỳ, chương trình áp dụng cho từng khóa và phiên bản chính sách.
- [ ] Tuần học vụ đã ánh xạ ra ngày cụ thể, không nhầm tuần trong năm.
- [ ] Nghỉ, hủy, đổi buổi và học bù đã được áp dụng đúng một lần.
- [ ] Cùng thứ/giờ nhưng khác ngày không bị báo trùng sai.
- [ ] Giao một phần, bao chứa, trùng toàn bộ và chạm biên đều được thử.
- [ ] Lịch qua ngày, qua tuần, cuối kỳ và ngày bị cấm đều được thử.
- [ ] Lịch người học dựa trên lần đăng ký đang hiệu lực và đúng nhóm học.
- [ ] Học lại, danh sách chờ và cập nhật lịch không dùng lại kết quả kiểm tra lỗi thời.
- [ ] Các góc nhìn lịch và trạng thái nghiệp vụ khớp cùng một phiên bản.
- [ ] Mỗi kết quả có đủ căn cứ để người xếp lịch tìm và sửa đúng buổi.

## Bài thực hành

Mỗi bài độc lập, khôi phục bối cảnh MS, HK1-2027, MS-CAL-2027.1 và MS-LICH-2027.1 trước khi làm. Chỉ có các buổi nêu trong từng bài, cùng múi giờ Asia/Ho_Chi_Minh, phòng P-LAB trừ bài chỉ rõ phòng khác, đều đủ phê duyệt ngoài giờ. Không có đệm trừ bài nêu rõ bổ sung chính sách; mọi điều kiện khác giữ hợp lệ trừ điều kiện yêu cầu xét.

1. **Chạm biên và thời lượng.** X bắt đầu ở T1, từ 2027-01-10 23:40 đến 2027-01-11 00:20; Y bắt đầu ở T2, ngày 2027-01-11 từ 00:20 đến 01:00. Hãy kết luận có xung đột phòng không, tính thời lượng từng buổi và tổng thời lượng; nêu số buổi trên báo cáo kỳ.
2. **Phần giao qua tuần.** X từ 2027-01-10 23:40 đến 2027-01-11 00:20; Y ngày 2027-01-11 từ 00:10 đến 01:00, là hai buổi khác nhau. Hãy lập một dòng kết quả gồm ngày giao, khoảng giao, số phút giao, tài nguyên và quyết định công bố Y nếu X đã hiệu lực. Giải thích vì sao khác tuần bắt đầu không làm thay đổi kết luận.
3. **Chính sách đệm bổ sung.** X từ 2027-01-10 23:40 đến 2027-01-11 00:20; Y ngày 2027-01-11 từ 00:20 đến 01:00. Áp dụng thêm MS-ROOM-BUFFER-2027.1 yêu cầu P-LAB trống 10 phút sau X. Hãy viết lý do chặn/cho công bố Y, giờ bắt đầu sớm nhất theo riêng ràng buộc phòng và hai bằng chứng phân biệt thiếu đệm với giao giờ học.
4. **Chuyển danh sách chờ thành đăng ký.** SV-K26 thuộc CT-CNTT-K26-v2, đã đạt tiên quyết và các điều kiện học vụ khác theo hồ sơ MS-REG-2027.1 hiện hành. Người học có lần đăng ký xác nhận Y, lịch ngày 2027-01-11 từ 00:10 đến 01:00 tại P102, đang chờ X có lịch từ 2027-01-10 23:40 đến 2027-01-11 00:20 tại P-LAB. Lịch X/Y đã hiệu lực, khác giảng viên, không có xung đột tài nguyên ngoài thời gian tham dự của SV-K26 nếu được xác nhận vào X. Lần đăng ký X của kỳ cũ đã hủy. X vừa còn một suất, không có yêu cầu tranh suất khác. Hãy quyết định có xác nhận từ kết quả kiểm tra cũ lúc vào danh sách chờ được không và viết ba tiêu chí nghiệm thu: kiểm tra lại điều kiện, quyết định/trạng thái cuối, bằng chứng lịch sử. Nếu chưa xác nhận thì chỉ giữ trạng thái chờ trong ca này, không tự đặt quy tắc loại khỏi hàng chờ.

<details>
<summary>Đáp án gợi ý Bài thực hành</summary>

1. **Không xung đột.** X và Y chỉ chạm tại 00:20 nên điều kiện giao nghiêm ngặt không đạt. X dài 40 phút, Y dài 40 phút, tổng 80 phút; báo cáo kỳ có hai buổi. Riêng X vẫn là một buổi dù hiển thị trên hai ngày.
2. **Ngày 2027-01-11; 00:10–00:20; 10 phút; P-LAB; chặn công bố Y.** Hai buổi dùng chung phòng và có khoảng giao thực sự. T1/T2 chỉ phản ánh tuần bắt đầu, không xóa phần X kéo sang T2.
3. **Chặn do thiếu đệm, không phải do giao giờ học.** X kết thúc 00:20, phòng bị chặn tới 00:30; giờ bắt đầu sớm nhất theo riêng ràng buộc này là 00:30. Hai bằng chứng: khoảng giờ học gốc chỉ chạm biên nên phần giao bằng 0; khoảng chặn sau X còn chiếm 00:20–00:30 theo MS-ROOM-BUFFER-2027.1. Dời Y vẫn cần kiểm tra các ràng buộc khác và phê duyệt cho giờ mới.
4. **Không xác nhận dựa trên kiểm tra cũ.** Ba tiêu chí có thể dùng: (a) Khi có suất, kiểm tra lại lịch hiện hành, chương trình CT-CNTT-K26-v2, tiên quyết, học vụ và suất theo MS-REG-2027.1, không gán chương trình K27; (b) phát hiện X/Y giao 10 phút ngày 11/01 thì không tạo đăng ký xác nhận X, giữ chờ và không chiếm suất trong ca này; (c) lưu bằng chứng khoảng giao cùng phiên bản đầu vào, giữ lần đăng ký cũ đã hủy làm lịch sử nhưng không dùng nó chặn lịch. Y hiện hành mới là nguồn xung đột; trạng thái chờ không miễn kiểm tra điều kiện khi chuyển lên.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mã học phần hoặc một mẫu “thứ Ba, tuần lẻ” chưa đủ làm định danh cho kết quả xung đột?
2. Hai lớp cùng giờ nhưng khác phòng và giảng viên có luôn không trùng lịch không? Cần xét thêm gì?
3. Vì sao lịch ngày thứ Hai phải có thể chứa một buổi bắt đầu từ Chủ nhật? Điều đó có làm số buổi tăng lên không?
4. Một quyết định công nhận tín chỉ hoặc phúc khảo có tự xóa lịch của lần đăng ký đang hiệu lực không?
5. Nếu chưa biết người học thuộc nhóm thực hành P1 hay P2, có thể bỏ qua cả hai nhóm để báo “không trùng” không?
6. Hai người cùng nhận kết quả không trùng lịch khi lớp còn một suất. Vì sao chưa thể xác nhận cả hai, và kết quả cũ có giá trị gì nếu lịch đổi phiên bản?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra</summary>

1. **Vì một học phần có nhiều lớp và một mẫu sinh nhiều buổi.** Kết quả cần định danh buổi, lớp, kỳ, cơ sở và phiên bản; các ngoại lệ như học bù còn làm ngày thực tế khác mẫu. Chỉ mã học phần không đủ truy về cặp buổi phải sửa.
2. **Không luôn đúng.** Phải xét người học bắt buộc tham dự từ lần đăng ký đang hiệu lực và đúng nhóm, cùng các tài nguyên/ràng buộc thuộc phạm vi. Hai phòng khác nhau không giúp một người học dự đồng thời hai buổi bắt buộc.
3. **Vì phần cuối buổi vẫn chiếm thời gian thứ Hai.** Lọc theo giao với khoảng ngày thay vì chỉ theo ngày bắt đầu mới không bỏ sót; hai đoạn hiển thị vẫn cùng mã buổi nên không làm tăng số buổi hoặc thời lượng.
4. **Không tự động.** Công nhận tín chỉ tác động nghĩa vụ học theo quyết định được duyệt; phúc khảo tác động kết quả lần thi. Muốn thay đổi lịch bận phải có thay đổi hợp lệ của lần đăng ký/nghĩa vụ tham dự theo chính sách, không suy từ một sự kiện kết quả học tập.
5. **Không.** Thiếu phân nhóm là thiếu dữ liệu quyết định. Phải bổ sung nhóm hoặc dùng quy tắc phân nhóm được duyệt rồi kiểm tra; bỏ qua cả hai sẽ tạo kết quả đạt giả.
6. **Không trùng lịch không đồng nghĩa còn suất cho cả hai.** Quyết định xác nhận cuối phải bảo đảm chỉ một suất được cấp và người còn lại chỉ vào chờ khi chọn phương án đó. Kết quả trên lịch cũ chỉ là dấu vết; khi lịch đổi phải kiểm tra lại trước khi công bố hoặc xác nhận, nếu không có thể tạo đăng ký trái lịch hiện hành.

</details>

## Kết luận

Đơn vị để chứng minh lịch hợp lệ là buổi học cụ thể có đầy đủ ngày giờ, tài nguyên, người tham dự, trạng thái và phiên bản. Tập tuần và tên ca giúp mô tả mẫu lịch, nhưng không đủ để quyết định xung đột. Nghiệm thu tốt phải chứng minh cả hai phía: không bỏ sót lịch giao nhau và không chặn sai những lịch dùng chung tài nguyên ở các thời điểm thực sự tách biệt.

## Tài liệu tham khảo

- **IETF, RFC 5545 — Internet Calendaring and Scheduling Core Object Specification (iCalendar).** Tra cứu `DTSTART`, `DTEND` với mốc kết thúc không bao gồm, `RRULE`, `RDATE`, `EXDATE` và cách biểu diễn sự kiện lặp/ngoại lệ; đây là chuẩn trao đổi lịch, không thay thế quy chế học vụ của trường. https://www.rfc-editor.org/rfc/rfc5545
- **IETF, RFC 7953 — Calendar Availability.** Tra cứu mô hình thời gian sẵn có và quan hệ với thông tin bận/rảnh khi mô tả ràng buộc tài nguyên; dùng để phân biệt một buổi học với khoảng tài nguyên không thể sử dụng. https://www.rfc-editor.org/rfc/rfc7953
- **IANA — Time Zone Database.** Tra cứu định danh và dữ liệu múi giờ khi chuẩn hóa ngày giờ lịch, nhất là khi nhiều cơ sở hoặc hệ thống trao đổi lịch dùng các múi giờ khác nhau; bộ ca này cố định Asia/Ho_Chi_Minh. https://www.iana.org/time-zones

Các nguồn trên hỗ trợ biểu diễn lịch và thời gian. MS-CAL, MS-LICH, MS-REG cùng các chương trình CT-CNTT trong bài là quy tắc mô phỏng, không phải văn bản chính thức của một trường hoặc quy định áp dụng chung.

