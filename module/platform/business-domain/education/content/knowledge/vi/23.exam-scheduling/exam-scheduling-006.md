# Thời gian di chuyển giữa các điểm thi

> **Trọng tâm bài học:** Kiểm chứng từng lần chuyển điểm của từng người giữa hai sự kiện thi bắt buộc, dựa trên thời điểm được rời đi, hạn phải có mặt và tuyến thực tế được phép sử dụng. **Nguyên tắc cốt lõi:** Không trùng giờ làm bài chưa đủ để lịch thi khả thi; kết luận phải gắn với phân công dự thi, chương trình của khóa, phiên bản lịch, tuyến và chính sách của đúng cơ sở đào tạo.

## Mục tiêu học tập

- Phân biệt học phần, lớp học phần, kỳ học, lần đăng ký, lần thi và phân công dự thi khi dựng hành trình cá nhân.
- Tính mốc được rời, hạn phải có mặt và số phút dư hoặc thiếu, không cộng trùng thời gian tác nghiệp hoặc dự phòng.
- Kiểm chứng chiều tuyến, hiệu lực, khung giờ và điều chỉnh cá nhân trước khi phân loại một chuyển tiếp.
- Thiết kế cảnh báo có truy vết và phương án đổi lịch bảo toàn quyền làm bài, sức chứa và thẩm quyền phê duyệt.
- Xác định phạm vi phải kiểm tra lại khi đổi phòng, hủy ca, cấp suất hoặc cập nhật phiên bản lịch và chính sách.

## 1. Bài toán nghiệp vụ

Một lịch thi không trùng giờ vẫn có thể không thực hiện được. Sinh viên kết thúc bài thi tại cơ sở A lúc 09:30 và bắt đầu bài thi tại cơ sở B lúc 10:30 chưa chắc có đủ một giờ để di chuyển: còn thời gian thu bài, rời phòng, đến đúng cửa phòng thi tiếp theo và có mặt trước giờ làm bài.

Trong phạm vi **Kế hoạch thi** của miền quản lý đào tạo, cần phân tích khả năng di chuyển của từng người giữa các địa điểm gắn với lịch thi. Đầu ra không chỉ là thông báo “xa” hay “gần”, mà phải trả lời được:

- Ai không thể đến đúng giờ, giữa hai sự kiện nào?
- Thiếu bao nhiêu phút theo dữ liệu và quy định nào?
- Có thể đổi ca, đổi điểm thi hay bố trí phương án khác trong thẩm quyền nào?
- Khi lịch, danh sách dự thi hoặc tuyến đường thay đổi, những kết quả nào phải kiểm tra lại?

Đây là ràng buộc khả thi của lịch thi, không phải hướng dẫn bản đồ và cũng không thay thế các nghiệp vụ xét điều kiện dự thi, tổ chức thi hay công bố điểm.

> Tất cả tên cơ sở, chương trình, thời lượng và chính sách trong bài là **giả định phục vụ học tập**, không phải quy chế chung cho các trường. Khi triển khai, phải dùng quy định đã được cơ sở đào tạo phê duyệt, đúng phiên bản và phạm vi áp dụng.

## 2. Đúng đối tượng trước khi tính thời gian

Không được suy lịch cá nhân chỉ từ danh mục học phần hoặc từ danh sách lớp.

| Khái niệm | Ý nghĩa trong bài toán |
|---|---|
| Học phần | Đơn vị kiến thức trong chương trình, ví dụ Cơ sở dữ liệu |
| Lớp học phần | Một đợt tổ chức giảng dạy học phần; có thể có nhiều lớp cùng học phần |
| Kỳ học | Khoảng tổ chức đào tạo; không đồng nghĩa với một đợt thi |
| Lần đăng ký | Ghi nhận một sinh viên đăng ký một lớp học phần; học lại có thể tạo lần đăng ký khác |
| Lần thi | Một lần đánh giá cụ thể của người học, gắn với căn cứ được dự thi tương ứng |
| Ca/sự kiện thi | Sự kiện được xếp thời gian và địa điểm; một sự kiện có thể phục vụ nhiều lớp học phần |
| Phân công dự thi | Quan hệ giữa một lần thi của sinh viên với ca và phòng/điểm thi cụ thể |

Một lần thi có thể có nhiều thành phần diễn ra ở các thời điểm khác nhau, chẳng hạn thi viết và vấn đáp. Khi đó phải mô hình hóa các sự kiện cần có mặt, không biến chúng thành hai lần thi một cách tùy tiện. Ngược lại, thi lần tiếp theo sau khi không đạt không được ghi đè lên lần thi trước.

### 2.1. Nguồn danh sách cần kiểm tra

Danh sách để kiểm tra di chuyển là các **phân công dự thi đang có hiệu lực** trong phạm vi phiên bản lịch, sau khi áp dụng điều kiện dự thi tương ứng. Không lấy tất cả những người từng đăng ký học phần.

Ví dụ:

- Hai sinh viên cùng học phần nhưng thi tại hai điểm khác nhau có thời gian di chuyển khác nhau.
- Sinh viên học lại có thể mang lịch thi của khóa trước hoặc nhóm riêng; không mặc định thi cùng toàn bộ khóa hiện tại.
- Sinh viên có kết quả công nhận tín chỉ không tự động có nghĩa phải dự thi lại học phần đã được công nhận.
- Người đang ở danh sách chờ lớp học phần chưa có suất học không vì thế có ngay suất dự thi.
- Khi suất học cuối được cấp cho một lần đăng ký mới, lịch thi chỉ bị ảnh hưởng sau khi nghiệp vụ liên quan tạo hoặc cập nhật phân công dự thi hợp lệ.
- Hồ sơ phúc khảo thông thường liên quan kết quả của lần thi đã diễn ra; không tự sinh một chuyến di chuyển hay một lần thi mới.

Cần dùng **chương trình áp dụng cho từng khóa** và phiên bản chính sách để xác định đúng quan hệ này. Bài toán di chuyển tiếp nhận kết quả nghiệp vụ xét điều kiện, không tự đặt lại điều kiện tiên quyết hoặc quy tắc công nhận tín chỉ.

### 2.2. Không chỉ kiểm tra sinh viên

Cùng một cách tính có thể áp dụng cho cán bộ coi thi, giám sát hoặc nhân sự phải đến nhiều điểm thi. Tuy nhiên, mốc thời gian của họ thường khác sinh viên: họ có thể cần đến sớm để nhận đề và ở lại để bàn giao.

Không áp một cấu hình “đến trước 15 phút” cho mọi vai trò. Phòng thi là tài nguyên địa điểm cố định, không phải người cần di chuyển; kiểm tra phòng bị đặt trùng là một ràng buộc khác.

## 3. Xác định phạm vi và phiên bản chính sách

Một quy tắc thời gian di chuyển cần có ít nhất:

