# Tiết học, khung giờ, tuần học và lịch lặp

> **Trọng tâm bài học:** Chuyển tiết học, tập tuần và quy tắc lặp thành các buổi có ngày giờ, tài nguyên và người tham dự cụ thể để kiểm chứng được lịch học. **Nguyên tắc cốt lõi:** Chỉ kiểm tra và tính khối lượng trên các buổi còn hiệu lực, theo đúng cơ sở đào tạo, chương trình của khóa và phiên bản chính sách; không dùng nhãn tiết hoặc mẫu lặp thay cho lịch thực tế.

## Mục tiêu học tập

- Phân biệt tiết học, khung giờ chiếm dụng, tuần học, quy tắc lặp và buổi học cụ thể.
- Quy đổi một tập tuần và bảng tiết có phiên bản thành danh sách buổi học có ngày giờ xác định.
- Tính số buổi, số tiết và phần khối lượng còn thiếu sau khi hủy hoặc chuyển một buổi.
- Kiểm chứng giao nhau thời gian, thời gian di chuyển và phạm vi tham dự theo chính sách áp dụng.
- Thiết kế hồ sơ công bố/đổi lịch có phiên bản, liên kết buổi gốc và tiêu chí xác nhận đăng ký trên dữ liệu hiện hành.

## 1. Lịch học là cam kết thời gian, không chỉ là một ô trên thời khóa biểu

Một ô “Thứ Hai, tiết 1–2” chưa đủ để sinh viên biết phải đến lớp vào ngày nào. Cần biết ô đó thuộc kỳ học nào, áp dụng cho những tuần nào, dùng bảng giờ của cơ sở nào, có nghỉ hoặc học bù hay không, và phiên bản lịch nào đang có hiệu lực.

Trong quản lý đào tạo, xếp lịch phải chuyển được kế hoạch giảng dạy thành **các buổi học có ngày giờ cụ thể**, đồng thời bảo đảm phòng, giảng viên và người học có thể tham dự. Bài này tập trung vào bốn thành phần thời gian:

- **Tiết học:** đơn vị tổ chức hoạt động giảng dạy theo quy định của cơ sở đào tạo.
- **Khung giờ:** khoảng thời gian thực tế của một hoặc nhiều tiết.
- **Tuần học:** cách định danh và lựa chọn các tuần trong lịch kỳ học.
- **Lịch lặp:** quy tắc tạo ra nhiều buổi học, có xử lý ngoại lệ.

Sau bài học, người học cần phân tích được một yêu cầu xếp lịch từ dữ liệu học vụ, xác định các buổi thực tế và thiết kế được điều kiện kiểm tra trùng lịch. Không mặc định một tiết luôn là 45 hoặc 50 phút, một kỳ luôn có 15 tuần, hay mọi cơ sở đào tạo đều dùng cùng cách đánh số tuần.

## 2. Phân biệt các đối tượng trước khi gắn lịch

| Đối tượng | Ý nghĩa trong bài toán | Không được đánh đồng với |
|---|---|---|
| Học phần | Đơn vị kiến thức trong chương trình, có mã, tín chỉ và yêu cầu học tập | Một lớp cụ thể hoặc một buổi học |
| Lớp học phần | Đợt tổ chức giảng dạy của học phần, gắn kỳ học, người dạy, sức chứa và lịch | Học phần trong danh mục |
| Kỳ học | Khoảng quản lý đào tạo có lịch năm học, thời hạn đăng ký và các mốc học vụ | Một quy tắc lặp hàng tuần |
| Lần đăng ký | Việc một sinh viên đăng ký một lớp học phần, có trạng thái và lịch sử xử lý | Toàn bộ lịch sử học học phần đó |
| Lần thi | Một lần dự thi/đánh giá được định danh theo quy định áp dụng | Một buổi học hoặc một lần đăng ký mới |
| Quy tắc lịch | Mẫu như “Thứ Hai, tiết 1–2, tuần 1–15” của một hoạt động trong lớp | Toàn bộ buổi học đã được tạo |
| Buổi học thực tế | Một lần diễn ra cụ thể, có ngày, giờ, phòng và trạng thái | Chuỗi quy tắc lặp bất biến |

Ví dụ, học phần Cơ sở dữ liệu `DB201` có thể được mở thành hai lớp `DB201-26A-01` và `DB201-26A-02` trong cùng kỳ. Sinh viên chọn một lớp qua một lần đăng ký. Mỗi lớp có nhiều buổi học; lịch thi cuối kỳ là một nhóm sự kiện riêng.

Một sinh viên học lại có lần đăng ký mới, không sửa lần đăng ký cũ thành “chưa từng học”. Một lần thi lại không tự động tạo lớp học phần học lại. Những khác biệt này quyết định lịch nào phải kiểm tra và đối tượng nào chịu tác động khi đổi lịch.

### Chương trình và chính sách là hai lớp ngữ cảnh khác nhau

- **Chương trình áp dụng cho khóa** xác định học phần phải học, điều kiện tiên quyết, tín chỉ và cách đáp ứng yêu cầu chương trình.
- **Chính sách học vụ** xác định các quy tắc như phạm vi kiểm tra trùng lịch, hạn đổi lớp, điều kiện đăng ký ngoại lệ và cách xử lý thay đổi sau công bố.
- **Lịch kỳ học, bảng tiết và quy định sử dụng cơ sở** xác định ngày, giờ và điều kiện tổ chức thực tế.

Một bảng thời khóa biểu đúng giờ vẫn có thể chứa một lần đăng ký sai chương trình. Ngược lại, sinh viên đủ điều kiện tiên quyết vẫn có thể không đăng ký được vì trùng lịch.

## 3. Tình huống xuyên suốt: một trường và một phiên bản quy định giả định

Các số liệu dưới đây là **dữ liệu học tập giả định**, không phải quy định chung hoặc quy định hiện hành của một trường thật.

**Cơ sở đào tạo:** Trường Minh Hải, cơ sở A và cơ sở B.

**Bối cảnh áp dụng:**

| Thành phần | Giá trị dùng trong tình huống |
|---|---|
| Kỳ học | `2026-2027-HK1` |
| Múi giờ | `Asia/Ho_Chi_Minh` |
| Lịch kỳ học | `CAL-HK1-2026-v1` |
| Tuần 1 | Thứ Hai 07/09/2026 đến hết Chủ nhật 13/09/2026 |
| Tuần 15 | Thứ Hai 14/12/2026 đến hết Chủ nhật 20/12/2026 |
| Cách đánh số | Tuần lịch liên tục, bắt đầu vào Thứ Hai; nghỉ học không làm lùi số tuần |
| Bảng tiết | `BELL-A-2026-v1`, áp dụng tại cơ sở A |
| Chương trình | CNTT khóa K2026, phiên bản `CT-CNTT-K2026-v1` |
| Chính sách học vụ | `HV-MH-2026.1`, dùng cho kỳ và nhóm người học trong tình huống |
| Quy định di chuyển | Cần ít nhất 15 phút giữa hai buổi tại hai cơ sở khác nhau |
| Lịch đóng cửa đặc biệt | Cơ sở A không tổ chức học ngày 12/10/2026 theo lịch nội bộ |

Học phần `DB201` có 3 tín chỉ theo chương trình trên. Kế hoạch của lớp `DB201-26A-01` gồm 30 tiết lý thuyết và 15 tiết thực hành. Đây là khối lượng do chương trình và kế hoạch đào tạo quy định; **không suy ra 45 tiết chỉ bằng phép nhân số tín chỉ**.

Lịch dự kiến:

- Lý thuyết: Thứ Hai, tiết 1–2, tuần 1–15, phòng A201.
- Thực hành: Thứ Năm, tiết 6, tuần 1–15, phòng máy A305.
- Hai hoạt động có thể có giảng viên và yêu cầu phòng khác nhau.
- Trong ví dụ, cùng toàn bộ danh sách sinh viên tham gia cả hai hoạt động; chưa chia nhóm thực hành.

Mọi kết luận số buổi, số tiết và điều kiện bên dưới chỉ có nghĩa khi giữ nguyên bối cảnh này.