| Thuộc tính | Câu hỏi cần chốt |
|---|---|
| Cơ sở đào tạo | Đơn vị nào có thẩm quyền ban hành và phê duyệt ngoại lệ? |
| Đợt thi và kỳ học | Áp dụng cho lịch nào, không nhầm kỳ học với đợt thi lại |
| Phiên bản và thời gian hiệu lực | Dùng bản nào khi lập, duyệt và điều chỉnh lịch? |
| Chương trình/khóa hoặc nhóm đối tượng | Có khác nhau về tổ chức thi, điểm thi hay quyền dự thi không? |
| Vai trò người tham gia | Sinh viên, coi thi hay giám sát sử dụng mốc có mặt và được rời đi nào? |
| Hình thức thi | Trực tiếp, trực tuyến có giám sát hay kết hợp |
| Cách lấy thời gian tuyến | Theo phương án vận chuyển nào, khung giờ nào, đã có dự phòng chưa? |
| Quy tắc tại ngưỡng | Đến đúng hạn có được chấp nhận không? Khoảng dư nhỏ có cần rà soát không? |
| Thiếu dữ liệu và ngoại lệ | Chặn duyệt, yêu cầu bổ sung hay cho phép duyệt có điều kiện? |

Chương trình đào tạo và chính sách tổ chức thi là hai nguồn riêng. Chương trình giúp xác định học phần, quan hệ học tập và đối tượng; chính sách thi quyết định các mốc tác nghiệp. Không mặc định mọi khóa dùng cùng một chính sách chỉ vì thi chung một kỳ.

Nếu hai văn bản có vẻ cùng áp dụng nhưng cho kết quả khác, cần yêu cầu đơn vị có thẩm quyền xác định bản áp dụng. Không lấy bản mới nhất theo ngày tải tệp hoặc tự chọn bản thuận lợi hơn.

### Bộ dữ kiện xuyên suốt

Bài sử dụng các giả định sau:

- Cơ sở đào tạo: **Minh Hải**, tên giả định.
- Kỳ học: **HK1 năm học 2027–2028**; đợt thi kết thúc học phần: **DT01**.
- Chương trình: **CT-KTPM-K2025-v3**, áp dụng cho khóa K2025.
- Chính sách tổ chức thi: **MH-EXAM-MOVE-v2**, giả định đã được phê duyệt và còn hiệu lực cho DT01.
- Phiên bản lịch dùng để phân tích: **L12**.
- Giờ trong ví dụ là giờ địa phương UTC+07:00; các ca cùng ngày trừ khi nói khác.
- Với sinh viên thi trực tiếp, được rời điểm thi sau giờ kết thúc theo kế hoạch cộng thời gian thu bài/rời phòng **10 phút**.
- Phải có mặt tại điểm nhận thí sinh của ca sau chậm nhất **15 phút trước giờ bắt đầu**.
- Đến đúng mốc phải có mặt là đạt ràng buộc cứng. Khoảng dư dưới **10 phút**, kể cả bằng 0, được gắn cờ để rà soát rủi ro.
- Thời gian tuyến ở mục tiếp theo là thời gian kế hoạch **đã gồm dự phòng di chuyển**. Không cộng thêm một lần dự phòng cùng loại.

Các con số này chỉ có ý nghĩa trong bộ giả định trên. Không đem áp dụng sang trường, khóa hoặc đợt thi khác mà chưa xác nhận.

## 4. Dữ liệu địa điểm và tuyến di chuyển

### 4.1. Địa chỉ chưa đủ

“Cơ sở A” có thể gồm nhiều cổng và nhiều tòa nhà. Nếu thời gian tuyến kết thúc ở cổng trường nhưng hạn có mặt lại tính tại tầng 5 của một tòa nhà, phép tính đang thiếu một đoạn đường.

Nên xác định nhất quán:

- Điểm xuất phát: vị trí người tham gia được phép bắt đầu hành trình sau khi hoàn thành thủ tục.
- Điểm đến: vị trí được quy định là đã có mặt đúng hạn.
- Lộ trình được phép: đi bộ, xe đưa đón hoặc phương án đã xác nhận.
- Các đoạn nằm trong thời gian tuyến: ra cổng, chờ phương tiện, lên xe, đi đường, qua cổng và vào điểm nhận thí sinh.
- Các đoạn nằm trong mốc rời điểm thi/có mặt: tránh tính trùng với tuyến.

Một phòng trong cùng khuôn viên không đương nhiên có thời gian đi lại bằng 0. Cùng tên cơ sở cũng không chứng minh hai địa điểm liền nhau.

### 4.2. Ma trận có hướng và có ngữ cảnh

| Từ điểm | Đến điểm | Thời gian tham khảo | Thời gian kế hoạch dùng kiểm tra |
|---|---|---:|---:|
| A1 | A2, cùng cơ sở A | 8 phút | 12 phút |
| A1 | B1, cơ sở B | 25 phút | 35 phút |
| B1 | A1 | 30 phút | 45 phút |
| B1 | C1, cơ sở C | 18 phút | 25 phút |

Bảng áp dụng cho các chuyến khởi hành trong khung giờ được xác nhận của DT01, theo phương án di chuyển giả định đã phê duyệt. Các hướng không có trong bảng là **chưa có dữ liệu**, không phải 0 phút.

Thời gian A1 → B1 không nhất thiết bằng B1 → A1 vì có thể khác đường, cổng vào, điểm đón hoặc tổ chức giao thông. Cũng không tự suy A1 → C1 bằng cách cộng A1 → B1 và B1 → C1: phải biết việc nối chuyến có thực hiện được, thời gian chờ và tuyến đó có được phép hay không.

Bản ghi tuyến nên có mã nguồn, người xác nhận, thời điểm khảo sát, phiên bản, thời gian hiệu lực, chiều đi, khung giờ, phương án vận chuyển và những đoạn đã tính dự phòng. Khi dùng xe đưa đón, phải kiểm tra cả giờ xuất bến và năng lực chở, không chỉ thời gian xe chạy.

### 4.3. Thời gian theo cá nhân hoặc nhóm nhu cầu

Một tuyến có cầu thang có thể không phù hợp với người cần lối tiếp cận khác. Chỉ lưu những yêu cầu vận hành cần thiết, như “dùng tuyến tiếp cận không bậc”, và giới hạn người được xem. Không đưa chẩn đoán hay thông tin sức khỏe chi tiết vào danh sách cảnh báo lịch thi.

Nếu thời gian làm bài được kéo dài theo quyết định hợp lệ, mốc được rời điểm thi của người đó thay đổi. Không coi một kết quả “đạt” ở cấp ca là bằng chứng mọi sinh viên trong ca đều đạt.

## 5. Công thức kiểm tra một lần chuyển điểm

Với người tham gia p chuyển từ sự kiện i sang sự kiện j:

- **E(i)**: giờ kết thúc làm bài theo kế hoạch của sự kiện i.
- **X(i,p)**: phần thời gian làm bài bổ sung được phê duyệt cho p, chưa nằm trong E(i).
- **O(i,p)**: thời gian tác nghiệp từ khi kết thúc làm bài đến khi được rời điểm xuất phát.
- **S(j)**: giờ bắt đầu làm bài của sự kiện j.
- **C(j,p)**: khoảng phải có mặt trước giờ bắt đầu của sự kiện j.
- **T(i,j,p)**: thời gian di chuyển kế hoạch của tuyến phù hợp với p và thời điểm khởi hành.

Các mốc được tính như sau:

```text
R(i,p) = E(i) + X(i,p) + O(i,p)       # mốc được phép rời đi
A(j,p) = S(j) - C(j,p)                # hạn phải có mặt
Đến_sớm_nhất_theo_kế_hoạch = R(i,p) + T(i,j,p)
Khoảng_dư = A(j,p) - R(i,p) - T(i,j,p)

Nếu Khoảng_dư < 0: không đủ thời gian.
Nếu Khoảng_dư >= 0: đủ thời gian theo dữ liệu đang dùng.
Nếu thiếu đầu vào bắt buộc: chưa thể kết luận.
```

“Đến sớm nhất theo kế hoạch” không phải lời bảo đảm về giao thông thực tế. Nếu T đã được ước lượng theo khoảng an toàn, phải thể hiện rõ điều đó thay vì trình bày như thời gian đo chính xác.

### Không tính trùng hoặc bỏ sót

- Nếu giờ kết thúc cá nhân đã bao gồm thời gian bổ sung, đặt X = 0 cho phép tính đó.
- Nếu thời gian tuyến đã bao gồm đoạn từ phòng thi ra điểm xuất phát, không cộng lại cùng đoạn vào O.
- Nếu C bao gồm cả thủ tục tại điểm nhận thí sinh, không cộng thêm thủ tục đó vào T lần nữa.
- Nếu xe chỉ rời lúc 09:50, người rời phòng lúc 09:40 không thể dùng công thức xe chạy ngay lúc 09:40. T phải bao gồm thời gian chờ chuyến phù hợp.
- Không dùng việc sinh viên có thể nộp bài sớm để làm lịch đạt. Lịch phải bảo toàn toàn bộ thời gian làm bài mà người đó được hưởng.
- Không làm tròn giảm 34 phút 40 giây thành 34 phút để vượt ngưỡng. Quy tắc độ chính xác và làm tròn cần thống nhất trong chính sách.

Nên kiểm tra trùng giờ làm bài trước. Hai sự kiện đã chồng lấn không trở nên hợp lệ chỉ vì cùng điểm thi hoặc thời gian di chuyển ngắn.

## 6. Ví dụ tính toán và diễn giải kết quả

### 6.1. Đến đúng hạn nhưng không có khoảng dư

Sinh viên SV025 có các phân công sau trong L12:

| Nội dung | Ca trước CA01 | Ca sau CA02 |
|---|---|---|
| Học phần | Cơ sở dữ liệu | Mạng máy tính |
| Lớp học phần | CSDL-01 | MMT-02 |
| Lần đăng ký | DK025-CSDL-1 | DK025-MMT-1 |
| Lần thi | LT025-CSDL-1 | LT025-MMT-1 |
| Địa điểm cụ thể | A1 | B1 |
| Giờ làm bài | 08:00–09:30 | 10:30–12:00 |

Hai lần đăng ký thuộc chương trình CT-KTPM-K2025-v3; SV025 được xác nhận có quyền dự cả hai lần thi. Không có thời gian làm bài bổ sung trong trường hợp này.

```text
Được rời A1:         09:30 + 10 phút = 09:40
Hạn có mặt ở B1:     10:30 - 15 phút = 10:15
Di chuyển A1 → B1:   35 phút
Đến theo kế hoạch:   09:40 + 35 phút = 10:15
Khoảng dư:           10:15 - 10:15 = 0 phút
```

Kết quả: **đạt ràng buộc cứng, cần rà soát rủi ro** theo MH-EXAM-MOVE-v2. Không viết đơn giản “không xung đột” khiến người duyệt bỏ qua việc không còn thời gian dự phòng bổ sung.

### 6.2. Không trùng giờ nhưng thiếu 15 phút

Nếu CA02 được đổi thành bắt đầu 10:15, hạn có mặt chuyển thành 10:00. Các dữ kiện khác giữ nguyên:

```text
Khoảng dư = 10:00 - 09:40 - 35 phút = -15 phút
```

Kết quả: **không đủ thời gian di chuyển, thiếu 15 phút**. Chỉ so sánh 09:30 với 10:15 sẽ bỏ sót xung đột này.

### 6.3. Cùng lịch nhưng một người không đạt

Giữ CA02 bắt đầu 10:30. Sinh viên SV026 có quyết định hợp lệ được thêm 20 phút làm bài ở CA01:

```text
Được rời A1:         09:30 + 20 phút + 10 phút = 10:00
Hạn có mặt ở B1:     10:15
Đến theo kế hoạch:   10:00 + 35 phút = 10:35
Khoảng dư:           10:15 - 10:35 = -20 phút
```

SV025 đạt tại ngưỡng nhưng SV026 thiếu 20 phút. Lời giải không phải yêu cầu SV026 bỏ phần thời gian đã được duyệt. Cần điều chỉnh ca, địa điểm hoặc phương án được phép.

### 6.4. Cùng cơ sở vẫn có thể không đủ

Một ca ở A1 kết thúc 09:30; ca kế tiếp ở A2 bắt đầu 10:00:

```text
Được rời A1:         09:40
Hạn có mặt ở A2:     09:45
Thời gian A1 → A2:   12 phút
Khoảng dư:           09:45 - 09:40 - 12 phút = -7 phút
```

Kết quả: thiếu 7 phút dù không phải đổi cơ sở. Cần dùng mã điểm cụ thể, không dùng một cờ “cùng trường” để bỏ qua kiểm tra.

## 7. Từ phép tính đến quy trình lập lịch

```mermaid
flowchart TD
    A["Chốt lịch, chính sách và phân công có hiệu lực"] --> B["Dựng hành trình từng người"]
    B --> C{"Có sự kiện chồng lấn?"}
    C -->|Có| D["Ghi lỗi trùng giờ và đề xuất đổi lịch"]
    C -->|Không| E["Chọn tuyến đúng chiều, thời điểm và nhu cầu"]
    E --> F{"Đủ dữ liệu hợp lệ?"}
    F -->|Không| G["Chưa thể kết luận; yêu cầu bổ sung"]
    F -->|Có| H["Tính mốc rời, hạn có mặt và khoảng dư"]
    H --> I{"Khoảng dư âm?"}
    I -->|Có| J["Chặn duyệt chuyển tiếp chưa xử lý"]
    I -->|Không| K["Tách đạt thông thường và sát ngưỡng"]
    D --> L["Điều chỉnh; xác nhận quyền dự thi và suất"]
    J --> L
    L --> A
    K --> M["Rà soát rủi ro và kiểm tra phiên bản trước duyệt"]
    M --> N["Công bố lịch đã xác nhận; lưu căn cứ"]
```