## 4. Từ tiết học đến khung giờ thực tế

### 4.1. Bảng tiết cần có phạm vi áp dụng

Trích bảng tiết `BELL-A-2026-v1`:

| Tiết | Bắt đầu | Kết thúc | Số phút giảng dạy |
|---|---|---|---:|
| 1 | 07:30 | 08:20 | 50 |
| 2 | 08:25 | 09:15 | 50 |
| 3 | 09:25 | 10:15 | 50 |
| 4 | 10:20 | 11:10 | 50 |
| 5 | 11:15 | 12:05 | 50 |
| 6 | 13:00 | 13:50 | 50 |

“Tiết 1–2” tương ứng khoảng chiếm dụng 07:30–09:15, nhưng chỉ có 100 phút giảng dạy. Năm phút nghỉ giữa hai tiết không làm thành 105 phút giảng dạy.

Trong tình huống này, phòng và giảng viên được giữ xuyên suốt khoảng 07:30–09:15. Nếu cơ sở cho phép giải phóng phòng trong giờ nghỉ, đó phải là một chính sách khác được mô tả rõ, không phải mặc định của thuật toán.

Một bảng tiết cần tối thiểu:

- Mã cơ sở, mã bảng tiết và phiên bản.
- Phạm vi hiệu lực, loại ngày hoặc loại hoạt động được áp dụng.
- Thứ tự tiết, giờ bắt đầu và kết thúc.
- Quy tắc nghỉ giữa tiết, nghỉ trưa và khoảng chuẩn bị nếu có.
- Đơn vị tính khối lượng giảng dạy.

Hai cơ sở có thể cùng gọi “tiết 1” nhưng giờ bắt đầu khác nhau. Vì vậy, so sánh “tiết 1” với “tiết 2” mà không quy đổi sang thời gian thực có thể bỏ sót xung đột.

### 4.2. Khung giờ không nhất thiết phải bắt nguồn từ tiết

Có hoạt động dùng giờ trực tiếp, chẳng hạn chuyên đề 18:00–20:00 hoặc thực tập tại doanh nghiệp. Khi cho phép kiểu này, cần chỉ rõ:

- Khung giờ là giờ đồng hồ, hay được quy đổi thành một số tiết.
- Quy tắc quy đổi phục vụ tính đủ khối lượng.
- Việc kiểm tra xung đột vẫn dùng khoảng thời gian thực.
- Địa điểm, hình thức học và yêu cầu tham dự đồng thời.

Không dùng phép chia tùy tiện “120 phút / 50 phút” rồi ghi nhận 2,4 tiết nếu cơ sở chưa có quy định tương ứng.

### 4.3. Quy ước biên khoảng thời gian

Có thể biểu diễn một buổi bằng khoảng nửa kín:

```text
[start, end)
Ví dụ: [07:30, 09:15)
```

Hai buổi `[07:30, 09:15)` và `[09:15, 10:05)` không giao nhau về mặt thời gian. Tuy nhiên, chúng vẫn có thể không khả thi nếu cần di chuyển, vệ sinh phòng hoặc chuẩn bị thiết bị.

**Không giao nhau** và **đủ thời gian chuyển tiếp** là hai điều kiện khác nhau.

## 5. Tuần học: cần một lịch có ngày cụ thể

### 5.1. Tuần số mấy phải trả lời được bằng ngày

Theo `CAL-HK1-2026-v1`:

| Tuần | Từ ngày | Đến hết ngày | Thứ Hai của tuần |
|---|---|---|---|
| 1 | 07/09/2026 | 13/09/2026 | 07/09/2026 |
| 2 | 14/09/2026 | 20/09/2026 | 14/09/2026 |
| 6 | 12/10/2026 | 18/10/2026 | 12/10/2026 |
| 8 | 26/10/2026 | 01/11/2026 | 26/10/2026 |
| 15 | 14/12/2026 | 20/12/2026 | 14/12/2026 |

Không lấy số tuần trong năm theo một chuẩn lịch khác để thay cho số tuần học kỳ. “Tuần 1” của kỳ này không phải tuần 1 của năm 2026.

Ở trường giả định, ngày 12/10 nghỉ nhưng tuần 6 vẫn là tuần 6. Buổi Thứ Hai tuần 7 vẫn rơi vào ngày 19/10, không tự lùi hoặc dồn sang ngày khác.

Một cơ sở khác có thể chỉ đánh số các tuần có giảng dạy và bỏ qua một tuần nghỉ dài. Nếu vậy, phải lưu ánh xạ tuần học sang khoảng ngày theo lịch của cơ sở đó. Không dùng cùng một phép tính cho cả hai cách đánh số.

### 5.2. Tập tuần khác với một khoảng ngày

Những biểu diễn sau không tương đương:

- Tuần 1–15: có 15 tuần.
- Tuần lẻ từ 1 đến 15: có 8 tuần, gồm 1, 3, 5, 7, 9, 11, 13, 15.
- Tuần chẵn từ 1 đến 15: có 7 tuần.
- Tuần 1–5 và 7–15: có 14 tuần, loại tuần 6.
- Mọi Thứ Hai từ 07/09 đến 20/12: còn phải kiểm tra các ngày loại trừ.

Nếu học 2 tiết mỗi tuần lẻ, tổng trước ngoại lệ là 16 tiết, không phải 15. Nếu một lớp học tuần lẻ và lớp khác học tuần chẵn, cùng thứ và giờ chưa đủ kết luận hai lớp trùng nhau.

### 5.3. Những loại lịch cần tách biệt

- **Lịch kỳ học:** xác định tuần, giai đoạn học, giai đoạn thi và các mốc.
- **Lịch đóng cửa/nghỉ:** có thể áp dụng cho toàn trường, một cơ sở, một tòa nhà hoặc một nhóm hoạt động.
- **Lịch sử dụng tài nguyên:** bảo trì phòng máy, phòng bị khóa hoặc thời gian giảng viên không nhận lịch.
- **Lịch cá nhân sinh viên:** hợp từ các lớp, nhóm và sự kiện mà sinh viên thực sự phải tham gia.

Một ngày nghỉ của cơ sở A không nhất thiết cấm hoạt động trực tuyến hoặc hoạt động tại cơ sở B. Phạm vi của ngoại lệ phải được mô tả bằng dữ liệu.

## 6. Lịch lặp và buổi học phát sinh là hai tầng dữ liệu

### 6.1. Một quy tắc lặp tối thiểu phải trả lời gì?

Với lớp `DB201-26A-01`, có thể mô tả quy tắc lý thuyết như sau:

```yaml
scheduleRuleId: DB201-26A-01-LT-R1
sectionId: DB201-26A-01
activityType: LECTURE
termId: 2026-2027-HK1
calendarVersion: CAL-HK1-2026-v1
scheduleRevision: 1
timezone: Asia/Ho_Chi_Minh
weekday: MONDAY
weekNumbers: [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15]
periodTableVersion: BELL-A-2026-v1
periodNumbers: [1, 2]
campusId: A
roomId: A201
lecturerId: GV01
participantScope: ALL_SECTION_STUDENTS
```

Đây là ví dụ dữ liệu phân tích, không phải cấu trúc bắt buộc cho mọi hệ thống.

Từ quy tắc trên có thể tạo buổi đầu tiên:

```text
Buổi: OCC-LT-20260907
Nguồn: DB201-26A-01-LT-R1, phiên bản lịch 1
Ngày: 07/09/2026, tuần học 1
Bắt đầu: 07:30
Kết thúc: 09:15
Địa điểm: A201, cơ sở A
Khối lượng dự kiến: 2 tiết lý thuyết
Trạng thái: dự kiến
```

Mỗi buổi có định danh riêng để điểm danh, ghi nhận thực hiện, chuyển phòng hoặc hủy. Không dùng vị trí trong danh sách làm định danh, vì chèn một buổi bù có thể làm thay đổi toàn bộ thứ tự.

### 6.2. Trình tự sinh lịch