### Bước 1: Chốt đầu vào của lần kiểm tra

Ghi nhận phiên bản lịch, danh sách phân công dự thi, chính sách áp dụng, ma trận tuyến và các điều chỉnh thời gian cá nhân. Đây là bộ dữ liệu tại thời điểm kiểm tra, cần truy vết được.

### Bước 2: Tạo hành trình bắt buộc của từng người

Sắp các sự kiện có hiệu lực theo ngày giờ, bao gồm các thành phần thi hoặc nhiệm vụ bắt buộc trong phạm vi. Không bỏ qua một ca vấn đáp chỉ vì không thuộc lịch thi viết.

Trước hết phát hiện các sự kiện chồng lấn. Sau đó kiểm tra các chuyển tiếp liên tiếp của hành trình đã xác định. Không cần giả định người đó đi thẳng từ ca đầu đến ca thứ ba khi họ bắt buộc tham gia ca thứ hai ở giữa.

### Bước 3: Chọn đúng tuyến cho từng chuyển tiếp

Dùng hướng đi, thời điểm khởi hành, phương án vận chuyển và yêu cầu tiếp cận. Nếu T phụ thuộc giờ khởi hành, phải chọn lại sau khi R thay đổi; không dùng cố định số phút của khung giờ khác.

### Bước 4: Phân loại kết quả

| Kết quả | Ý nghĩa | Xử lý theo chính sách giả định |
|---|---|---|
| Không đủ thời gian | Khoảng dư âm | Chặn duyệt lịch có người bị ảnh hưởng chưa được xử lý |
| Đủ nhưng sát ngưỡng | Khoảng dư từ 0 đến dưới 10 phút | Gắn cờ và trình người có trách nhiệm rà soát |
| Đủ thời gian | Khoảng dư từ 10 phút trở lên | Không có lỗi di chuyển với bộ dữ liệu hiện tại |
| Chưa thể kết luận | Thiếu tuyến, sai địa điểm, chưa xác định chính sách | Yêu cầu bổ sung, không hiển thị như đạt |
| Không áp dụng | Không có chuyển tiếp cần kiểm tra trong phạm vi | Ghi rõ lý do, không dùng để che dữ liệu thiếu |

Ràng buộc cứng và cảnh báo rủi ro phải hiển thị riêng. Việc tối ưu để giảm tổng quãng đường không được đánh đổi bằng việc tạo một sinh viên không thể đến đúng hạn.

### Bước 5: Đề xuất phương án và kiểm tra lại

Các phương án có thể gồm đổi giờ ca sau, đổi điểm/phòng thi, đổi phân công vào ca tương đương được phép, điều chỉnh lịch xe hoặc tạo ca thay thế theo quyết định có thẩm quyền.

Mỗi phương án phải kiểm tra lại:

- Quyền dự thi, tính tương đương của đề và yêu cầu bảo mật tổ chức thi.
- Sức chứa phòng, suất dự thi và tài nguyên coi thi.
- Xung đột với những ca trước và sau của toàn bộ người liên quan.
- Người bị chuyển điểm có phương án đi lại khả thi không.
- Chi phí, thời gian thông báo và những lịch đã được chốt.

Ví dụ, chuyển SV026 sang B1 cho CA01 có thể giải quyết một hành trình, nhưng phải có chỗ thi và được phép tổ chức ca đó tại B1. Không giải bài toán thời gian bằng một chỗ thi không tồn tại.

### Bước 6: Duyệt và công bố có truy vết

Lưu kết quả đã xử lý, ngoại lệ được phê duyệt và các phiên bản đầu vào. Nếu lịch đổi sau kiểm tra, kết quả cũ không còn là bằng chứng cho lịch mới.

Thông báo cho sinh viên cần ghi địa điểm đủ chi tiết, giờ phải có mặt và phần thay đổi. Không gửi danh sách lộ thông tin cá nhân của những người có điều chỉnh đặc biệt cho toàn lớp.

## 8. Thay đổi nào buộc kiểm tra lại?

| Thay đổi | Phạm vi cần xem lại |
|---|---|
| Dời giờ hoặc đổi thời lượng một ca | Những người tham gia ca đó và chuyển tiếp liền trước/liền sau |
| Đổi phòng hoặc cơ sở thi | Tuyến đi đến và đi khỏi điểm mới; nhân sự liên quan |
| Bổ sung/hủy phân công dự thi | Hành trình mới của người đó, kể cả cặp ca trở thành liền kề sau khi hủy |
| Thêm thời gian làm bài theo quyết định | Mốc rời đi và tuyến theo giờ khởi hành mới của người được áp dụng |
| Đóng cổng, sửa đường, đổi chuyến xe | Các chuyển tiếp sử dụng tuyến và khoảng hiệu lực bị ảnh hưởng |
| Cập nhật chính sách | Những lịch thuộc phạm vi hiệu lực, theo quyết định chuyển tiếp chính sách |
| Đổi hình thức thi trực tiếp/trực tuyến | Địa điểm thực hiện, thời gian chuẩn bị và hạn đăng nhập/có mặt |
| Thay đổi nhóm hoặc điều kiện dự thi | Những phân công được thêm, bỏ hoặc chuyển ca sau khi nghiệp vụ nguồn xác nhận |

Khi lịch thay đổi trong lúc người duyệt đang thao tác, hệ thống phải báo kết quả kiểm tra đã cũ. Ví dụ kiểm tra trên L12 nhưng người khác đã lưu L13 thì không được lấy kết quả L12 để chốt L13.

Tương tự, việc cấp hai người vào suất thi cuối tại cùng phòng là vấn đề cạnh tranh sức chứa. Cần cơ chế giữ/cấp suất nhất quán; sau khi cấp suất thành công mới xác nhận phương án di chuyển tương ứng. “Đã chọn được lịch phù hợp” không đồng nghĩa “đã có suất”.

## 9. Trực tuyến, nhiều điểm thi và tình huống đặc biệt

### Thi trực tuyến không mặc định bằng 0 phút

Sau một ca trực tiếp, người học có thể cần đến phòng máy được chỉ định, vị trí có mạng ổn định hoặc nơi đáp ứng yêu cầu giám sát. Trước một ca trực tiếp, ca trực tuyến có thể kết thúc ở một địa điểm cách xa điểm thi.

Chỉ dùng T = 0 khi đã xác nhận người đó được phép và có thể thực hiện hai sự kiện tại cùng vị trí. Thời gian đăng nhập, kiểm tra thiết bị hoặc xác minh danh tính vẫn có thể ảnh hưởng hạn sẵn sàng của ca sau.

### Một ca có nhiều phòng hoặc nhiều cơ sở

Không dùng tọa độ chung của “CA01” khi ca này phân người ở A1, A2 và B1. Điểm xuất phát phải lấy từ phân công phòng của từng người. Nếu chưa phân phòng, có thể kiểm tra sơ bộ theo các phương án; phải ghi rõ chưa phải kết quả cuối.

### Chuyển tiếp qua ngày

Lưu đầy đủ ngày và giờ, không chỉ so sánh chuỗi “09:00”. Các ca khác ngày vẫn có thể phát sinh hành trình cần xét, nhất là khi có cơ sở xa hoặc sự kiện kết thúc muộn. Nếu chính sách chỉ xét các cặp trong cùng ngày, phải ghi rõ giới hạn đó thay vì coi mọi cặp khác ngày tự động an toàn.

### Đường tạm ngưng hoặc điều kiện bất thường

Một tuyến bị đóng là tuyến không khả dụng trong khoảng tương ứng, không phải tuyến có thời gian lớn tùy ý. Cần tìm phương án hợp lệ khác hoặc trình điều chỉnh lịch. Thông tin giao thông thay đổi không tự sửa chính sách học vụ hoặc hợp thức hóa việc đến muộn.

### Ngoại lệ không phải nút bỏ qua

Một ngoại lệ phải có đối tượng, cặp sự kiện, lý do, người phê duyệt, căn cứ, thời hạn và phương án thực hiện. Nếu ngoại lệ cho phép nhận thí sinh muộn trong phạm vi chính sách, phải xác định mốc mới và quyền lợi làm bài; không âm thầm sửa giờ của toàn bộ ca.

Không có thẩm quyền hoặc không có phương án thực hiện thì giữ trạng thái chưa xử lý. Một ô “đã xem” không biến hành trình bất khả thi thành khả thi.

## 10. Thông tin cần có trên một cảnh báo

Một bản ghi cảnh báo đủ dùng cho người điều phối nên chứa:

| Nhóm | Nội dung |
|---|---|
| Đối tượng | Mã người tham gia, vai trò; thông tin hiển thị theo quyền truy cập |
| Quan hệ đào tạo | Học phần, lớp học phần, lần đăng ký và lần thi liên quan khi áp dụng |
| Sự kiện | Hai mã ca, phân công phòng, ngày thi và phiên bản lịch |
| Hai mốc chính | Giờ được rời điểm trước và hạn phải có mặt ở điểm sau |
| Tuyến áp dụng | Từ/đến, chiều đi, phương án, thời gian, nguồn và phiên bản dữ liệu |
| Kết quả | Khoảng dư hoặc số phút thiếu; cảnh báo rủi ro tách khỏi lỗi cứng |
| Căn cứ | Cơ sở đào tạo, chính sách áp dụng, chương trình/khóa liên quan |
| Xử lý | Người phụ trách, phương án, trạng thái, quyết định và lịch sử thay đổi |

Ví dụ diễn giải cho cán bộ điều phối:

> Lịch L12, SV026, CA01 tại A1 → CA02 tại B1: được rời lúc 10:00, phải có mặt lúc 10:15, tuyến cần 35 phút. Thiếu 20 phút theo MH-EXAM-MOVE-v2 và bộ tuyến DT01-R1. Cần điều chỉnh phân công hoặc lịch trước khi duyệt.

Thông báo dành cho sinh viên có thể ngắn hơn và không nêu căn cứ riêng tư của việc tăng thời lượng. Người học cần biết lịch được xác nhận và phải làm gì, không cần xem toàn bộ dữ liệu điều phối.

## Sản phẩm mẫu: xử lý hành trình thiếu 20 phút đến lịch được xác nhận

Đây là phần mở rộng giả định của tình huống SV026 ở mục 6.3, vẫn thuộc Minh Hải, CT-KTPM-K2025-v3, DT01 và MH-EXAM-MOVE-v2. Bộ tuyến được đặt mã **DT01-R1**. Hai ca cùng ngày; đầu vào gốc là L12: CA01 ở A1 kết thúc 09:30, SV026 có thêm 20 phút làm bài; CA02 ở B1 bắt đầu 10:30. Quyền dự hai lần thi đã được xác nhận qua đúng hai lần đăng ký, không suy ra chỉ từ mã học phần.

### Diễn tiến đầu-cuối và sản phẩm bàn giao

1. Điều phối viên chốt bản L12 và DT01-R1. Phép kiểm tra cho R = 10:00, A = 10:15, T = 35, đến 10:35, dư -20 phút. Bản ghi không đạt được giữ lại làm căn cứ, chưa công bố một hành trình thay thế.
2. Đơn vị tổ chức xác nhận có thể mở cùng CA02 tại A2 theo điều kiện đề thi, bảo mật và coi thi được phép. A2 còn **một suất**; phương án chuyển SV026 chỉ là đề xuất cho đến khi cấp được suất.
3. Trong nhánh thành công, SV026 được cấp suất cuối hợp lệ trước khi người khác nhận suất. Lập bản dự thảo L13 với CA01 vẫn ở A1 và CA02 của SV026 ở A2, giờ thi không đổi. Tuyến A1 → A2 của DT01-R1 cần 12 phút: đến 10:12, dư 3 phút so với hạn 10:15.
4. Các phân công, phòng, nhân sự bị ảnh hưởng được kiểm tra lại; giả định tất cả ràng buộc khác đều đạt và không còn sự kiện bắt buộc khác trong ngày của SV026. Người có thẩm quyền rà soát mức dư 3 phút theo v2, xác nhận phương án thực hiện được và duyệt đúng bản L13. Lưu quyết định **QD-DT01-017** rồi mới công bố thay đổi cho SV026.

| Trường bàn giao | Giá trị đã xác nhận trong nhánh thành công |
|---|---|
| Đối tượng và quyền dự thi | SV026; hai lần thi hợp lệ đã đối chiếu qua hai lần đăng ký thuộc CT-KTPM-K2025-v3 |
| Căn cứ | Minh Hải; DT01; MH-EXAM-MOVE-v2; DT01-R1 |
| Bằng chứng cũ | L12: CA01 A1 → CA02 B1; dư -20 phút; không dùng để duyệt L13 |
| Phân công mới | L13: CA01 A1 → CA02 A2; giờ CA02 vẫn 10:30–12:00; suất A2 đã cấp cho SV026 |
| Mốc kiểm tra | R = 10:00; A = 10:15; T = 12 phút; đến = 10:12; dư = 3 phút |
| Kết luận | Đạt ràng buộc cứng; giữ cờ sát ngưỡng, đã được rà soát theo v2 |
| Quyết định | QD-DT01-017 gắn L13, người duyệt có thẩm quyền, bộ đầu vào và kết quả kiểm tra lại |
| Nội dung công bố | CA02 chuyển từ B1 sang A2; giữ giờ bắt đầu 10:30, phải có mặt chậm nhất 10:15; chỉ thông báo đúng người bị ảnh hưởng |