1. Chọn đúng lớp học phần, kỳ học, phiên bản lịch kỳ và bảng tiết.
2. Đổi từng tuần được chọn thành ngày tương ứng với thứ của quy tắc.
3. Tạo khung giờ thực tế và gắn tài nguyên, phạm vi người tham dự.
4. Áp dụng ngày nghỉ, đóng cửa và các ngoại lệ được duyệt.
5. Tạo danh sách buổi còn hiệu lực để kiểm tra xung đột.
6. Tính lại khối lượng theo loại hoạt động.
7. Lưu kết quả cùng phiên bản quy tắc và chính sách dùng để kiểm tra.

```mermaid
flowchart TD
    A["Chọn lớp, kỳ và phiên bản lịch kỳ"] --> B["Ánh xạ tập tuần thành ngày cụ thể"]
    B --> C["Quy đổi bảng tiết thành giờ và phạm vi tham dự"]
    C --> D["Áp dụng ngày nghỉ và ngoại lệ đã duyệt"]
    D --> E["Lập tập buổi còn hiệu lực"]
    E --> F["Kiểm tra thời gian, chuyển tiếp và tài nguyên"]
    F --> G{"Đạt ràng buộc và đủ khối lượng?"}
    G -->|Không| H["Trả lỗi theo buổi và sửa kế hoạch"]
    H --> B
    G -->|Có| I["Lưu kết quả cùng phiên bản dùng để kiểm tra"]
```

Không kiểm tra trùng lịch chỉ trên mẫu “Thứ Hai, tiết 1–2” rồi bỏ qua tập tuần. Không sinh lịch không giới hạn thời gian; phải chặn trong phạm vi được phép của kỳ hoặc giai đoạn đào tạo.

### 6.3. Lặp không đồng nghĩa đã diễn ra

Cần tách ít nhất ba đại lượng:

- **Khối lượng theo kế hoạch được phê duyệt:** lớp phải tổ chức bao nhiêu tiết.
- **Khối lượng đã xếp:** tổng số tiết của các buổi còn hiệu lực.
- **Khối lượng đã thực hiện:** số tiết được xác nhận thực sự giảng dạy.

“Đã xếp đủ 45 tiết” không có nghĩa “đã dạy đủ 45 tiết”. Một buổi chưa đến ngày vẫn là khối lượng dự kiến. Một buổi không diễn ra cần được xử lý theo quy trình, không mặc nhiên được tính hoàn thành vì tồn tại trên lịch.

## 7. Ngoại lệ: nghỉ, học bù, chuyển buổi và thay đổi chuỗi

### 7.1. Một buổi nghỉ không làm dịch cả chuỗi

Ngày 12/10/2026 là Thứ Hai tuần 6. Theo lịch đóng cửa của cơ sở A, buổi lý thuyết tại A201 không thể giữ nguyên.

Giả sử nhà trường duyệt chuyển buổi này sang **Thứ Bảy 17/10/2026, tiết 1–2, A201**, vẫn do GV01 giảng dạy và toàn lớp tham gia. Cần kiểm tra ngày bù được phép dùng, tài nguyên và lịch của các bên trước khi công bố.

Bản ghi thay đổi cần thể hiện:

| Thuộc tính | Giá trị |
|---|---|
| Buổi gốc | Buổi lý thuyết ngày 12/10/2026 |
| Tác động lên buổi gốc | Được thay thế, không còn là buổi đang phải tham dự |
| Buổi thay thế | 17/10/2026, 07:30–09:15 |
| Khối lượng chuyển | 2 tiết lý thuyết |
| Liên kết | Buổi mới tham chiếu buổi gốc |
| Lý do | Đóng cửa cơ sở theo lịch nội bộ |
| Căn cứ | Quyết định thay đổi và phiên bản chính sách áp dụng |

Thứ Hai tuần 7 ngày 19/10 vẫn giữ nguyên. Không sửa quy tắc thành “Thứ Bảy hàng tuần”, vì yêu cầu chỉ thay một buổi.

### 7.2. Kiểm chứng số lượng

Trước ngoại lệ:

- Lý thuyết: 15 buổi × 2 tiết = 30 tiết.
- Thực hành: 15 buổi × 1 tiết = 15 tiết.
- Tổng: 30 buổi, 45 tiết, tương đương 2.250 phút giảng dạy theo bảng tiết giả định.

Sau khi bỏ buổi 12/10 và thêm buổi 17/10:

- Lý thuyết: 14 buổi thường + 1 buổi thay thế = 15 buổi, 30 tiết.
- Thực hành: giữ nguyên 15 buổi, 15 tiết.
- Tổng vẫn là 30 buổi, 45 tiết.

Nếu chỉ hủy mà chưa xếp bù, lớp còn 43 tiết được xếp và thiếu 2 tiết lý thuyết. Không bù thiếu lý thuyết bằng cách cộng thêm một tiết thực hành nếu chưa có phê duyệt thay đổi kế hoạch phù hợp.

Nếu hệ thống giữ buổi gốc để lưu vết và thêm buổi mới, số bản ghi có thể tăng lên 31. Tuy nhiên, **chỉ 30 buổi còn hiệu lực** được tính vào lịch tham dự và khối lượng đã xếp.

### 7.3. Các phạm vi sửa lịch phải được phân biệt

- **Chỉ buổi này:** đổi phòng hoặc đổi thời gian của một lần diễn ra.
- **Buổi này và các buổi tương lai:** tách chuỗi tại mốc hiệu lực.
- **Toàn bộ chuỗi chưa thực hiện:** sửa tất cả các buổi tương lai trong phạm vi cho phép.
- **Bổ sung buổi độc lập:** cần xác định đó là học bù, tăng cường hay thay đổi khối lượng.

Buổi đã dạy và có điểm danh không được âm thầm tái sinh theo quy tắc mới rồi mất lịch sử. Lịch sử phải phản ánh điều đã xảy ra; thay đổi tương lai là một phiên bản khác.

## 8. Kiểm tra trùng lịch phải dựa trên các buổi còn hiệu lực

### 8.1. Điều kiện giao nhau cơ bản

Hai khoảng thời gian A và B giao nhau khi:

```text
A.start < B.end
và
B.start < A.end
```

Công thức chỉ có ý nghĩa sau khi đã xác định đúng ngày, múi giờ và phạm vi người/tài nguyên. Với lịch nhiều tuần, cần tìm ít nhất một cặp buổi có giao nhau thực sự.

Ví dụ:

| Trường hợp | Kết luận trong tình huống |
|---|---|
| Cùng phòng, cùng ngày, 07:30–09:15 và 08:25–10:15 | Xung đột sử dụng phòng |
| Cùng giảng viên, hai phòng khác nhau, cùng thời gian | Xung đột giảng viên |
| Hai lớp cùng thứ và giờ nhưng tập tuần không giao nhau | Không trùng về thời gian |
| Cùng giờ, khác phòng, khác giảng viên, không có người học chung | Không mặc nhiên xung đột |
| Một lớp trực tuyến đồng bộ trùng lớp trực tiếp của sinh viên | Vẫn xung đột tham dự |
| Tài liệu tự học không có yêu cầu tham dự vào giờ cố định | Không tự tạo khối thời gian đồng bộ |

Một phòng có thể không trùng lịch nhưng không đủ máy tính hoặc không phù hợp hoạt động. Đây là điều kiện khả dụng riêng, không phải một dạng giao nhau thời gian.

### 8.2. Xung đột chuyển tiếp

Lớp DB201 kết thúc lý thuyết lúc 09:15 tại cơ sở A. Một lớp khác bắt đầu tiết 3 lúc 09:25 tại cơ sở B.

- Hai khoảng không giao nhau.
- Khoảng chuyển tiếp chỉ có 10 phút.
- Chính sách tình huống yêu cầu ít nhất 15 phút giữa hai cơ sở.
- Kết luận: không đủ điều kiện di chuyển, dù màn hình có thể hiển thị hai ô không chồng nhau.

Nếu cả hai buổi ở cùng cơ sở, quy tắc di chuyển giữa cơ sở không áp dụng; vẫn phải kiểm tra các ràng buộc chuyển phòng cụ thể nếu có.

Không cộng 15 phút vào tất cả các buổi một cách mù quáng. Thời gian đệm phải theo cặp địa điểm, loại hoạt động hoặc quy định cụ thể.

### 8.3. Phạm vi người học khi có nhóm thực hành

Nếu lớp học phần chia nhóm thực hành, lịch của sinh viên là:

```text
Các buổi chung của lớp
+ các buổi của nhóm sinh viên được phân
+ các sự kiện khác mà sinh viên bắt buộc tham dự
```

Không bắt mỗi sinh viên chịu cả lịch của mọi nhóm thực hành. Ngược lại, nếu giảng viên phụ trách hai nhóm, vẫn phải kiểm tra cả hai nhóm đối với giảng viên đó.

Khi chưa phân nhóm, có thể chưa đủ dữ liệu kết luận sinh viên không trùng lịch. Cần quy định rõ việc đăng ký giữ chỗ nhóm, phân nhóm trước xác nhận hay trạng thái chờ phân nhóm.

### 8.4. Lịch thi là nguồn ràng buộc riêng

Lịch thi có thể xung đột với lịch học, lịch thi khác hoặc thời gian không được tổ chức. Cơ sở cần quy định cách ưu tiên và xử lý. Không coi một buổi thi là một buổi học để tự cộng vào 45 tiết trong tình huống.

Kết quả kiểm tra lịch cần chỉ ra đối tượng, buổi và quy định bị vi phạm. Thông báo “trùng tiết” mà không có ngày cụ thể rất khó xử lý khi chỉ một tuần trong chuỗi có xung đột.

## 9. Gắn kiểm tra lịch với đăng ký học phần và chương trình áp dụng

Theo `CT-CNTT-K2026-v1`, giả sử DB201 yêu cầu hoàn thành `LP101` trước khi đăng ký. Chính sách `HV-MH-2026.1` quy định chỉ xét các kết quả đã có hiệu lực tại thời điểm quyết định đăng ký.

Việc xác nhận một lần đăng ký cần tách các nhóm kiểm tra:

1. Học phần có thuộc hoặc được chấp thuận trong chương trình áp dụng cho sinh viên không?
2. Điều kiện tiên quyết đã được đáp ứng bằng kết quả có hiệu lực chưa?
3. Lớp có đang nhận đăng ký và còn suất hợp lệ không?
4. Các buổi sinh viên phải tham dự có xung đột với lịch đang có hiệu lực không?
5. Có vi phạm thời gian di chuyển hoặc quy tắc khác của chính sách áp dụng không?

Không dùng chương trình mới nhất của trường để kiểm tra mọi khóa. Sinh viên K2025 học lại cùng lớp với K2026 vẫn cần được đánh giá theo chương trình thực sự áp dụng cho mình và quy định chuyển đổi nếu có.

### Các trường hợp dễ sai

| Trường hợp | Ý nghĩa đối với kiểm tra và quyết định |
|---|---|
| Học lại DB201 | Tạo lần đăng ký mới; kiểm tra lịch hiện tại, không xóa kết quả hoặc lịch sử lần cũ |
| Đang phúc khảo LP101 | Yêu cầu phúc khảo chưa đồng nghĩa đã đạt tiên quyết |
| Đã có kết quả phúc khảo mới có hiệu lực | Đánh giá lại điều kiện theo kết quả và thời điểm hiệu lực được phép dùng |
| Đã được công nhận tín chỉ LP101 | Dùng quyết định công nhận có hiệu lực và ánh xạ tương đương áp dụng cho chương trình |
| Mới nộp hồ sơ công nhận tín chỉ | Không tự coi điều kiện đã được đáp ứng |
| Sinh viên ở danh sách chờ | Không đồng nghĩa đã có lần đăng ký được xác nhận hoặc đã chiếm suất chính thức |

Những quyết định học vụ trên không sửa công thức giao nhau thời gian. Chúng quyết định sinh viên có được đi tiếp đến bước xác nhận đăng ký hay không.

### Tranh suất cuối và lịch thay đổi đồng thời

Giả sử lớp chỉ còn một suất, hai sinh viên cùng gửi yêu cầu khi đang xem lịch phiên bản 3.

- Cả hai có thể nhìn thấy một suất trước khi xác nhận.
- Chỉ một yêu cầu được giữ suất bằng thao tác nhất quán trên dữ liệu hiện hành.
- Yêu cầu còn lại phải được trả kết quả hết chỗ hoặc vào danh sách chờ theo chính sách, không xác nhận vượt sức chứa.
- Nếu lịch đã chuyển sang phiên bản 4, việc “không trùng lịch” được tính từ phiên bản 3 có thể đã hết giá trị.
- Tại bước xác nhận, cần kiểm tra hoặc xác thực lại phiên bản lịch, lịch đăng ký của sinh viên và điều kiện học vụ liên quan.

Khi một suất được nhường cho danh sách chờ, cần kiểm tra lại lịch và điều kiện của người được mời. Người đó có thể đã đăng ký một lớp khác trong thời gian chờ. Thứ tự được mời, thời hạn nhận suất và quyền bỏ qua một người không còn đủ điều kiện phải thuộc chính sách cụ thể.

## 10. Công bố và thay đổi lịch là một quy trình có phiên bản

Một cách mô hình hóa trạng thái:

```mermaid
flowchart LR
    A["Lịch nháp"] --> B["Kiểm tra các buổi và dữ liệu liên quan"]
    B --> C{"Đạt và dữ liệu vẫn hiện hành?"}
    C -->|Không| A
    C -->|Có| D["Công bố phiên bản đầu"]
    D --> E["Đề xuất thay đổi có phạm vi và lý do"]
    E --> F["Phân tích ảnh hưởng và kiểm tra lại"]
    F --> G{"Được duyệt và không còn lỗi chặn?"}
    G -->|Không| E
    G -->|Có| H["Công bố phiên bản mới và thông báo phần thay đổi"]
```

“Đã kiểm tra” không nên có giá trị vô thời hạn. Nếu phòng bị khóa hoặc lịch lớp khác thay đổi trước lúc công bố, cần xác thực lại các dữ liệu liên quan.

### Trước công bố

- Xác nhận quy tắc lặp sinh đúng ngày và đúng số tiết theo loại hoạt động.
- Không có buổi ngoài phạm vi được cho phép.
- Kiểm tra phòng, giảng viên, nhóm sinh viên đã biết và ngày đóng cửa.
- Nêu rõ ràng buộc chưa thể đánh giá vì chưa đủ dữ liệu.
- Kiểm tra các dữ liệu dùng để đánh giá chưa bị thay đổi từ lúc kiểm tra.

### Sau công bố

- Mỗi thay đổi có phạm vi, người phê duyệt, lý do và phiên bản hiệu lực.
- Phân tích ảnh hưởng trên sinh viên đã đăng ký, danh sách chờ, phòng và giảng viên.
- Không tự hủy đăng ký của sinh viên chỉ vì nhà trường đổi lịch làm phát sinh xung đột.
- Tùy chính sách, có thể cần phương án đổi lớp, đổi nhóm hoặc chấp thuận ngoại lệ; phải lưu quyết định.
- Thông báo phải nói rõ buổi nào đổi, thời gian cũ, thời gian mới và phần nào giữ nguyên.
- Ghi nhận việc gửi thông báo, nhưng không đánh đồng “đã gửi” với “người nhận đã đọc”.

Lịch phục vụ điểm danh và thông báo cần cùng tham chiếu phiên bản đang có hiệu lực. Nếu màn hình lịch đã đổi nhưng danh sách điểm danh vẫn theo buổi gốc, kết quả vận hành sẽ không nhất quán.

## 11. Dữ liệu cần có để giải thích một kết quả kiểm tra

Không cần lưu mọi thứ trong một bảng. Tuy nhiên, khi bị hỏi “vì sao không đăng ký được?”, hệ thống phải truy ra được:

| Nhóm dữ liệu | Nội dung cần xác định |
|---|---|
| Phạm vi học vụ | Cơ sở đào tạo, sinh viên, khóa, chương trình áp dụng, kỳ học |
| Quy định | Mã và phiên bản chính sách, lịch kỳ học, bảng tiết |
| Quy tắc lịch | Lớp học phần, hoạt động, thứ, tập tuần, tiết hoặc giờ |
| Buổi cụ thể | Ngày, giờ bắt đầu/kết thúc, trạng thái, nguồn sinh |
| Tài nguyên | Phòng, cơ sở, giảng viên và yêu cầu đặc thù |
| Người tham dự | Toàn lớp hay nhóm nào, lần đăng ký nào đang có hiệu lực |
| Ngoại lệ | Buổi gốc, buổi thay thế, phạm vi sửa và căn cứ phê duyệt |
| Kết quả kiểm tra | Loại lỗi, các buổi liên quan, dữ liệu và phiên bản đã dùng |
| Lịch sử | Người thay đổi, thời điểm ghi nhận, thời điểm có hiệu lực |

Nên phân biệt **thời điểm ghi nhận thay đổi** với **thời điểm thay đổi có hiệu lực**. Ví dụ, ngày 01/10 ghi nhận quyết định đổi một buổi diễn ra ngày 17/10 không có nghĩa ngày 01/10 là ngày học mới.

Một thông báo lỗi hữu ích:

> Không thể xác nhận đăng ký: ngày 19/10/2026, DB201 kết thúc lúc 09:15 tại cơ sở A, còn MA202 bắt đầu lúc 09:25 tại cơ sở B. Khoảng di chuyển 10 phút thấp hơn mức 15 phút của HV-MH-2026.1.

Thông báo cho sinh viên không cần lộ danh sách người học khác. Thông tin phòng hoặc giảng viên bị xung đột chỉ hiển thị theo quyền và nhu cầu xử lý.

## Sản phẩm mẫu: hồ sơ công bố lịch có một buổi thay thế

### Đầu vào và đường đi đầu-cuối

Phòng đào tạo Trường Minh Hải cần công bố lịch của `DB201-26A-01` trong kỳ `2026-2027-HK1`, dùng nguyên lịch kỳ, bảng tiết, chương trình K2026 và chính sách ở mục 3. Hai quy tắc ban đầu là lý thuyết Thứ Hai tiết 1–2 và thực hành Thứ Năm tiết 6, cùng tuần 1–15. Ngày 12/10 cơ sở A đóng cửa; yêu cầu được duyệt là chuyển **chỉ buổi lý thuyết đó** sang 17/10, giữ nguyên thời gian, phòng và khối lượng.

**Giả định bổ sung riêng cho sản phẩm mẫu:** GV02 phụ trách thực hành; GV01, GV02, A201 và A305 đều khả dụng tại các buổi trong bảng đầu ra. Ngày bù nằm trong phạm vi được phép của lịch kỳ, không có xung đột khác với các nhóm sinh viên đã biết. Người có thẩm quyền đã duyệt thay đổi với mã `CHG-DB201-01`. Đây là dữ kiện để hoàn thiện ca mẫu, không suy ra tài nguyên luôn khả dụng trong thực tế.

Quy trình xử lý: tạo 30 buổi theo hai quy tắc → đánh dấu buổi 12/10 được thay thế → tạo buổi 17/10 liên kết nguồn → kiểm tra tài nguyên, phạm vi người học và khối lượng → xác thực lại các phiên bản liên quan → công bố phiên bản lịch 2. Không có thay đổi nào đối với học phần, tín chỉ, lần đăng ký cũ hoặc lần thi.

### Đầu ra hoàn chỉnh của hồ sơ

Hồ sơ mang lớp `DB201-26A-01`, múi giờ `Asia/Ho_Chi_Minh`, lịch kỳ `CAL-HK1-2026-v1`, bảng tiết `BELL-A-2026-v1`, chương trình `CT-CNTT-K2026-v1`, chính sách `HV-MH-2026.1` và phiên bản lịch 2. Toàn bộ sinh viên của lớp dự cả hai hoạt động. Bảng dưới liệt kê **toàn bộ 30 buổi còn hiệu lực**, không phải mẫu rút gọn; tất cả ngày thuộc năm 2026.

| Tuần nguồn | Ngày lý thuyết: 07:30–09:15, A201, GV01, 2 tiết | Ngày thực hành: 13:00–13:50, A305, GV02, 1 tiết |
|---|---|---|
| 1 | 07/09 | 10/09 |
| 2 | 14/09 | 17/09 |
| 3 | 21/09 | 24/09 |
| 4 | 28/09 | 01/10 |
| 5 | 05/10 | 08/10 |
| 6 | **17/10, Thứ Bảy, thay cho 12/10** | 15/10 |
| 7 | 19/10 | 22/10 |
| 8 | 26/10 | 29/10 |
| 9 | 02/11 | 05/11 |
| 10 | 09/11 | 12/11 |
| 11 | 16/11 | 19/11 |
| 12 | 23/11 | 26/11 |
| 13 | 30/11 | 03/12 |
| 14 | 07/12 | 10/12 |
| 15 | 14/12 | 17/12 |

Buổi lý thuyết giữ ID dạng `OCC-LT-YYYYMMDD`, buổi thực hành dùng `OCC-TH-YYYYMMDD`; mỗi ID giữ nguyên sau khi tạo. Buổi gốc `OCC-LT-20261012` được lưu với trạng thái `REPLACED`, không được tính tham dự; buổi mới `OCC-LT-20261017` có `replacesOccurrenceId: OCC-LT-20261012`, tham chiếu `CHG-DB201-01` và giữ tuần nguồn 6. “Tuần nguồn” phục vụ truy vết, còn kiểm tra xung đột dùng ngày diễn ra thực tế.

**Biên bản kiểm chứng dự kiến:** 15 buổi lý thuyết = 30 tiết; 15 buổi thực hành = 15 tiết; tổng 30 buổi còn hiệu lực = 45 tiết = 2.250 phút giảng dạy. Kho bản ghi có 31 buổi nếu giữ buổi gốc. Các kiểm tra tài nguyên đạt theo giả định bổ sung; đây chưa phải kết luận mọi sinh viên đều đủ điều kiện đăng ký, vì tiên quyết, lịch cá nhân và suất vẫn phải được kiểm tra tại thời điểm xác nhận.

| Mã | Quy tắc nghiệm thu Given–When–Then |
|---|---|
| AC1 | **Given** hai quy tắc tuần 1–15 và đúng bảng tiết, **When** sinh lịch trước ngoại lệ, **Then** có 15 buổi lý thuyết và 15 buổi thực hành với giờ đúng theo loại hoạt động. |
| AC2 | **Given** thay đổi `CHG-DB201-01` đã duyệt, **When** áp dụng phiên bản 2, **Then** không còn nghĩa vụ tham dự ngày 12/10 và chỉ có một buổi thay thế 17/10, tổng vẫn 45 tiết. |
| AC3 | **Given** yêu cầu chỉ chuyển một buổi, **When** xem tuần 7, **Then** lý thuyết vẫn diễn ra ngày 19/10 lúc 07:30–09:15 tại A201; không đổi cả chuỗi sang Thứ Bảy. |
| AC4 | **Given** các kiểm tra đạt trên bộ phiên bản đã ghi, **When** công bố và các dữ liệu liên quan vẫn hiện hành, **Then** lịch tham dự, điểm danh và thông báo cùng tham chiếu phiên bản 2. Nếu dữ liệu đã đổi, phải kiểm tra lại trước công bố. |
| AC5 | **Given** SV01 đã đăng ký MA202 Thứ Hai 09:25–10:15 ở B và đủ tiên quyết, **When** xin đăng ký DB201, **Then** từ chối vì ngày 19/10 chỉ có 10 phút chuyển A sang B, dưới mức 15 phút của `HV-MH-2026.1`; không gán lỗi tiên quyết. |