Thông báo cho SV026 không nêu lý do riêng tư của thời gian bổ sung. Hồ sơ điều phối giữ thông tin vận hành cần thiết theo quyền truy cập.

### Ba lựa chọn thiết kế cần giải thích

1. **Kết quả ở cấp người và phân công:** SV025 đạt ở L12 không thay thế kết quả của SV026, vì mốc được rời khác nhau. Quan hệ lần đăng ký → lần thi → ca/phòng giúp tránh kéo một lần thi lịch sử hoặc hồ sơ phúc khảo vào hành trình hiện hành.
2. **Tách kiểm tra thời gian khỏi cấp suất:** Dư 3 phút chỉ chứng minh chuyển tiếp thời gian đạt, không chứng minh A2 còn chỗ. Giữ trạng thái đề xuất cho đến khi cấp suất thành công giúp tránh hai người cùng được hứa suất cuối.
3. **Duyệt trên đúng phiên bản với cờ rủi ro:** L13 có điểm đến khác L12 nên phải kiểm tra lại, đồng thời giữ cờ sát ngưỡng sau khi rà soát. Quyết định duyệt không xóa lịch sử lỗi cũ và không biến 3 phút thành 10 phút.

### Ngoại lệ và tiêu chí Given–When–Then

| Given | When | Then |
|---|---|---|
| L12, CA01 A1, R = 10:00; CA02 B1, A = 10:15, T = 35 | Kiểm tra chuyển tiếp SV026 | Trả dư -20 phút và chặn duyệt khi chưa có xử lý hợp lệ |
| Dự thảo L13 chuyển CA02 sang A2; đã cấp suất, tuyến hợp lệ, các kiểm tra khác đạt | Tính R = 10:00, A = 10:15, T = 12 | Trả dư 3 phút, gắn cờ sát ngưỡng; chỉ công bố sau rà soát và phê duyệt đúng L13 |
| A2 còn một suất nhưng người khác nhận suất trước SV026 | Xác nhận phương án chuyển SV026 | Không xác nhận lịch A2; giữ đề xuất chưa xử lý, không sửa kết quả thời gian để che lỗi hết suất |
| L13 đã được kiểm tra, nhưng bản hiện hành đổi tiếp trước lúc duyệt | Người duyệt xác nhận phương án | Báo bằng chứng đã cũ và yêu cầu kiểm tra bản mới, không dùng QD-DT01-017 cho bản khác |

Nếu tuyến A1 → A2 hết hiệu lực, nhánh thành công cũng phải dừng ở **chưa thể kết luận** dù còn suất. Cần tuyến được xác nhận hoặc một phương án khác; không lấy dữ liệu tuyến cũ để hợp thức hóa lịch.

## 11. Tiêu chí nghiệm thu nghiệp vụ

Bảng sau dùng chính sách giả định trong bài. Mỗi phép thử cần chỉ rõ bộ dữ liệu đang dùng.

| Tình huống | Kết quả mong đợi |
|---|---|
| SV025: A1 08:00–09:30 → B1 bắt đầu 10:30, T = 35 | Khoảng dư 0; đạt ràng buộc cứng và có cờ sát ngưỡng |
| Giữ ca trước, đổi ca sau bắt đầu 10:15 | Khoảng dư -15; báo thiếu 15 phút |
| SV026 có thêm 20 phút, ca sau bắt đầu 10:30 | Khoảng dư -20; không dùng kết quả chung của ca để cho đạt |
| A1 → A2 cùng cơ sở, ca sau bắt đầu 10:00, T = 12 | Khoảng dư -7; không bỏ qua do cùng cơ sở |
| Đảo chiều B1 → A1 | Dùng thời gian 45 phút của chiều đúng, không lấy 35 phút chiều ngược |
| Chưa có tuyến A2 → C1 | Chưa thể kết luận; không mặc định 0 hoặc suy tuyến chưa được xác nhận |
| Ca trước bị hủy phân công | Loại ca đó khỏi hành trình hiệu lực và tính lại chuyển tiếp mới |
| Đổi phòng của một nhóm từ A1 sang B1 | Tính lại từng người của nhóm và nhân sự liên quan |
| Lịch đã lên L13 sau khi kiểm tra L12 | Không chốt L13 bằng kết quả của L12 |
| Thêm người từ danh sách chờ nhưng chưa cấp suất hợp lệ | Không xác nhận người đó đã có chỗ dự thi |
| Người học có công nhận tín chỉ và không có phân công dự thi hiện hành | Không tạo xung đột từ một lần đăng ký lịch sử |
| Cán bộ coi thi có mốc bàn giao khác sinh viên | Dùng mốc riêng theo vai trò, không tái sử dụng máy móc cấu hình sinh viên |