Nội dung thông báo mẫu cho lớp: “DB201-26A-01, hoạt động lý thuyết: buổi 12/10/2026 lúc 07:30–09:15 tại A201 được thay bằng buổi 17/10/2026 lúc 07:30–09:15 tại A201 do đóng cửa cơ sở A. Lịch phiên bản 2 có hiệu lực khi công bố; các buổi khác, gồm buổi 19/10, giữ nguyên. Tham chiếu thay đổi CHG-DB201-01.” Hệ thống lưu người duyệt, thời điểm công bố và kết quả gửi; thông báo không tiết lộ lịch cá nhân của SV01.

### Vì sao chọn thiết kế này và xử lý biên

1. **Tách quy tắc với buổi:** quy tắc biểu đạt ý định lặp, còn ID buổi hỗ trợ điểm danh và chuyển đúng một lần diễn ra. Sửa mẫu thành Thứ Bảy sẽ làm sai 14 buổi lý thuyết còn lại.
2. **Giữ buổi gốc và liên kết thay thế:** bảo toàn quyết định đã công bố và cho phép giải thích chênh lệch 31 bản ghi/30 buổi còn hiệu lực. Nếu xóa gốc, việc đối chiếu thông báo và điểm danh cũ mất căn cứ.
3. **Tách khối lượng với chiếm dụng:** 2 tiết lý thuyết là 100 phút giảng dạy nhưng phòng được giữ 105 phút. Một phép cộng thời lượng duy nhất sẽ làm sai ít nhất một mục đích kiểm tra.
4. **Tách công bố lịch khỏi xác nhận đăng ký:** lịch lớp khả thi không bảo đảm SV01 không xung đột. Khi nhận suất cuối hoặc chuyển người từ danh sách chờ, phải dùng lịch và điều kiện học vụ hiện hành của từng sinh viên.

**Nhánh ngoại lệ:** Nếu GV01 có buổi khác giao nhau ngày 17/10, hồ sơ chưa được công bố như bảng trên. Buổi 12/10 vẫn không thể tổ chức vì đóng cửa; phương án chưa có bù khả thi chỉ xếp được 43 tiết, thiếu 2 tiết lý thuyết. Phòng đào tạo phải chọn phương án bù khác, kiểm tra lại và duyệt lại trước công bố, không giữ cả hai buổi để “đủ 45 tiết”. Nếu phiên bản lịch hoặc khả dụng của phòng đổi giữa kiểm tra và công bố, kết quả cũ hết giá trị và quay về kiểm tra; không âm thầm gộp dữ liệu từ hai phiên bản.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| So sánh “tiết 1” ở A với “tiết 2” ở B mà không có giờ | Nhãn tiết không phải thời gian toàn trường; có thể bỏ sót hai buổi giao nhau | Gắn mã/phiên bản bảng tiết và cơ sở rồi quy đổi sang ngày giờ thực trước so sánh. |
| Tự lùi số tuần sau ngày nghỉ 12/10 | Nhầm tuần lịch liên tục với tuần có giảng dạy; làm sai các buổi sau nghỉ | Sai: tuần 7 chuyển sang 26/10 → Đúng: tuần 7 vẫn bắt đầu 19/10 theo `CAL-HK1-2026-v1`. |
| Đổi quy tắc cả chuỗi sang Thứ Bảy để bù một buổi | Mất phạm vi thay đổi; sinh viên thấy mọi tuần cùng đổi | Giữ quy tắc gốc, đánh dấu riêng 12/10 được thay thế, tạo buổi 17/10 liên kết nguồn và kiểm tra buổi mới. |
| Cộng 31 bản ghi thành 47 tiết sau khi thêm buổi bù | Không lọc trạng thái; tính kép cả buổi gốc lẫn thay thế | Chỉ cộng buổi còn hiệu lực theo loại hoạt động: 15 buổi lý thuyết + 15 thực hành = 45 tiết. |
| Kết luận hợp lệ vì hai khoảng không chồng nhau | Bỏ qua khả năng di chuyển; SV01 chỉ có 10 phút giữa A và B | Tách kiểm tra chuyển tiếp theo cặp cơ sở; trả ngày 19/10, 10 phút hiện có và mức tối thiểu 15 phút cần đạt. |
| Kiểm tra mọi nhóm thực hành cho mọi sinh viên | Nhầm lịch toàn lớp với lịch nhóm; chặn nhầm lần đăng ký | Lấy buổi chung cộng đúng nhóm được phân; nếu chưa biết nhóm thì trả trạng thái chưa đủ dữ kiện theo chính sách, không tự kết luận đạt. |
| Dùng kết quả xem lịch phiên bản 3 để xác nhận ở phiên bản 4 | Dữ liệu kiểm tra đã cũ; có thể vừa trùng lịch vừa vượt suất cuối | Xác thực lại phiên bản lịch, đăng ký cá nhân, điều kiện có hiệu lực và suất trong bước xác nhận nhất quán; yêu cầu còn lại nhận kết quả hết chỗ/chờ theo chính sách. |

## Bài thực hành

Giữ nguyên toàn bộ dữ kiện của Trường Minh Hải trong bài. Giả sử SV01 thuộc K2026, đã hoàn thành LP101 theo kết quả có hiệu lực và đang có một lần đăng ký được xác nhận vào MA202.

**Dữ kiện bổ sung:**

- MA202 học Thứ Hai, 09:25–10:15, cơ sở B, các tuần 1–15.
- DB201 dùng lịch đã chuyển buổi 12/10 sang 17/10 như mục 7.
- SV01 không có lịch khác vào ngày 17/10.
- Phòng A201 và GV01 đều khả dụng vào ngày bù.
- Theo `HV-MH-2026.1`, kiểm tra bắt buộc cả giao nhau thời gian và di chuyển; không có miễn trừ cho SV01.
- Lớp DB201 còn đúng một suất. SV02 cũng đủ điều kiện và không có xung đột.
- Cơ chế danh sách chờ của tình huống chỉ ghi nhận chờ, chưa giữ suất và chưa xác nhận đăng ký.

Các bài dưới là các ca độc lập cùng dùng bối cảnh trên; biến thể trong một bài không làm thay đổi đầu vào của bài khác.

### Bài 1 — Quy đổi tuần và khối lượng

**Đầu vào:** DB201 có 15 buổi lý thuyết × 2 tiết và 15 buổi thực hành × 1 tiết; chỉ buổi lý thuyết 12/10 được chuyển sang 17/10, các buổi khác giữ nguyên. Tuần 1 bắt đầu 07/09 và nghỉ không làm lùi số tuần.

**Đầu ra:** Lập bảng số buổi/số tiết còn hiệu lực theo từng hoạt động sau thay đổi; nêu phần thiếu nếu chưa xếp bù. Ghi ngày lý thuyết tuần 6, tuần 7 và liên kết cần giữ giữa buổi gốc với buổi thay thế.

### Bài 2 — Kiểm tra giao nhau và chuyển tiếp

**Đầu vào:** SV01 đã đạt LP101, có MA202 Thứ Hai 09:25–10:15 tại B tuần 1–15; DB201 lý thuyết 07:30–09:15 tại A, đã chuyển riêng buổi 12/10 sang 17/10. Chính sách yêu cầu ít nhất 15 phút giữa hai cơ sở và không có miễn trừ; không có xung đột khác.

**Đầu ra:** Kết luận SV01 có đủ điều kiện lịch để xác nhận DB201 không, chỉ ra ngày cụ thể và phép tính. Sau đó đánh giá **biến thể riêng**: MA202 ở A, không có yêu cầu chuyển tiếp nào khác; giải thích vì sao kết luận thay đổi hoặc không đổi.

### Bài 3 — Suất cuối và dữ liệu hiện hành

**Đầu vào:** DB201 còn một suất; SV01 có lịch MA202 tại B như dữ kiện gốc; SV02 đủ điều kiện, không xung đột. Cả hai gửi yêu cầu cùng lúc. Danh sách chờ chỉ ghi nhận chờ, không giữ suất. **Biến thể riêng:** MA202 chuyển sang A, không có ràng buộc chuyển tiếp khác, nên cả hai đủ điều kiện; màn hình đang hiển thị lịch phiên bản 3 nhưng trước xác nhận đã có phiên bản 4.