Cần thử thêm trường hợp tại ngưỡng một phút, tuyến hết hiệu lực, chờ xe lỡ chuyến, khung giờ giao thông thay đổi và dữ liệu địa điểm không nhất quán. Mục tiêu là chứng minh quyết định nghiệp vụ đúng, không chỉ chứng minh phép trừ chạy được.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ lấy giờ bắt đầu ca sau trừ giờ kết thúc ca trước | Bỏ thu bài và mốc có mặt sớm nên lịch không trùng giờ vẫn thiếu thời gian | Sai: dùng trọn khoảng 09:30–10:30. Đúng: rời 09:40, hạn 10:15, còn 35 phút để so với tuyến |
| Lấy khoảng cách đường thẳng hoặc phương tiện chưa được xác nhận; dùng chung số phút cho hai chiều, mọi khung giờ | Tuyến thực tế, cổng vào, chuyến xe hoặc khả năng tiếp cận khác nhau làm kết quả sai | Dùng tuyến có hướng và ngữ cảnh hợp lệ; B1 → A1 dùng 45 phút, không dùng 35 phút của chiều ngược |
| Cộng dự phòng hai lần, hoặc bỏ thời gian chờ xe và đoạn cổng–phòng | Các thành phần O, C, T không có ranh giới rõ nên có thể báo lỗi giả hoặc cho đạt sai | Ghi rõ đoạn đã tính trong từng thành phần; DT01-R1 đã gồm dự phòng, còn chờ xe phải nằm trong tuyến phù hợp chuyến |
| Một ca đạt được coi là mọi người trong ca đều đạt | Bỏ qua thời lượng bổ sung và yêu cầu tiếp cận; SV026 bị che lỗi thiếu 20 phút | Tính theo phân công từng người, giữ X cá nhân và tuyến phù hợp; không sao chép kết quả SV025 sang SV026 |
| Ghép tất cả người cùng mã học phần vào danh sách thi | Bỏ lớp, lần đăng ký và lần thi, lẫn học lại hoặc kết quả đã công nhận tín chỉ | Chỉ dùng phân công dự thi có hiệu lực; truy vết đúng chương trình khóa và nghiệp vụ nguồn, không lấy lịch sử đăng ký làm quyền dự thi |
| Lấy kết quả lịch cũ hoặc chính sách khóa khác để duyệt | Thiếu khóa phiên bản, dẫn đến quyết định không còn căn cứ | Đối chiếu lịch hiện hành, chương trình khóa, hiệu lực tuyến và chính sách lúc duyệt; L12 không làm bằng chứng đạt cho L13 |
| Yêu cầu nộp bài sớm hoặc ẩn lỗi nhóm nhỏ để giảm cảnh báo | Đánh đổi quyền làm bài và bỏ sót người không có hành trình thực hiện được | Giữ đủ thời gian được hưởng, giữ cảnh báo chưa xử lý; đổi ca/điểm theo thẩm quyền và kiểm tra lại toàn bộ người liên quan |
| Đổi được giờ hoặc điểm là báo đã giải quyết dù phòng hết suất hoặc phát sinh trùng lịch khác | Nhầm khả thi thời gian với khả thi toàn phương án; tranh suất cuối có thể dẫn tới cấp trùng | Xác nhận suất nhất quán rồi kiểm tra lại phòng, nhân sự, quyền thi và hành trình trước/sau; chưa cấp suất thì chỉ là đề xuất |

## Bài thực hành

Mỗi bài là một tình huống **độc lập**, dùng Minh Hải, DT01, CT-KTPM-K2025-v3, MH-EXAM-MOVE-v2 và ma trận DT01-R1 đã nêu. Mặc định cùng ngày, không có thời gian bổ sung nếu đề không nói khác; các quyền dự thi đã được xác nhận.

1. **Cơ bản:** SV032 thi tại A1 đến 09:30; ca tiếp theo tại B1 bắt đầu 10:45. Tính R, A, thời điểm đến, khoảng dư và kết luận theo v2. Đầu ra là một dòng cảnh báo hoặc kết quả có đủ các mốc.
2. **Kiểm tra biên:** SV031 thi tại B1 từ 07:30 đến 09:00; ca tiếp theo tại A1 bắt đầu 10:15. Tính như bài 1. Sau đó xét riêng biến thể có quyết định thêm 6 phút làm bài ở ca trước; nêu kết quả có đổi từ cảnh báo sang lỗi cứng không và vì sao.
3. **Thiếu dữ liệu:** SV033 thi tại A1 đến 09:30; ca tiếp theo tại C1 bắt đầu 11:00. Chưa có tuyến A1 → C1 được xác nhận. Xuất R, A, trạng thái, các đầu vào còn thiếu và hành động cần thực hiện. Giải thích vì sao không kết luận đạt chỉ vì hai ca cách xa nhau hoặc cộng hai tuyến qua B1.
4. **Thiết kế tổng hợp:** SV034 có quyền dự hai ca như SV025, không có thời gian bổ sung. Đề xuất chuyển CA02 từ B1 sang A2, vẫn bắt đầu 10:30. Ban đầu A2 chưa xác nhận còn chỗ; sau đó xác nhận còn đúng một suất và SV035 cũng đề nghị suất ấy. Tính chuyển tiếp A1 → A2; lập bảng quyết định cho ba trạng thái: chưa rõ suất, SV034 cấp suất thành công, SV035 đã nhận suất trước. Liệt kê điều kiện kiểm tra lại và bằng chứng cần có trước công bố, không tự coi đề nghị là lịch chính thức.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **SV032:** R = 09:40, A = 10:30, T = 35 phút, đến 10:15, dư **15 phút**. Đủ thời gian với dữ liệu hiện tại, không thuộc cờ dưới 10 phút vì đã tính cả tác nghiệp và mốc đến trước.
2. **SV031:** R = 09:10, A = 10:00, T = 45 phút, đến 09:55, dư **5 phút**. Đạt ràng buộc cứng nhưng cần rà soát sát ngưỡng. Biến thể thêm 6 phút: R = 09:16, đến 10:01, dư **-1 phút**, thành lỗi cứng. Không yêu cầu bỏ 6 phút đã được duyệt để giữ lịch đạt; phải chọn lại tuyến nếu khung giờ áp dụng thay đổi.
3. **SV033:** R = 09:40, A = 10:45; T, thời điểm đến và khoảng dư **chưa xác định**, trạng thái **chưa thể kết luận**. Cần tuyến đúng chiều, điểm xuất phát/đến, phương án, khung giờ, hiệu lực và xác nhận khả năng nối chuyến nếu định qua B1. Khoảng trống đồng hồ 65 phút không tự chứng minh có hành trình thực hiện được; không lấy tổng hai tuyến chưa được xác nhận nối chuyến.
4. **SV034:** R = 09:40, A = 10:15, T = 12 phút, đến 09:52, dư **23 phút**. Thời gian đạt, nhưng trạng thái toàn phương án phụ thuộc suất và các ràng buộc khác:

   | Trạng thái suất A2 | Quyết định cho SV034 |
   |---|---|
   | Chưa rõ còn chỗ | Giữ đề xuất chưa xác nhận, yêu cầu kiểm tra sức chứa |
   | Đã cấp nhất quán cho SV034 | Kiểm tra quyền thi, đề/bảo mật, phòng, nhân sự và hành trình bị ảnh hưởng trên bản mới; chỉ công bố sau duyệt |
   | SV035 nhận suất trước | Không cấp trùng; SV034 cần phương án khác hoặc chờ theo chính sách, không được hứa lịch A2 |

   Hồ sơ cần lưu bản lịch mới, quan hệ lần đăng ký/lần thi/phân công, DT01-R1, v2, kết quả thời gian, bằng chứng cấp suất và quyết định duyệt. Không xóa phân công cũ trước khi việc chuyển được xác nhận nhất quán; nếu lịch đổi lúc duyệt phải kiểm tra lại đúng bản hiện hành.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “cùng học phần” không đủ để suy ra cùng hành trình thi?