**Đầu ra:** Viết hai dòng quyết định cho ca gốc và biến thể: ai có thể được xác nhận, số xác nhận tối đa, cách xử lý yêu cầu còn lại và những dữ liệu phải kiểm tra lại. Không tự đặt thứ tự ưu tiên khi chính sách chưa cung cấp.

### Bài 4 — Ngoại lệ không làm đổi chuỗi

**Đầu vào:** Quy tắc lý thuyết ghi “Thứ Hai, tiết 1–2, tuần 1–15”; thay đổi đã duyệt chỉ chuyển buổi 12/10 sang 17/10. Bản xuất lịch mới chỉ giữ quy tắc lặp, bỏ mọi ngoại lệ; buổi gốc vẫn có dữ liệu lưu vết.

**Đầu ra:** Chỉ ra ít nhất ba sai lệch mà bản xuất này có thể gây ra. Đề xuất tập dữ liệu tối thiểu để lịch tham dự và kiểm tra xung đột khôi phục đúng buổi thay thế, không tính kép hoặc dịch các tuần sau.

### Bài 5 — Thiết kế công bố và thông báo đổi lịch

**Đầu vào:** `CHG-DB201-01` đã duyệt chuyển 12/10 sang 17/10, vẫn 07:30–09:15, A201, GV01; phiên bản lịch 2. Phòng đào tạo chuẩn bị công bố cho sinh viên đã đăng ký. Kiểm tra tài nguyên ban đầu đạt, nhưng chưa biết có dữ liệu liên quan đổi giữa kiểm tra và công bố hay không.

**Đầu ra:** Soạn thông báo ngắn đủ buổi cũ/mới, phạm vi và hiệu lực. Viết ba tiêu chí nghiệm thu cho việc công bố phiên bản, giữ lịch sử và thông báo; có ít nhất một tiêu chí xử lý dữ liệu đổi sau kiểm tra. Không đưa lịch cá nhân hay danh sách người học khác vào thông báo chung.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Bài 1:** Sau thay đổi có 15 buổi lý thuyết/30 tiết và 15 buổi thực hành/15 tiết, tổng 30 buổi còn hiệu lực/45 tiết. Nếu bỏ buổi 12/10 mà chưa bù, còn 43 tiết, thiếu 2 tiết lý thuyết, không phải thiếu 2 tiết bất kỳ. Lý thuyết tuần nguồn 6 chuyển sang Thứ Bảy 17/10; tuần 7 vẫn là Thứ Hai 19/10 vì lịch đánh số tuần liên tục. Buổi mới phải tham chiếu buổi gốc 12/10; buổi gốc giữ lịch sử nhưng không còn tính vào tham dự hoặc khối lượng đang xếp.
2. **Bài 2:** SV01 không đủ điều kiện theo ca gốc: ngày 19/10, DB201 kết thúc 09:15 tại A, MA202 bắt đầu 09:25 tại B, khoảng trống chỉ 10 phút < 15 phút. Những tuần Thứ Hai còn lịch chung cũng phải kiểm tra; ngày bù không xung đột không xóa các vi phạm đó. Với biến thể MA202 ở A và đã loại trừ mọi yêu cầu chuyển tiếp khác, hai khoảng không giao nhau và không còn vi phạm di chuyển giữa cơ sở, nên cặp buổi này không ngăn đăng ký.
3. **Bài 3:** Ca gốc: chỉ SV02 có thể được xác nhận, tối đa một yêu cầu nếu suất vẫn còn lúc xử lý; SV01 nhận lỗi lịch, không được xác nhận chỉ vì gửi trước. Biến thể: tối đa một trong hai được xác nhận, không đủ dữ kiện chỉ tên người thắng. Trước quyết định phải kiểm tra lại phiên bản 4, lịch cá nhân hiện hành, kết quả tiên quyết có hiệu lực, quyền đăng ký và suất; sau đó giữ suất/xác nhận nhất quán để không vượt sức chứa. Yêu cầu hợp lệ còn lại nhận kết quả hết chỗ hoặc đề nghị ghi vào danh sách chờ theo chính sách, không bị ngầm xác nhận và không chiếm suất. Kết quả trên phiên bản 3 chưa đủ vì lịch có thể đã thay đổi.
4. **Bài 4:** Bản xuất có thể hiển thị nhầm phải học 12/10, bỏ sót buổi 17/10 và bỏ sót xung đột ở ngày bù; nếu cộng cả bản ghi cũ lẫn mới còn tính kép khối lượng. Cần xuất hoặc dựng được tập buổi còn hiệu lực gồm ID, nguồn quy tắc/phiên bản, ngày giờ/múi giờ, phòng/cơ sở, phạm vi tham dự, số tiết/loại hoạt động, trạng thái và liên kết thay thế đã duyệt. Quy tắc và ngoại lệ phải cùng phiên bản; tuần 7 vẫn 19/10. Như vậy có thể truy vết nguồn mà không biến lịch sử thành nghĩa vụ tham dự hiện tại.
5. **Bài 5:** Thông báo có thể dùng nội dung mẫu của hồ sơ: lớp và hoạt động; buổi 12/10/2026 07:30–09:15 A201 được thay bằng 17/10/2026 07:30–09:15 A201 do đóng cửa cơ sở; phiên bản 2 có hiệu lực khi công bố; các buổi khác giữ nguyên; tham chiếu `CHG-DB201-01`. Ba tiêu chí: (a) Nếu dữ liệu liên quan đã đổi sau kiểm tra thì không công bố từ kết quả cũ, phải kiểm tra lại; nếu vẫn hiện hành và được duyệt thì lịch tham dự/điểm danh cùng dùng phiên bản 2. (b) Sau công bố, buổi 12/10 còn lịch sử và liên kết nhưng không còn tính tham dự; buổi 17/10 chỉ được tính một lần. (c) Thông báo chứa đầy đủ thay đổi và ghi kết quả gửi theo người nhận, không suy ra “đã đọc” từ “đã gửi”, không lộ lịch cá nhân. Các tiêu chí này kiểm soát cả tính đúng lịch lẫn khả năng giải thích khi có khiếu nại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một nhãn “Thứ Hai, tiết 1–2” chưa đủ để quyết định hai lớp trùng lịch?
2. Khoảng chiếm dụng 07:30–09:15 có phải 105 phút giảng dạy không? Khi nào cần tách hai đại lượng này?
3. Vì sao có thể có 31 bản ghi buổi học nhưng chỉ 30 buổi còn hiệu lực? Lưu buổi gốc có đồng nghĩa phải tham dự không?
4. Một sinh viên học lại DB201 nhưng chỉ dự thi lại một học phần khác: hai tình huống tạo đối tượng và ràng buộc lịch khác nhau như thế nào?
5. Một yêu cầu phúc khảo LP101 đang xử lý và một quyết định công nhận LP101 đã có hiệu lực có vai trò gì khi xét tiên quyết DB201 của K2026?
6. Vì sao sinh viên ở danh sách chờ phải được kiểm tra lại điều kiện và lịch khi có suất, dù đã hợp lệ lúc vào chờ?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Câu 1:** Còn thiếu kỳ học, tập tuần, bảng tiết theo cơ sở, múi giờ và ngoại lệ. Hai lớp cùng nhãn có thể học tuần lẻ/chẵn khác nhau, hoặc một buổi đã đổi ngày; phải so các buổi thực tế và đúng tài nguyên/người tham dự.
2. **Câu 2:** Không. Theo bảng tiết tình huống chỉ có 100 phút giảng dạy, còn khoảng giữ phòng/giảng viên là 105 phút gồm nghỉ. Tính khối lượng dùng phút giảng dạy; kiểm tra khả dụng dùng khoảng chiếm dụng theo chính sách, nên không thể dùng lẫn.
3. **Câu 3:** Khi lưu buổi gốc được thay thế và thêm buổi mới, kho dữ liệu tăng một bản ghi. Trạng thái quyết định buổi nào còn hiệu lực; giữ bản ghi phục vụ truy vết không tạo nghĩa vụ tham dự hay tiết được tính thêm.
4. **Câu 4:** Học lại tạo lần đăng ký mới vào lớp học phần và kiểm tra lịch tham dự của lớp đó. Thi lại tạo lần thi theo chính sách, kiểm tra lịch thi như nguồn ràng buộc riêng, không mặc nhiên sinh đăng ký học lại hoặc cộng tiết học. Lịch sử cũ của cả hai vẫn được giữ.
5. **Câu 5:** Phúc khảo đang xử lý chưa chứng minh đạt LP101. Quyết định công nhận đã có hiệu lực chỉ được dùng nếu ánh xạ tương đương đáp ứng `CT-CNTT-K2026-v1` và chính sách `HV-MH-2026.1` cho phép; vì xét theo kết quả có hiệu lực, không theo sự tồn tại của hồ sơ yêu cầu.
6. **Câu 6:** Trong thời gian chờ, sinh viên có thể đăng ký lớp khác, lịch lớp có thể đổi hoặc kết quả học vụ có hiệu lực mới. Hơn nữa, chờ không giữ suất trong tình huống này; phải kiểm tra lại và xác nhận nhất quán trên dữ liệu hiện hành mới tránh xung đột hoặc vượt sức chứa.