2. Khoảng dư bằng 0 khác gì “chưa thể kết luận” khi thiếu tuyến?
3. Khi nào được dùng T = 0 cho một ca trực tuyến tiếp sau ca trực tiếp?
4. Vì sao không thể dùng thời gian nộp bài sớm dự kiến để khắc phục thiếu thời gian di chuyển?
5. Nếu giờ kết thúc cá nhân đã bao gồm 20 phút bổ sung, nên xử lý X thế nào để không tính trùng?
6. Khi một ca ở giữa hành trình bị hủy đối với một sinh viên, vì sao cần kiểm tra lại dù số ca đã giảm?
7. Hồ sơ phúc khảo hoặc công nhận tín chỉ có tự tạo một lần di chuyển phải kiểm tra không?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. **Không đủ:** Một học phần có thể có nhiều lớp, lần đăng ký và lần thi, với phân công phòng khác nhau. Hành trình phải dựng từ phân công hiện hành của từng người sau khi xác nhận quyền dự thi đúng chương trình khóa.
2. **Hai trạng thái khác bản chất:** Dư 0 là có đủ dữ liệu và tính ra đến đúng hạn, đạt cứng nhưng sát ngưỡng theo v2. Thiếu tuyến thì chưa có T nên chưa tính được khoảng dư, không được biểu diễn như đã đạt.
3. **Chỉ khi cùng vị trí được phép và thực hiện được:** Phải xác nhận nơi thi trực tuyến, thiết bị, mạng và yêu cầu giám sát. Các mốc đăng nhập/xác minh vẫn phải tính đúng, không bỏ qua chỉ vì không cần đổi địa điểm.
4. **Phải bảo toàn quyền làm bài:** Nộp sớm là lựa chọn chưa chắc xảy ra, không phải căn cứ lập lịch. Mốc được rời phải dựa trên toàn bộ thời gian người đó được hưởng và thủ tục bắt buộc.
5. **Đặt X = 0 trong phép tính dùng giờ kết thúc cá nhân ấy:** Phần bổ sung đã nằm trong E; cộng lại 20 phút sẽ làm mốc rời muộn giả và tạo cảnh báo sai. Hồ sơ vẫn lưu căn cứ điều chỉnh để truy vết.
6. **Cặp chuyển tiếp mới xuất hiện:** Hai ca trước và sau ca bị hủy trở thành liền kề, có thể dùng tuyến và mốc khác. Cần dựng lại hành trình, không giữ nguyên kết quả của hai chuyển tiếp cũ.
7. **Không tự động:** Phúc khảo thường xử lý kết quả lần thi cũ; công nhận tín chỉ có thể khiến không cần dự thi học phần tương ứng. Chỉ tạo chuyển tiếp từ sự kiện bắt buộc và phân công hiệu lực đã được nghiệp vụ nguồn xác nhận.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Mỗi người trong tập kiểm tra có phân công dự thi hiệu lực, truy vết được lần thi, lần đăng ký và chương trình áp dụng cho khóa.
- [ ] Phạm vi đợt thi, ngày giờ, vai trò, chính sách và phiên bản lịch đã được ghi nhận, không nhầm kỳ học với đợt thi lại.
- [ ] Địa điểm được chỉ tới đúng phòng/cổng/điểm nhận thí sinh theo ranh giới thời gian tuyến đã thống nhất.
- [ ] Tuyến đúng chiều, khung giờ, hiệu lực, phương án vận chuyển và yêu cầu tiếp cận; tuyến thiếu hoặc đóng không bị coi là 0 phút.
- [ ] R, A, T và khoảng dư được tái tính đúng; thời gian bổ sung, dự phòng, chờ xe và thủ tục không bị cộng trùng hoặc bỏ sót.
- [ ] Ca trùng giờ được phát hiện riêng; dư âm, dư bằng 0, dư dưới 10 và thiếu đầu vào có kết quả tách biệt theo v2.
- [ ] Kiểm tra theo từng người giữ nguyên đủ thời gian làm bài và dùng mốc riêng cho cán bộ coi thi/giám sát.
- [ ] Phương án đổi ca/điểm đã xác nhận quyền dự thi, suất phòng, nhân sự và kiểm tra lại mọi hành trình bị ảnh hưởng, kể cả cặp mới sau hủy ca.
- [ ] Tranh suất cuối không tạo hai xác nhận; danh sách chờ hoặc đề xuất chưa được trình bày như đã có chỗ.
- [ ] Duyệt bị chặn khi bằng chứng thuộc phiên bản cũ; quyết định gắn đúng lịch, chính sách, tuyến và ngoại lệ có thẩm quyền.
- [ ] Thông báo thể hiện rõ địa điểm mới và hạn có mặt, không làm lộ lý do điều chỉnh cá nhân cho toàn lớp.

## Kết luận

Thời gian di chuyển là ràng buộc giữa **hai sự kiện bắt buộc của một người**, dựa trên địa điểm thực tế và hai mốc: được rời đi, phải có mặt. Một lịch thi khả thi phải đồng thời đúng đối tượng dự thi, đủ thời gian di chuyển, có chỗ và nguồn lực tổ chức, và tuân thủ chính sách đúng phiên bản của cơ sở đào tạo.

Khi đánh giá một phương án, luôn giữ được chuỗi giải thích: **ai → lần thi nào → từ đâu đến đâu → theo mốc nào → dùng tuyến và chính sách nào → còn hoặc thiếu bao nhiêu phút → ai xác nhận cách xử lý**.

## Tài liệu tham khảo

1. **UniTime, Examination Timetabling Problem Description:** [Mô tả bài toán chính thức](https://www.unitime.org/exam_description.php). Tra cứu xung đột thi liên tiếp do khoảng cách và ràng buộc sức chứa phòng; đối chiếu cách nhận diện người có lịch ở nhiều địa điểm, không lấy cấu hình công cụ làm quy chế của cơ sở đào tạo.
2. **IETF, RFC 5545: Internet Calendaring and Scheduling Core Object Specification (iCalendar):** [RFC 5545](https://www.rfc-editor.org/rfc/rfc5545). Tra cứu DATE-TIME, múi giờ, DTSTART và DTEND khi trao đổi sự kiện thi đủ ngày giờ; tiêu chuẩn biểu diễn lịch không cung cấp thời gian tuyến hay quyền dự thi.
3. **W3C, Time Ontology in OWL:** [Đặc tả chính thức](https://www.w3.org/TR/owl-time/). Tra cứu các quan hệ giữa khoảng thời gian như trước, gặp nhau và chồng lấn để phân biệt kiểm tra trùng giờ với kiểm tra khoảng chuyển tiếp; quan hệ thời gian không thay thế dữ liệu hành trình được xác nhận.

Các nguồn trên hỗ trợ mô hình hóa và kiểm tra lịch. Những mốc 10 phút, 15 phút và ngưỡng 10 phút trong bài chỉ thuộc MH-EXAM-MOVE-v2 giả định; triển khai thực tế cần quy định học vụ, tổ chức thi và chính sách tiếp cận do đúng cơ sở đào tạo phê duyệt, có phiên bản và phạm vi áp dụng rõ ràng.