</details>

## 13. Các tiêu chí nghiệm thu quan trọng

| Ca kiểm chứng | Kết quả mong đợi |
|---|---|
| Sinh lịch lý thuyết tuần 1–15, chưa áp dụng ngoại lệ | 15 buổi, 30 tiết |
| Chọn tuần lẻ 1–15, mỗi buổi 2 tiết | 8 buổi, 16 tiết trước ngoại lệ |
| Hai quy tắc cùng phòng/giờ nhưng một quy tắc tuần lẻ, một quy tắc tuần chẵn | Không báo trùng nếu không có buổi cụ thể giao nhau |
| Hủy buổi 12/10 và chưa có bù | Không còn buổi phải tham dự ngày đó; phát hiện thiếu 2 tiết lý thuyết |
| Thêm buổi thay thế 17/10 có liên kết nguồn | Đủ lại 30 tiết lý thuyết, không tính kép buổi gốc |
| Đổi một buổi | Những tuần khác không tự đổi |
| Hai buổi tiếp giáp đúng tại giờ kết thúc/bắt đầu | Không giao nhau theo khoảng nửa kín; vẫn kiểm tra chuyển tiếp |
| Hai buổi khác cơ sở cách nhau 10 phút | Vi phạm mức 15 phút của chính sách tình huống |
| Sinh viên chỉ thuộc nhóm thực hành 1 | Không bị kiểm tra nhầm như người phải dự cả nhóm 2 |
| Lịch đổi phiên bản sau khi người dùng xem | Không xác nhận dựa trên kết quả kiểm tra đã lỗi thời |
| Hai yêu cầu hợp lệ tranh một suất | Tối đa một lần đăng ký được xác nhận |
| Có phúc khảo đang xử lý nhưng chưa có kết quả mới | Không tự coi đã hoàn thành tiên quyết |
| Có quyết định công nhận tín chỉ phù hợp đã có hiệu lực | Đánh giá tiên quyết theo quyết định và chương trình áp dụng |
| Một lần thi lại được xếp | Không tự sinh lần đăng ký học lại hoặc cộng vào số tiết học |
| Buổi đã dạy có điểm danh, sau đó sửa chuỗi tương lai | Giữ nguyên lịch sử buổi đã thực hiện |

## Checklist nghiệm thu

- [ ] Mỗi quy tắc lịch xác định đúng lớp học phần, kỳ học, lịch kỳ/bảng tiết có phiên bản, múi giờ và phạm vi hiệu lực.
- [ ] Mỗi tuần được chọn ánh xạ được sang ngày cụ thể; tuần lẻ/chẵn và ngày nghỉ không bị hiểu thành cùng một tập buổi.
- [ ] Khung giờ thực tế được tính theo bảng tiết/cơ sở tương ứng; phút giảng dạy không lẫn với thời gian giữ tài nguyên.
- [ ] Danh sách buổi còn hiệu lực đã áp dụng đầy đủ ngoại lệ được duyệt; không còn buổi ở địa điểm đóng cửa.
- [ ] Buổi thay thế liên kết buổi gốc, chỉ tính một lần vào tham dự/khối lượng; đổi một buổi không làm đổi những tuần khác.
- [ ] Tổng tiết được đối chiếu riêng theo loại hoạt động với kế hoạch được duyệt; thiếu 2 tiết lý thuyết không bị che bằng tiết thực hành.
- [ ] Kiểm tra xung đột nêu ngày và cặp buổi cụ thể, bao gồm cả buổi bù và thời gian di chuyển theo cặp địa điểm.
- [ ] Lịch sinh viên chỉ chứa buổi chung, nhóm được phân và sự kiện bắt buộc; trường hợp chưa phân nhóm được nhận diện là thiếu dữ liệu.
- [ ] Xác nhận đăng ký dùng chương trình đúng khóa, kết quả tiên quyết/công nhận có hiệu lực và không coi hồ sơ phúc khảo là kết quả đạt.
- [ ] Trước xác nhận suất cuối hoặc mời từ danh sách chờ, kiểm tra lại lịch và điều kiện hiện hành; không vượt sức chứa hoặc mặc nhiên biến chờ thành đã đăng ký.
- [ ] Trước công bố, xác thực các dữ liệu liên quan chưa đổi; lưu người duyệt, lý do, phạm vi và phiên bản, bảo toàn buổi đã thực hiện.
- [ ] Thông báo nêu đủ buổi cũ/mới và phần giữ nguyên, không lộ lịch cá nhân; lịch hiển thị và điểm danh dùng cùng phiên bản, kết quả gửi không bị ghi nhầm là đã đọc.

## Kết luận

Tiết học chỉ có nghĩa khi gắn với bảng giờ; tuần học chỉ có nghĩa khi gắn với lịch kỳ học; lịch lặp chỉ trở thành cam kết tham dự sau khi được chuyển thành những buổi cụ thể và áp dụng ngoại lệ.

Cốt lõi của phân tích nghiệp vụ xếp lịch là bảo đảm **đúng đối tượng, đúng phiên bản chính sách, đúng ngày giờ và đúng phạm vi người tham dự**. Khi giữ được các ranh giới này, việc kiểm tra trùng lịch, học bù, đăng ký suất cuối và xử lý thay đổi sẽ dựa trên cùng một sự thật có thể kiểm chứng.

## Tài liệu tham khảo

1. **IETF — RFC 5545: Internet Calendaring and Scheduling Core Object Specification (iCalendar).** Tra cứu `DTSTART`, `DTEND`, `TZID`, `RRULE`, `RDATE`, `EXDATE` và `RECURRENCE-ID` để phân biệt chuỗi lặp, ngoại lệ và lần diễn ra; đây là chuẩn trao đổi lịch, không thay thế quy chế học vụ. Nguồn chính thức: https://www.rfc-editor.org/rfc/rfc5545
2. **IETF — RFC 5546: iCalendar Transport-Independent Interoperability Protocol (iTIP).** Tra cứu nghiệp vụ trao đổi yêu cầu, cập nhật và hủy sự kiện lịch; dùng để đối chiếu ý nghĩa thay đổi chuỗi/lần diễn ra khi tích hợp lịch, không mặc định gửi bản tin là người học đã đọc. Nguồn chính thức: https://www.rfc-editor.org/rfc/rfc5546
3. **UniTime — University Timetabling, tài liệu chính thức về Course Timetabling.** Tra cứu mô hình date patterns, time patterns và ràng buộc phòng/giảng viên để đối chiếu việc biểu diễn tập ngày, khung giờ và khả năng tổ chức lớp. Trang chính thức: https://www.unitime.org/

Các nguồn trên hỗ trợ mô hình lịch và xếp thời khóa biểu. Khi áp dụng tại một cơ sở thật, phải bổ sung đúng lịch năm học, bảng tiết, quy tắc chuyển tiếp, quy chế đăng ký và phiên bản chương trình của khóa do cơ sở đó ban hành; không coi quy định giả định của Trường Minh Hải là quy định chung.
