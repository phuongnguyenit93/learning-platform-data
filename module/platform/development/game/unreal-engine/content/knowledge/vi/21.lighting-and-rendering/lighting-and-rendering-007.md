# Lựa chọn phương pháp khử răng cưa và nâng độ phân giải từ chất lượng đo được

> **Trọng tâm:** Chọn phương pháp khử răng cưa và nâng độ phân giải bằng một phép so sánh có kiểm soát: cùng cảnh bảo tàng ảo, cùng khung hình đầu ra, cùng chuyển động camera trong engine, rồi đối chiếu khả năng đọc bảng tên, độ ổn định của thanh lan can và ngân sách thời gian khung hình.
>
> **Nguyên tắc cốt lõi:** Ảnh đứng yên sắc hơn chưa chắc tốt hơn khi chuyển động. Một cấu hình nhanh hơn cũng chưa đủ điều kiện chọn nếu làm mất nét chữ bắt buộc phải đọc.

## Mục tiêu học tập

Sau khi hoàn thành, người học có thể:

1. Phân biệt khử răng cưa, dựng ở độ phân giải nội bộ, tái dựng theo thời gian và độ phân giải xuất ra màn hình.
2. Thiết lập một cảnh có chữ, cạnh chéo, thanh mảnh và vùng vừa lộ ra sau vật che để quan sát các loại lỗi khác nhau.
3. So sánh FXAA, TAA/TAAU và TSR trong một nhánh desktop Deferred cố định mà không lẫn thay đổi renderer.
4. Kiểm chứng cấu hình đang có hiệu lực, không suy từ tên preset hoặc một lệnh vừa nhập.
5. Ghi nhận chất lượng đứng yên, chất lượng khi camera di chuyển và thời gian khung hình bằng ba lớp bằng chứng riêng.
6. Đặt ngưỡng chấp nhận trước khi xem kết quả, loại dữ liệu không hợp lệ và viết quyết định có điều kiện.
7. Chỉ ra lúc cần sửa nội dung như cỡ chữ, độ dày thanh hoặc vật liệu, thay vì tiếp tục tăng độ sắc nét bằng hậu kỳ.

## 1. Bối cảnh và điều kiện đầu vào

Bài thuộc phần **Ánh sáng và kết xuất**, module GAME_UNREAL_ENGINE. Ta dùng Actor, Component, vật liệu và Blueprint tạo phòng thử, tuyến camera lặp lại được và hồ sơ quyết định. Không cần asset ngoài hoặc plugin bên thứ ba.

**Trạng thái thực thi của tài liệu:** Chưa chạy Unreal Editor, chưa biên dịch Blueprint, chưa đóng gói, chưa render và chưa đo GPU trên máy đích. Tất cả ô kết quả thực nghiệm bắt đầu bằng **NOT RUN** hoặc **NOT MEASURED**. Số liệu giả lập trong phần luyện đọc báo cáo được ghi rõ là giả lập; các phép tính độ phân giải chỉ là số học. Không được đưa chúng vào báo cáo như kết quả đo thật.

Cần biết tạo project Blueprint, đặt Static Mesh cơ bản, tạo Material, mở Level Blueprint và thay đổi Project Settings. Biết đọc đồ thị Blueprint là đủ; không bắt buộc C++. Người chưa dùng công cụ profiling vẫn có thể hoàn thành nhánh quan sát, nhưng phải để kết luận hiệu năng ở trạng thái thiếu dữ liệu cho đến khi thu được mẫu thời gian thích hợp.

### 1.1. Phạm vi phiên bản

Quy trình tham chiếu **Unreal Engine 5.6, desktop, Deferred Renderer, một camera phối cảnh thông thường**. Tên menu có thể khác ở bản vá hoặc phiên bản sau. Ghi đúng engine build, hệ điều hành, RHI và thiết bị của lần thử, không chỉ ghi “UE5”. Liên kết tài liệu bên dưới cố định tham số 5.6; nếu trang chuyển phiên bản, hãy chọn lại và đối chiếu mô tả ngay trong editor đang dùng.

Bảng hỗ trợ của Epic phân biệt phương pháp theo renderer và nền tảng; MSAA không phải một lựa chọn tương đương trong nhánh desktop Deferred này. Vì vậy ta đánh dấu MSAA là **N/A trong ma trận chính**, không nhập giá trị MSAA rồi coi ảnh bất kỳ là kết quả MSAA. Một nhánh Forward riêng cần khởi động lại và kiểm tra lại các tính năng kết xuất, nên không được gộp vào phép thử chỉ đổi AA. [Epic: Anti-Aliasing and Upscaling, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/anti-aliasing-and-upscaling-in-unreal-engine?application_version=5.6)

Không suy rộng sang mobile, VR, HDR hoặc console. Cảnh hoàn toàn trong engine, không có camera vật lý, dữ liệu người thật hay kết nối ngoài.

## 2. Hiểu đúng thứ đang thay đổi

### 2.1. Bốn đại lượng không được gọi chung là “resolution”

- **Độ phân giải đầu ra:** Số pixel của ảnh cuối được trình bày, ví dụ 1920 × 1080.
- **Độ phân giải nội bộ:** Kích thước ảnh cảnh ở giai đoạn trước tái dựng/nâng độ phân giải.
- **Primary Screen Percentage:** Tỷ lệ tuyến tính được dùng để điều chỉnh kích thước nội bộ trong cấu hình bài thử.
- **Độ phân giải của lịch sử hoặc một pass trung gian:** Bộ đệm phục vụ thuật toán, không tự động bằng độ phân giải nội bộ hoặc đầu ra.

Ví dụ số học, với đầu ra 1920 × 1080 và primary 75%, ta có kích thước lý tưởng 1440 × 810, tức 1.166.400 pixel, bằng 56,25% số pixel của đầu ra. Với primary 50%, kích thước lý tưởng là 960 × 540, tức 518.400 pixel, bằng 25%. Đây là tỷ lệ diện tích, không phải dự đoán GPU sẽ giảm tương ứng 43,75% hoặc 75%.

Kích thước thực có thể chịu căn chỉnh hoặc cách tính view rect. Ghi lại kích thước engine báo thay vì buộc dữ liệu phải bằng phép nhân lý tưởng. Nếu đầu ra đổi theo cửa sổ, “75%” không còn đại diện cho cùng số pixel giữa hai lần chạy.

Tài liệu Screen Percentage phân biệt primary với secondary spatial upscale, đồng thời mô tả quá trình scale cảnh trước UI. Bài thử chọn đầu ra cố định và không dùng một secondary scale khác nhau giữa các hàng để tránh thêm biến ẩn. [Epic: Screen Percentage with Temporal Upscale, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/screen-percentage-with-temporal-upscale-in-unreal-engine?application_version=5.6)

### 2.2. Khử răng cưa không đồng nghĩa với làm mờ

Một cạnh chéo phủ các pixel theo lượng thay đổi liên tục, nhưng màn hình chỉ có lưới mẫu hữu hạn. Quan sát có thể thấy bậc thang, thanh mảnh lúc có lúc mất hoặc chi tiết nhấp nháy khi góc nhìn thay đổi. Mục tiêu không phải xóa mọi tần số cao. Chữ trên bảng cần giữ hình dạng đủ để đọc, trong khi cạnh thanh cần ổn định.

Nếu làm mờ toàn bộ ảnh, cạnh có thể trông dịu hơn nhưng hai ký tự gần nhau dễ dính lại. Nếu tăng sharpen quá mức, chữ có thể có viền sáng tối, còn nhấp nháy vẫn tồn tại. Vì thế bài thử chấm riêng độ đọc, độ ổn định và vệt lưu, thay vì dùng một nhãn “sharp” duy nhất.

TAAU và TSR sử dụng thông tin nhiều khung hình. Thông tin lịch sử giúp tái dựng nhưng làm thời gian từ lúc xuất hiện chi tiết đến lúc ổn định trở thành một phần của chất lượng. Vùng vừa lộ ra sau khối che không có cùng lịch sử đáng tin như mảng tường đã thấy từ lâu. Tài liệu TSR lưu ý giới hạn hội tụ và mối liên hệ với lượng dữ liệu đầu vào theo thời gian; không thể chỉ nhìn một ảnh ổn định rồi kết luận cho chuyển động. [Epic: Temporal Super Resolution, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/temporal-super-resolution-in-unreal-engine?application_version=5.6)

## 3. Sản phẩm mẫu: Museum AA Bench

### 3.1. Yêu cầu sản phẩm

Tạo một phòng trưng bày ảo tĩnh mang mã **MAB-01**. Khách tham quan tưởng tượng cần đọc bảng tên hiện vật ở một điểm dừng và nhìn lan can ổn định trong một chuyển động ngang chậm. Cảnh không có nhân vật, mạng, vật lý mô phỏng hay nội dung tải ngoài.

Hồ sơ bàn giao gồm:

- Map `L_MuseumAABench`.
- Blueprint điều phối `BP_AABenchDirector`, chứa một Camera Component.
- Vật liệu mờ `M_BenchMatte` và vật liệu tự phát sáng dịu `M_BenchUnlit`.
- Một bảng vị trí đối tượng và tuyến camera dùng chung cho mọi cấu hình.
- Ma trận cấu hình, phiếu quan sát, bản ghi thời gian và quyết định.
- Bộ ảnh/đoạn ghi hình bằng độ phân giải đầu ra gốc khi người học thực sự chạy.
- Tuyên bố rõ phần nào chưa chạy, không có file giả làm bằng chứng.

Asset, ảnh và trace chỉ tồn tại sau khi người học tự tạo và mở lại xác minh.

### 3.2. Tiêu chí chấp nhận đặt trước

Đây là ngưỡng của sản phẩm học tập MAB-01, **không phải chuẩn do Epic công bố**:

| Mã | Điều kiện cần đạt | Loại bằng chứng |
|---|---|---|
| V1 | Đầu ra thực 1920 × 1080 trong toàn lượt thử | Thông tin cửa sổ và kích thước ảnh gốc |
| V2 | Hàng chữ cỡ trung bắt buộc đọc được đúng ở điểm dừng A | Phiếu chép lại chuỗi chữ, đối chiếu sau |
| V3 | Lan can không có đứt đoạn lặp lại gây chú ý trên đoạn ngang | Clip gốc và chấm ổn định |
| V4 | Không có vệt lưu mức 2 hoặc 3 ở biển lộ ra sau khối che | Chấm theo thang ở mục 9 |
| V5 | Mọi trạng thái camera, ánh sáng và vật liệu giữ giống nhau | Manifest và kiểm tra map |
| P1 | p95 Frame time không quá 16,67 ms trên máy đích đã khai báo | Dữ liệu nhiều khung hình hợp lệ |
| P2 | p95 GPU time không quá 15,00 ms để có khoảng dự phòng của bài | GPU timing hợp lệ, nếu công cụ hỗ trợ |
| R1 | Ba lượt lặp đều có dữ liệu, không đánh tráo lượt lạnh và ấm | Mã lượt và thời điểm |
| R2 | Cấu hình hiệu lực khớp cấu hình yêu cầu | Readback cài đặt và xác nhận renderer |
| D1 | Thiếu số đo thì kết luận hiệu năng là INCOMPLETE | Phiếu quyết định |

P1 tương ứng một ngân sách khoảng 60 khung hình/giây theo số học 1000/60. P2 là mức dự phòng tự chọn, không phải bảo đảm hệ thống trình bày sẽ luôn đạt 60. MAB-01 ưu tiên V2 và V4: không lấy tốc độ bù cho bảng tên mất nghĩa hoặc vệt lưu khó chịu.

Nếu máy đích không có khả năng đạt các ngưỡng đã đặt, giữ nguyên kết quả FAIL rồi đề xuất profile chất lượng khác trong vòng thử mới. Không hạ ngưỡng sau khi thấy kết quả chỉ để một hàng được PASS.

### 3.3. Luồng quyết định

```mermaid
flowchart TD
    A[Đọc yêu cầu MAB-01] --> B[Khóa engine và nền tảng]
    B --> C[Dựng fixture tự tạo]
    C --> D[Kiểm tra bảng chữ và camera]
    D --> E[Khóa output và các biến phụ]
    E --> F[Áp dụng một cấu hình]
    F --> G{Readback khớp không}
    G -- Không --> H[Đánh dấu INVALID và sửa thiết lập]
    H --> F
    G -- Có --> I[Chạy đoạn làm ấm]
    I --> J[Thu clip chất lượng]
    J --> K[Thu mẫu thời gian riêng]
    K --> L{Dữ liệu đủ ba lượt}
    L -- Không --> F
    L -- Có --> M[Chấm ngưỡng thị giác và hiệu năng]
    M --> N{Có cấu hình đạt tất cả}
    N -- Không --> O[Giữ FAIL và mở vòng sửa có kiểm soát]
    N -- Có --> P[Chọn ứng viên và ghi điều kiện áp dụng]
    P --> Q[Kiểm tra lại trên build đích]
```

Luồng có nhánh INVALID riêng vì một phép đo sai đầu ra không phải bằng chứng cấu hình chậm hay nhanh. Tương tự, FAIL về chữ là kết quả có giá trị, không phải lỗi cần xóa khỏi bảng.

### 3.4. Ba quyết định thiết kế và đánh đổi

| Quyết định của MAB-01 | Vì sao chọn | Giới hạn phải giữ khi kết luận |
|---|---|---|
| **Thiết kế 1: fixture primitive, bảng chữ world và tuyến camera theo giây** | Cạnh hình học, nét chữ và vùng lộ lại tạo ba tín hiệu riêng; tuyến xác định giúp người khác dựng lại đúng chuyển động mà không dựa vào tay điều khiển | Cùng hành trình không đồng nghĩa cùng số frame hoặc cùng tốc độ hội tụ. Ghi nhịp thực; không suy kết quả fixture thành mọi asset của trò chơi |
| **Thiết kế 2: cố định desktop Deferred và output, thay AA/primary theo ConfigId** | Tách câu hỏi lựa chọn thuật toán và mức đầu vào khỏi thay renderer hoặc đổi cửa sổ; readback chặn việc so hai nhãn khác nhưng cùng cấu hình hiệu lực | Đây là so sánh cấu hình trong một phạm vi, không phải bảng xếp hạng AA phổ quát. Forward/MSAA, mobile hoặc output khác phải có ma trận riêng |
| **Thiết kế 3: QUALITY và PERF có lượt, điều kiện nhịp và bằng chứng riêng** | Clip phục vụ đọc chuyển động, trace phục vụ tính duration; tách lượt tránh dùng tải của công cụ ghi hình làm thời gian đại diện cho bản chạy thông thường | Hai mode chỉ liên kết qua cùng fixture/profile/ConfigId; không ghép clip khác revision với trace rồi gọi là một kết quả hoàn chỉnh |

Các lựa chọn này giải thích cấu trúc sản phẩm, không xác nhận cấu hình nào đã đạt. Sản phẩm đầu-cuối nối bản dựng ở mục 4–5, ma trận ở mục 6, bộ bằng chứng ở mục 7–9 và quyết định ở mục 10; phải giữ được liên kết đó khi bàn giao.

## 4. Dựng fixture không phụ thuộc asset bên ngoài

### 4.1. Tạo project và quy ước tọa độ

Tạo project Games → Blank → Blueprint, desktop. Chọn nhánh không dùng Starter Content nếu không cần. Lưu map thành `L_MuseumAABench`. Với project hiện có, nên tạo bản thử riêng để không làm thay đổi thiết lập của trò chơi đang phát triển.

Quy ước của fixture: X là chiều nhìn từ cửa vào phòng, Y là ngang phòng, Z là chiều cao; đơn vị kích thước bên dưới là centimet. Mesh Cube mặc định thường có cạnh 100 cm; xác nhận kích thước trong editor. Nếu dùng mesh khác, nhập Dimensions theo kích thước yêu cầu, không chép Scale một cách máy móc.

Tạo các Actor tĩnh sau. Mọi phép biến đổi đều ở world space. Đặt tên theo bảng để dễ nhận diện trong Outliner.

| Actor | Tâm X, Y, Z (cm) | Kích thước X × Y × Z (cm) | Vai trò |
|---|---|---|---|
| Floor | 350, 0, -5 | 1600 × 1000 × 10 | Nền matte |
| BackWall | 710, 0, 200 | 10 × 1000 × 400 | Nền không có texture |
| MainSignBoard | 600, 180, 160 | 4 × 160 × 100 | Nền bảng chữ bắt buộc |
| RevealBoard | 650, 0, 160 | 4 × 170 × 120 | Nội dung vừa lộ ra |
| ForegroundBlock | 350, 0, 160 | 30 × 60 × 220 | Che một phần RevealBoard |
| DiagonalBar | 520, -245, 150 | 4 × 130 × 2 | Cạnh chéo sau khi xoay |
| MatteSphere | 550, 270, 80 | Đường kính 60 | Kiểm tra hình khối đơn giản |
| RailTop | 400, -120, 210 | 3 × 180 × 3 | Thanh ngang tham chiếu |

Cho `DiagonalBar` xoay quanh trục X 25 độ để cạnh của nó không song song hoàn toàn với lưới pixel. Không bật Nanite, tự sinh LOD hoặc chuyển động vật liệu cho các primitive của bài cơ sở. Nếu editor thêm những tùy chọn này theo mặc định, ghi và giữ trạng thái nhất quán.

Tạo 13 thanh đứng `Rail_00` đến `Rail_12`: X = 400, Y = -195 + 12,5 × chỉ số, Z = 140; kích thước mỗi thanh 2 × 1,2 × 140 cm. Có thể duplicate và nhập Y trong Details. Mục đích là một nhóm cạnh mảnh có thể đếm được, không phải một tấm ảnh texture giả lan can.

### 4.2. Vật liệu và chiếu sáng tối giản

`M_BenchMatte` dùng Surface, Opaque, Default Lit, Base Color xám trung tính, Metallic = 0, Roughness = 0,8. Tạo các Material Instance đổi màu cho sàn, bảng và thanh; giữ cùng mô hình bề mặt. Dùng bảng nền tối và chữ sáng vừa phải, tránh trắng phát sáng quá mạnh tạo bloom.

`M_BenchUnlit` dùng Surface, Opaque, Unlit, màu đưa vào Emissive Color với độ sáng vừa phải để tạo mảng đối chứng ít chịu ánh sáng. Đây là tên vật liệu tự đặt, không phải một chức năng đặc biệt của engine. Không dùng Opacity Mask cho thanh cơ sở, vì muốn tách cạnh hình học khỏi thử nghiệm alpha ở vòng sau.

Đặt một Directional Light cố định và một Sky Light đủ thấy rõ bề mặt. Không dùng chu kỳ ngày đêm, mây chuyển động, sương hoặc hiệu ứng hạt trong fixture. Ghi transform và cường độ ánh sáng vào manifest sau khi cảnh đủ sáng; từ đó không đổi giữa các hàng. Kết quả cần so sánh trong cùng cảnh, không cần tái tạo một ánh sáng vật lý chuẩn phòng thí nghiệm.

Tạo một Post Process Volume bao trùm cảnh. Khóa exposure bằng cùng thiết lập thủ công cho tất cả lượt. Tắt motion blur, depth of field, vignette, film grain, chromatic aberration và bloom trong **bài cơ sở**. Các hiệu ứng này không xấu; ta tắt để tránh chúng che chữ hoặc tạo thay đổi theo thời gian ngoài biến AA. Ghi lại phần nào được override ở camera và ở volume để tránh hai nơi chống nhau.

Project Settings mô tả riêng Temporal Upsampling, Anti-Aliasing Method và các mặc định hậu kỳ; camera hoặc volume có thể tạo khác biệt với mặc định dự án. Kiểm tra chúng là một bước của phép thử, không coi Project Settings là lớp quyền lực duy nhất. [Epic: Rendering Settings, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/rendering-settings-in-the-unreal-engine-project-settings?application_version=5.6)

### 4.3. Bảng chữ có đáp án cố định

Thêm Text Render Component hoặc Text Render Actor trước mặt `MainSignBoard`, ở X khoảng 596 để không đồng phẳng với bảng. Hướng mặt chữ về camera tại phía X thấp. Khi đặt xong, kiểm tra trực diện ở gần: chữ đúng chiều, không lật gương, không chìm vào bảng. Nếu cần xoay 180 độ theo chiều mặt component trong bản engine đang dùng, ghi transform cuối cùng vào manifest.

Dùng ba dòng ASCII cố định để không phụ thuộc bộ glyph tiếng Việt của font đi kèm:

- Hàng lớn, World Size 16 cm: `MUSEUM A7 - ROOM 12`.
- Hàng trung, World Size 10 cm: `VASE 2048 - BLUE GLASS`.
- Hàng nhỏ, World Size 6 cm: `ARCHIVE 5813 - DETAIL`.

Đặt chúng ở ba cao độ khác nhau trong bảng, căn giữa theo chiều ngang. Hàng trung là nội dung bắt buộc. Hàng nhỏ là đầu dò giới hạn, không dùng nó để thay ngưỡng V2 sau khi đã chạy. Nếu font hoặc kích thước khiến hàng trung không đọc được ngay ở baseline gần, sửa bố cục trước khi khóa fixture và ghi revision mới.

Trên `RevealBoard`, đặt `EXHIBIT 063 - CERAMIC` ở cỡ 12 cm. Khối phía trước phải che một phần chữ ở góc nhìn ban đầu và để lộ lại khi camera dịch ngang. Dùng bảng này để xem lỗi sau khi vùng mới xuất hiện, không lấy kết quả đọc của nó thay cho bảng chính.

Không thêm outline, bóng chữ hoặc animation. Nếu muốn kiểm tra UI, có thể tạo một Widget nhỏ với cùng chuỗi ở góc màn hình trong **lượt chẩn đoán riêng**. Widget sắc không chứng minh chữ trong world sắc: chúng có thể đi qua các bước lấy mẫu khác nhau. Không đưa Widget vào vùng chấm chính.

### 4.4. Kiểm tra fixture trước khi khóa

Đứng ở vị trí A = (0, 0, 160), camera nhìn dọc +X, FOV ngang 60 độ, aspect 16:9. Nhìn thấy MainSignBoard bên phải, rail bên trái và khối che ở giữa. Từ A, xác nhận không có z-fighting, bảng bị crop hoặc bóng quá tối làm mất chữ. Sau đó dịch Y thử đến -90 và +90 cm để chắc vùng RevealBoard có thay đổi che khuất.

Một kiểm tra đơn giản: tạm xem cận cảnh từng bảng bằng editor, chép lại chữ và đếm 13 thanh. Nếu thiếu glyph hay sai số thanh từ trước, AA không phải nguyên nhân. Trả camera về tuyến chuẩn, tắt selection outline và lưu revision `MAB-01-r1`.

Từ lúc khóa fixture, chỉ sửa nếu phát hiện lỗi làm bài thử không hợp lệ. Khi sửa, tăng revision, ghi lý do và bỏ so sánh trực tiếp với dữ liệu của revision cũ. Đừng đổi độ dày rail cho riêng phương pháp đang bị bất lợi.

## 5. Làm tuyến camera lặp lại được bằng Blueprint

### 5.1. Component và biến

Tạo Actor Blueprint `BP_AABenchDirector`. Thêm Scene Root và Camera Component tên `BenchCamera`. Đặt FOV = 60, không bật camera shake hoặc điều khiển chuột. Camera có aspect 16:9. Đặt một instance Director tại world origin, Rotation = (0, 0, 0), Scale = (1, 1, 1).

Tạo các biến sau:

| Biến | Kiểu | Giá trị khởi tạo / ý nghĩa |
|---|---|---|
| WarmupSeconds | Float | 5,0; thời gian làm ấm đầu lượt |
| RouteSeconds | Float | 20,0; tổng thời gian tuyến |
| Elapsed | Float | 0; tăng bằng Delta Seconds khi đang chạy |
| RouteTime | Float | max(0, Elapsed - WarmupSeconds) |
| bRunning | Boolean | false |
| RunId | String, Instance Editable | Ví dụ Q-TSR75-R1 |
| LastSegment | Integer | -1; tránh ghi bookmark mỗi tick |
| OutputMode | Enum tự tạo hoặc String | QUALITY hoặc PERF |
| bFinished | Boolean | false |

Camera luôn giữ world X = 0, Z = 160 và nhìn dọc +X. Chỉ thay Y theo bảng tuyến. Đây là chuyển động camera ảo trong một phòng tự dựng, không có đối tượng bên ngoài cần theo dõi.

### 5.2. Tuyến 20 giây

Tuyến có vận tốc đoạn cố định và hai lần đổi hướng rõ ràng. Không làm mượt riêng một cấu hình, không dùng input tay.

| RouteTime | Y của camera (cm) | Segment | Mục đích |
|---|---|---|---|
| 0 đến dưới 4 s | 0 | HOLD_A | Đọc bảng chính sau khi ổn định |
| 4 đến dưới 7 s | Lerp(0, -90, (t-4)/3) | MOVE_LEFT | Cạnh mảnh bắt đầu chuyển động |
| 7 đến dưới 13 s | Lerp(-90, 90, (t-7)/6) | SWEEP | Chuyển động ngang chính, vùng lộ lại |
| 13 đến dưới 16 s | Lerp(90, 0, (t-13)/3) | RETURN_A | Đổi hướng và quay về vị trí cũ |
| 16 đến 20 s | 0 | HOLD_END | Quan sát chữ hồi ổn định |
| Sau 20 s | 0, ngừng lượt | DONE | Kết thúc bằng chứng |

Lerp dùng alpha được Clamp về [0, 1]. Cách dùng giây làm cho hành trình hình học giống nhau khi máy chạy ở tốc độ khác, nhưng số khung hình đi qua tuyến có thể khác. Đây chính là lý do cần ghi frame rate thực trong lượt chất lượng; không xem hai video khác nhịp khung hình như cùng điều kiện.

### 5.3. Nối graph theo thứ tự

Ở Event BeginPlay:

1. Get Player Controller 0.
2. Set View Target with Blend, New View Target = Self, Blend Time = 0.
3. Enable Input cho Director với controller đó; bRunning = false.
4. Đặt BenchCamera ở (0, 0, 160), nhìn +X, không nghiêng roll.

Tạo Custom Event `StartRun`, gọi từ sự kiện phím K trên Director. Chỉ nhận khi bRunning = false và bFinished = false. Sự kiện đặt Elapsed = 0, LastSegment = -1 rồi bRunning = true. Như vậy người thử có thời gian áp dụng cấu hình, readback, đóng console và chuẩn bị công cụ trước khi nhấn K. Mỗi phiên game chỉ chạy một lượt; mở phiên mới để lặp. Không gán K cho chuyển động camera.

Ghi RunId một lần bằng Print String khi ráp thử; tắt Print to Screen trước lượt thu chất lượng.

Ở Event Tick, chỉ thực hiện nếu bRunning:

1. Elapsed = Elapsed + Delta Seconds.
2. Nếu Elapsed < WarmupSeconds, giữ camera ở A và không đưa khung hình này vào khoảng tính hiệu năng.
3. Ngược lại, RouteTime = Clamp(Elapsed - WarmupSeconds, 0, RouteSeconds).
4. Dùng chuỗi Branch theo các ngưỡng 4, 7, 13, 16, 20 để tính Y và Segment.
5. Make Vector (0, Y, 160) → Set World Location của BenchCamera.
6. Nếu Segment khác LastSegment, ghi một dấu mốc nhận diện, sau đó cập nhật LastSegment.
7. Khi RouteTime >= 20 và chưa bFinished: đặt bFinished = true, bRunning = false; không Quit Game tự động trước khi công cụ đã kết thúc ghi.

Có thể triển khai tính Y thành Pure Function `EvaluateCameraY(t)` để graph chính gọn hơn. Hàm không đọc tốc độ khung hình và không gọi Random. Một sơ đồ giả mã để tự kiểm tra, **không phải mã C++ có thể dán để biên dịch**, là:

```text
EvaluateCameraY(t):
    if t < 4:  return 0
    if t < 7:  return Lerp(0, -90, Clamp((t - 4) / 3, 0, 1))
    if t < 13: return Lerp(-90, 90, Clamp((t - 7) / 6, 0, 1))
    if t < 16: return Lerp(90, 0, Clamp((t - 13) / 3, 0, 1))
    return 0

Expected scalar checks, calculated only:
    t = 4  -> Y = 0
    t = 7  -> Y = -90
    t = 10 -> Y = 0
    t = 13 -> Y = 90
    t = 16 -> Y = 0
```

Không cần cố định Delta Seconds để làm benchmark “đều”. Khóa bước thời gian mô phỏng có thể khiến người đọc hiểu nhầm thời gian trình bày. Nếu có hitch, graph sẽ nhảy qua một đoạn nhỏ theo thời gian đã trôi; giữ dấu vết hitch trong dữ liệu chứ không kéo dài tuyến để che nó.

### 5.4. Dấu mốc và lượt ráp thử

Trong lượt có Insights, dùng Execute Console Command phát `Trace.Bookmark` khi chuyển Segment, ví dụ `Trace.Bookmark MAB_SWEEP_BEGIN`. Ghi thêm mốc bắt đầu và kết thúc tuyến, không ghi mỗi frame. Nếu Blueprint chưa bảo đảm phát đúng một lần, sửa trước khi lấy dữ liệu.

`Trace.Status`, `Trace.Bookmark` và `Trace.Stop` có trong hướng dẫn tracing của Epic. Mở phiên trace, kiểm tra kênh thực sự hoạt động và đối chiếu mốc thay vì giả định một file tồn tại nghĩa là đủ dữ liệu. [Epic: Trace Quick Start Guide, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/trace-quick-start-guide-in-unreal-engine?application_version=5.6)

Chạy pilot baseline để xác nhận BenchCamera là view target, tuyến đúng và không có Pawn/overlay che bảng. Pilot không tính điểm. Nếu mất focus hoặc camera bị input tay làm lệch, sửa trước rồi chạy lại, không bù bằng kéo chuột.

## 6. Khóa biến phụ và áp dụng ma trận AA

### 6.1. Manifest bắt buộc trước mỗi phiên

Điền mẫu này bằng dữ kiện thực. Dấu `<...>` là chỗ cần thay, không phải giá trị đã xác nhận.

```yaml
bench_id: MAB-01
fixture_revision: MAB-01-r1
engine_version: "<major.minor.patch và build>"
platform: "<hệ điều hành>"
rhi: "<RHI thực đang dùng>"
renderer: "Desktop Deferred"
gpu: "<thiết bị và dung lượng VRAM>"
driver: "<phiên bản>"
cpu: "<thiết bị>"
build_type: "<Standalone từ editor hoặc Development package>"
output_pixels: "1920x1080"
window_mode: "<chế độ thực>"
primary_percentage: "<giá trị yêu cầu và giá trị xác minh>"
secondary_percentage: "<trạng thái hiệu lực>"
dynamic_resolution: "disabled for base matrix"
aa_method: "<tên và giá trị xác minh>"
aa_scalability: "<cùng mức đã khóa>"
other_scalability: "<từng nhóm đã khóa>"
exposure: "<thiết lập đã khóa>"
motion_blur: "off"
depth_of_field: "off"
sharpening: "<không đổi giữa các hàng>"
run_mode: "<QUALITY hoặc PERF>"
execution_status: "NOT RUN"
```

Ghi thêm nguồn điện/chế độ tiết kiệm của máy, ứng dụng nền đáng kể và độ phân giải desktop nếu chúng ảnh hưởng đến cửa sổ. Không cần thu thông tin cá nhân hoặc toàn bộ cấu hình máy không liên quan.

Profile cơ sở đặt các nhóm scalability ở High, gồm AA ở High; ghi giá trị hiệu lực và không dùng Auto. Nếu máy không hỗ trợ profile này, lập profile khác trước khi đo, không đổi giữa bảng. Cùng tên nhóm không có nghĩa các thuật toán thực hiện cùng lượng công việc; nó chỉ là một biến kiểm soát. Nếu thử thay chất lượng AA, coi đó là mã cấu hình khác, không sửa ngầm hàng cũ.

### 6.2. Bộ cấu hình cơ sở

| ConfigId | Phương pháp | Primary | Temporal Upsampling | Vai trò |
|---|---|---:|---|---|
| NOAA100 | None | 100% | Giữ trạng thái đã ghi, không có temporal AA | Đối chứng aliasing |
| FXAA100 | FXAA | 100% | Không dùng để gọi đây là TAAU | So sánh cùng đầu vào |
| TAA100 | TAA | 100% | Bật và ghi rõ | So sánh temporal ở đầu vào native |
| TSR100 | TSR | 100% | Ghi lại, không coi là nút điều khiển TSR | So sánh cùng đầu vào |
| TAAU75 | TAA với Temporal Upsampling | 75% | Bật | Cấu hình giảm đầu vào |
| TSR75 | TSR | 75% | Ghi lại | Ứng viên giảm đầu vào |
| TSR50 | TSR | 50% | Ghi lại | Dò giới hạn |

TAA100 được đặt tên theo độ phân giải đầu vào, không nhằm chứng minh không có jitter hay không có tái dựng. TAAU75 phải có cả phương pháp TAA lẫn Temporal Upsampling phù hợp; nếu vô tình tắt tùy chọn này, đó là cấu hình khác với upscale không gian, phải đổi nhãn hoặc làm lại.

Phép thử không cài DLSS, FSR hoặc XeSS. Những lựa chọn ấy có thể cần plugin và yêu cầu riêng; đưa chúng vào lúc này sẽ làm phạm vi xác minh lớn hơn. Cũng không thay renderer sang Forward chỉ để thêm MSAA vào bảng đang đo.

### 6.3. Console là công cụ đặt yêu cầu, không phải biên bản thành công

Trong game view có console, các lệnh sau là gợi ý áp dụng cho từng hàng. Không dán cả khối liên tiếp rồi quên rằng dòng cuối sẽ thắng. Nhập một nhóm cho đúng ConfigId, chờ ổn định, sau đó truy vấn lại.

```text
# Nhóm chung của bài cơ sở
r.DynamicRes.OperationMode 0
r.VSync 0

# NOAA100
r.AntiAliasingMethod 0
r.ScreenPercentage 100

# FXAA100
r.AntiAliasingMethod 1
r.ScreenPercentage 100

# TAA100
r.AntiAliasingMethod 2
r.TemporalAA.Upsampling 1
r.ScreenPercentage 100

# TSR100
r.AntiAliasingMethod 4
r.ScreenPercentage 100

# TAAU75
r.AntiAliasingMethod 2
r.TemporalAA.Upsampling 1
r.ScreenPercentage 75

# TSR75
r.AntiAliasingMethod 4
r.ScreenPercentage 75

# TSR50
r.AntiAliasingMethod 4
r.ScreenPercentage 50
```

Dấu `#` ở đây chỉ là chú thích của tài liệu, không yêu cầu nhập vào Unreal console. Giá trị AA 0/1/2/4, biến resolution và VSync được đối chiếu với bảng CVar 5.6 của Epic. Để hỏi giá trị, nhập riêng tên biến không kèm giá trị. Nếu console báo không nhận diện hoặc giá trị bị thay lại, đánh dấu INVALID và tìm lớp override. [Epic: Console Variables Reference, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-console-variables-reference?application_version=5.6)

Không dùng `r.SetRes` trong editor viewport rồi cho rằng đã khóa output: tài liệu CVar lưu ý lệnh này dành cho game view, không có tác dụng trong editor. Chọn cửa sổ Standalone hoặc bản Development có kích thước client đúng, rồi xác nhận bằng ảnh đầu ra. Khi thử trong PIE để ráp graph, không dùng kích thước tab editor làm bằng chứng final.

### 6.4. Thứ tự kiểm chứng hiệu lực

1. Xác nhận engine và renderer ở đầu phiên, chụp/ghi thiết lập liên quan.
2. Đảm bảo không có game settings tự tải lại cấu hình sau BeginPlay.
3. Áp dụng cấu hình của hàng trước khi bắt đầu khoảng thu.
4. Truy vấn lại AA method, primary percentage, dynamic resolution và trạng thái VSync.
5. Kiểm tra các override AA/camera/volume, chế độ screen percentage của viewport và secondary scale.
6. Xác nhận kích thước đầu ra và, khi có hiển thị hỗ trợ, kích thước nội bộ.
7. Ghi dấu xác nhận và tắt console trước khi thu chất lượng.
8. Nếu chưa xác định được phương pháp thật sự chạy, để hàng INVALID; không đoán từ hình ảnh trông “giống TAA”.

Một biến trả về 75 chỉ chứng minh đã có giá trị ở biến đó, chưa giải thích toàn pipeline. Vì vậy bước 5 và 6 không được bỏ. Với temporal method, chế độ Show → Visualize → Temporal Upscaler có thể giúp xem input/output và các buffer liên quan trong lượt chẩn đoán. Đây không phải ảnh để chấm chất lượng sản phẩm. [Epic: Temporal Upscalers, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/temporal-upscalers-in-unreal-engine?application_version=5.6)

## 7. Thu bằng chứng chất lượng và hiệu năng thành hai lượt riêng

### 7.1. Lượt QUALITY

Chọn nhịp trình bày mục tiêu 60 fps bằng cùng cơ chế giới hạn của ứng dụng ở mọi hàng, đồng thời giữ VSync theo manifest. Giới hạn 60 chỉ là yêu cầu; kiểm tra nhịp thực. Nếu máy không duy trì được, ghi lại và không đánh đồng chất lượng chuyển động của nó với clip 60 fps ổn định.

Quy trình cho một ConfigId:

1. Mở một phiên game mới cùng map, áp dụng cấu hình và kiểm chứng hiệu lực.
2. Chờ quá trình compile shader/loading ban đầu kết thúc trước khi bắt đầu lượt chính.
3. Đóng console, nhấn K để StartRun; Director làm ấm 5 giây tại A, không tính khoảng này vào tuyến.
4. Thu đủ tuyến 20 giây ở output gốc, không có stats overlay che ROI.
5. Đánh dấu clip bằng RunId; giữ bản gốc, không dùng clip đã nén qua ứng dụng nhắn tin để chấm.
6. Lưu ảnh ở HOLD_A và HOLD_END, cùng thời điểm tương đối trong mọi hàng.
7. Lặp ba lần, R1 đến R3; đặt tên Q-ConfigId-Rn.

Tắt trình ghi hình khi chuyển sang lượt PERF. Nếu công cụ ghi hình làm giảm rõ nhịp trình bày, cần một cách thu phù hợp hơn hoặc công bố hạn chế. Không lấy clip giật do trình ghi hình để kết luận temporal method tự gây lỗi.

Đánh giá tại 100% pixel mapping trước, không phóng tùy tiện một clip rồi so với ảnh thu nhỏ. Có thể tạo crop cùng tọa độ để soi lỗi, nhưng giữ nguyên ảnh gốc và không dùng filter sharpen khi crop. Cùng một crop chỉ có ý nghĩa khi cùng output và camera.

### 7.2. Lượt PERF

Bỏ giới hạn frame rate của ứng dụng cho lượt chẩn đoán hiệu năng, giữ VSync tắt và các biến còn lại như manifest. Không giữ 60 fps cap rồi dùng con số 16,67 ms bằng phẳng để xếp hạng GPU. Nhịp không giới hạn phục vụ đọc chi phí; đó không phải clip trải nghiệm đích.

Dùng `stat unit` để quan sát Frame, Game, Draw và GPU; dùng `stat gpu` để định hướng phần công việc GPU. Những overlay này giúp xác định vùng cần kiểm tra nhưng một ảnh chụp overlay không đủ để tính p95. Nếu GPU timing không có hoặc không đáng tin trên môi trường đang dùng, để P2 INCOMPLETE. [Epic: Stat Commands, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/stat-commands-in-unreal-engine?application_version=5.6)

Với Unreal Insights:

1. Mở Unreal Insights đi kèm engine, kết nối phiên game thử của chính project.
2. Kiểm tra Trace.Status và sự hiện diện của dữ liệu Frame/CPU/GPU cần dùng.
3. Sau khi cấu hình/readback xong, đóng console và nhấn K; chạy cùng tuyến sau warmup, phát bookmark bắt đầu và kết thúc.
4. Kết thúc ghi theo cơ chế trace đang dùng, mở lại file trace và xác nhận khoảng tuyến có dữ liệu.
5. Chọn khoảng từ mốc bắt đầu đến mốc kết thúc; loại phần warmup theo quy tắc đã đặt.
6. Lấy chuỗi duration của game frame cho Frame time; lấy GPU frame duration riêng nếu có. Không thay bằng tổng mọi GPU event lồng nhau.
7. Giữ phương pháp xuất/bảng đọc giống nhau cho mọi hàng; ghi tên cột, đơn vị và số mẫu.
8. Lặp ba lượt P-ConfigId-R1..R3, không lấy lượt mở map đầu tiên còn biên dịch làm lượt ấm.

Insights cung cấp trace cùng các track CPU/GPU để phân tích thời gian. Bài thử yêu cầu đọc lại file và kiểm chứng mẫu thực, không coi việc mở cửa sổ Insights là đã có dữ liệu hợp lệ. Nếu bản công cụ không cho xuất theo cách dự định, có thể đọc bảng frame hoặc dùng công cụ thống kê hỗ trợ đúng phiên bản, nhưng phải mô tả cách lấy chuỗi mẫu và giữ raw evidence. [Epic: Unreal Insights, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-insights-in-unreal-engine?application_version=5.6)

`profileGPU` có thể dùng ở một lượt chẩn đoán riêng để xem phân rã pass. Không lấy một frame được chọn đẹp làm đại diện cho p95 của cả tuyến. Cũng không cộng thời gian pass lồng nhau hoặc pass chạy chồng để dự đoán tổng khung hình bằng một phép cộng đơn giản.

### 7.3. Thứ tự lượt và điều kiện loại

Sau pilot không tính điểm, chạy R1 theo bảng, R2 ngược bảng, R3 xoay điểm bắt đầu để giảm thiên lệch thứ tự. Ghi tình trạng nhiệt/ứng dụng nền; cách đảo này không xóa hết ảnh hưởng nhiệt.

Đánh INVALID khi output/cấu hình sai, mất focus, camera bị điều khiển tay, compile/loading ngoài quy tắc warmup, trace thiếu khoảng hoặc công cụ thu làm mất frame. Giữ phiếu và lý do rồi chạy lại bằng RunId mới. Không loại lượt chỉ vì chậm hoặc thấy vệt lưu.

Ghi rõ lượt lạnh hay lượt ấm sau pilot. Một phiên game mới có lịch sử temporal mới trong phiên, nhưng không có nghĩa mọi cache hệ thống đã được xóa. Không gộp hai nhóm vào cùng phân phối.

## 8. Tính số liệu mà không biến số học thành số đo

### 8.1. Quy tắc thống kê của MAB-01

Với một chuỗi N duration hợp lệ theo mili giây:

- Sắp tăng dần để lấy phân vị.
- Median là phần tử giữa; N chẵn dùng trung bình hai phần tử giữa.
- p95 dùng nearest rank: vị trí ceil(0,95 × N), đánh số từ 1.
- Báo N, median, p95 và max cho từng lượt; không chỉ báo FPS trung bình.
- Giữ ba lượt riêng, sau đó báo khoảng biến thiên của p95 giữa các lượt.
- Không nối dữ liệu của hai ConfigId hoặc hai revision fixture.

Ví dụ số học giả lập: 20 mẫu có 18 mẫu bằng 12 ms, một mẫu 18 ms, một mẫu 30 ms. p95 nearest rank là mẫu thứ 19, tức 18 ms; max là 30 ms; median 12 ms. FPS suy từ median là khoảng 83,33, nhưng con số ấy không làm mất đi phần đuôi vượt ngân sách. Đây **không phải** kết quả từ Unreal.

Quy ước làm tròn: lưu raw precision trong bảng nguồn, chỉ hiển thị hai chữ số thập phân. Với ngưỡng 16,67 ms, dùng giá trị chưa làm tròn để xét PASS; không làm tròn 16,674 thành 16,67 rồi tuyên bố đạt nếu ngưỡng được định nghĩa nghiêm ngặt.

### 8.2. Pixel và chi phí không cùng tỷ lệ

Ở đầu ra 2560 × 1440, primary 75% cho kích thước lý tưởng 1920 × 1080, tức 56,25% số pixel đầu ra. Đây là số học, không phải dự báo thời gian. Công việc sau tái dựng hoặc phần giới hạn bởi CPU không nhất thiết giảm cùng tỷ lệ; cần trace để biết lợi ích thực.

### 8.3. Mẫu dòng dữ liệu thực, hiện chưa chạy

```csv
RunId,Mode,ConfigId,Fixture,Output,InputVerified,Valid,N,FrameMedianMs,FrameP95Ms,GpuP95Ms,Readability,Stability,Ghosting,Evidence
Q-TSR75-R1,QUALITY,TSR75,MAB-01-r1,NOT VERIFIED,NOT VERIFIED,NOT RUN,0,NOT MEASURED,NOT MEASURED,NOT MEASURED,NOT SCORED,NOT SCORED,NOT SCORED,NONE
P-TSR75-R1,PERF,TSR75,MAB-01-r1,NOT VERIFIED,NOT VERIFIED,NOT RUN,0,NOT MEASURED,NOT MEASURED,NOT MEASURED,N/A,N/A,N/A,NONE
```

Dùng N/A cho trường không áp dụng, NOT MEASURED cho phép đo chưa làm, INVALID cho dữ liệu bị loại có lý do. Không điền 0 thay thời gian chưa đo.

## 9. Chấm chất lượng bằng câu hỏi có thể đối chiếu

### 9.1. Chọn vùng quan sát trước khi mở kết quả

Dùng ba vùng cố định đủ rộng trong ảnh đầu ra để chứa đối tượng suốt tuyến: vùng bảng chính, vùng rail và vùng RevealBoard/khối che. Ở lượt pilot, xác định tọa độ crop cho output 1920 × 1080, ghi vào manifest, rồi dùng cùng crop cho mọi ConfigId. Nếu một đối tượng ra ngoài crop trong tuyến, sửa crop chung trước ma trận chính, không crop riêng cho hàng đẹp.

Mỗi lần chấm phải nêu: RunId, Segment, thời điểm tương đối, đối tượng, triệu chứng và mức độ. “TSR mờ” không đủ cụ thể; “hàng trung của bảng chính ở SWEEP khó phân biệt 2048 tại thời điểm đã đánh dấu” hữu ích hơn vì có thể mở đúng đoạn để kiểm tra.

Đừng xem hình chia đôi có hai thời điểm camera khác nhau rồi kết luận. Khác vị trí một chút cũng có thể làm cạnh mảnh rơi sang mẫu pixel khác. Với video, so cùng Segment và mốc thời gian; nếu nhịp ghi không đồng bộ, công bố sai số thay vì căn mắt rồi gọi là chính xác tuyệt đối.

### 9.2. Ba thang chấm độc lập

**Độ đọc bảng chính, điểm cao hơn tốt hơn:**

| Điểm | Mô tả |
|---:|---|
| 0 | Không nhận ra chuỗi ở cỡ xem gốc |
| 1 | Phải đoán nhiều ký tự hoặc dựa vào việc đã biết nội dung |
| 2 | Đọc được toàn hàng trung, nhưng cần tập trung |
| 3 | Đọc rõ toàn hàng trung ở điểm dừng, không cần phóng ảnh |

**Lỗi ổn định rail/cạnh chéo, điểm thấp hơn tốt hơn:**

| Điểm | Mô tả |
|---:|---|
| 0 | Không thấy đứt đoạn hoặc nhấp nháy đáng kể trong đoạn đang chấm |
| 1 | Có lỗi nhỏ khi soi, không hút chú ý ở cách xem gốc |
| 2 | Lỗi lặp lại dễ nhận thấy khi xem bình thường |
| 3 | Thanh mất/hiện mạnh hoặc vùng cạnh gây phân tán liên tục |

**Vệt lưu ở vùng lộ ra, điểm thấp hơn tốt hơn:**

| Điểm | Mô tả |
|---:|---|
| 0 | Không nhận thấy vệt lưu trong đoạn đang chấm |
| 1 | Vệt nhỏ, ngắn, chỉ rõ khi kiểm tra kỹ |
| 2 | Nhìn thấy vệt chữ/biên kéo theo khi xem bình thường |
| 3 | Vệt chi phối hình ảnh hoặc làm hiểu sai hình dạng/nội dung |

Đây là thang quan sát có chủ quan, không phải phép đo cảm nhận chuẩn hóa. Giữ cùng người chấm, màn hình, mức zoom và điều kiện xem để giảm biến thiên. Nếu hai người chấm khác nhau, lưu cả hai phiếu cùng cách phân xử, không lấy trung bình để xóa một lỗi nghiêm trọng.

V2 đạt khi điểm độ đọc ở HOLD_A và HOLD_END đều ít nhất 2 trong cả ba lượt. V3 đạt khi lỗi ổn định không quá 1 ở SWEEP và RETURN_A trong cả ba lượt. V4 đạt khi vệt lưu không quá 1 ở đoạn lộ ra trong cả ba lượt. Không lấy điểm tốt ở đứng yên bù cho điểm xấu khi di chuyển.

### 9.3. Phân biệt lỗi thuật toán và lỗi đầu vào

Một cạnh sáng rung trên quả cầu có thể đến từ phản xạ/roughness, không cùng nguyên nhân với mép hình học bậc thang. Một hàng chữ mất nét ở mọi phương pháp có thể quá nhỏ ở khoảng cách yêu cầu. Một bảng nhấp nháy khi camera đứng cũng có thể z-fighting do text quá sát mặt nền.

Bắt đầu từ đối chứng đơn giản: vật liệu matte, cảnh tĩnh, không texture chi tiết, khoảng cách text khỏi bảng đủ rõ. Nếu lỗi vẫn chỉ xuất hiện ở một nhóm cấu hình, mới mở lượt chẩn đoán có visualization. Các buffer depth/velocity và input/output của temporal upscaler hỗ trợ đặt giả thuyết; một màu lạ trong visualization chưa tự chứng minh “TSR bị lỗi”.

Không thay roughness, mip bias và sharpen đồng thời để thử chữa một lỗi. Mỗi vòng chẩn đoán chỉ đổi một yếu tố, ghi một giả thuyết và quay về cấu hình gốc sau khi thu. Nếu chẩn đoán xác nhận asset cần sửa, tạo revision mới và chạy lại những hàng so sánh liên quan.

## 10. Từ bảng kết quả đến một quyết định có điều kiện

### 10.1. Bộ dữ liệu giả lập để luyện đọc

Bảng dưới **hoàn toàn giả lập, không lấy từ Unreal hoặc một GPU cụ thể**. Giả sử mọi hàng đều đã hợp lệ về thiết lập và có ba lượt; mỗi ô p95 là giá trị xấu nhất trong ba lượt. Điểm chất lượng cũng là điểm xấu nhất theo chiều bất lợi.

| ConfigId | Độ đọc tối thiểu | Lỗi ổn định tối đa | Vệt lưu tối đa | Frame p95 xấu nhất (ms) | GPU p95 xấu nhất (ms) |
|---|---:|---:|---:|---:|---:|
| FXAA100 | 2 | 2 | 0 | 14,20 | 13,10 |
| TAA100 | 3 | 1 | 1 | 17,40 | 16,20 |
| TSR100 | 3 | 0 | 1 | 18,10 | 16,90 |
| TAAU75 | 2 | 1 | 2 | 14,90 | 13,80 |
| TSR75 | 2 | 1 | 1 | 15,60 | 14,40 |
| TSR50 | 1 | 2 | 2 | 13,20 | 12,00 |

Theo ngưỡng đã đặt, TSR75 là ứng viên duy nhất đạt toàn bộ điều kiện được liệt kê trong bảng. FXAA100 không đạt ổn định; TAA100 và TSR100 vượt ngân sách; TAAU75 không đạt vệt lưu; TSR50 không đạt chất lượng. Đây là lời giải của bảng giả lập, **không phải khuyến nghị đã được đo cho project thật**.

Nếu đổi yêu cầu sang 30 fps hoặc đầu ra 2560 × 1440, không mang kết luận này sang nguyên vẹn. Phải lập mã profile và ma trận mới. Cũng không kết luận TSR75 luôn tốt nhất: thay nội dung, GPU, RHI hoặc mục tiêu đọc có thể thay hàng thắng.

### 10.2. Không có hàng nào đạt thì làm gì?

Tách nguyên nhân thành ba nhóm:

1. **Đo sai hoặc chưa đủ:** Readback không khớp, output đổi, thiếu GPU track. Sửa quy trình rồi đo lại, không chỉnh chất lượng để giải quyết lỗi đo.
2. **Nội dung vượt khả năng biểu đạt:** Chữ bắt buộc nhỏ hơn mức hợp lý, thanh quá mảnh. Sửa thiết kế hiển thị chung, giữ yêu cầu sử dụng, tăng revision rồi so lại.
3. **Ngân sách chưa đạt:** Có cấu hình đủ đẹp nhưng quá chậm. Tìm pass/nội dung tiêu tốn bằng profiling, xác định bottleneck, sau đó mở vòng tối ưu riêng có giới hạn rõ.

Ví dụ, đổi cỡ hàng trung từ 10 lên 12 cm là quyết định thiết kế nội dung, không phải chiến thắng của AA. Nếu thay như vậy, chạy lại các hàng cần so sánh vì yêu cầu thị giác đã có dữ liệu đầu vào khác.

Không dùng “không ai nhận ra đâu” để bỏ qua bảng tên không đọc được. Ngược lại, cũng không bắt toàn bộ chữ trang trí siêu nhỏ đạt độ sắc như tiêu đề chính nếu sản phẩm không cần. Phân tầng nội dung quan trọng giúp tối ưu đúng chỗ.

### 10.3. Mẫu quyết định thật, hiện để trống kết quả

```text
DecisionId: MAB-01-DECISION-01
Execution: NOT RUN
Candidate: NOT SELECTED
Fixture revision: MAB-01-r1
Target: 1920x1080 desktop Deferred, engine/build to be filled
Evidence set: NONE
Visual gates V1..V5: NOT EVALUATED
Performance gates P1..P2: NOT MEASURED
Repeatability R1..R2: NOT VERIFIED
Known limitations: no engine run, no device timings in this document
Next action: construct fixture, validate pilot, then collect the matrix
Release recommendation: NONE
```

Một quyết định sau khi chạy nên có dạng: chọn cấu hình X cho profile Y vì vượt tất cả cổng bắt buộc ở bộ bằng chứng Z; giữ cấu hình B làm phương án dự phòng khi điều kiện C; chưa áp dụng cho mobile/VR hoặc renderer khác. Tránh câu “đã tối ưu xong đồ họa” vì bài chỉ kiểm tra một phạm vi hẹp.

### 10.4. Ngoại lệ và hợp đồng nhận bàn giao

Nếu clip hợp lệ nhưng trace không có GPU duration, giữ nguyên phần quan sát thị giác đã thu và ghi P2 **INCOMPLETE**. Không thay dữ liệu thiếu bằng 0, không dùng Frame time làm GPU time, không tuyên bố ứng viên đạt toàn bộ cổng. Người phụ trách đo nhận hồ sơ để kiểm tra khả năng thu GPU trên đúng build; nếu cần đổi công cụ hoặc môi trường, ghi phiên mới và phạm vi so sánh lại.

Hồ sơ được chuyển qua ba vai trò: người dựng giao map/Blueprint/material cùng fixture revision; người đo giao manifest, readback, RunId, clip/trace mở lại được và bảng mẫu theo từng lượt; người duyệt đối chiếu cổng, quyết định và giới hạn áp dụng. Có thể cùng một người giữ nhiều vai trò nhưng từng phần vẫn phải kiểm riêng.

| Điều kiện khi nhận | Cách xử lý hồ sơ |
|---|---|
| Chưa thực hiện lượt nào | Nhận như đặc tả thực hành, giữ NOT RUN; không gọi là kết quả benchmark |
| Readback hoặc revision không khớp | Giữ phiếu INVALID và lý do, trả đúng bước thiết lập; không đổi tên bằng chứng để hợp thức hóa |
| Đủ dữ liệu hợp lệ nhưng không cấu hình nào đạt | Giữ FAIL có giá trị; mở yêu cầu sửa nội dung/ngân sách có phiên riêng theo mục 10.2 |
| Mọi cổng đạt trên thiết bị/profile đã ghi | Chấp nhận trong đúng phạm vi bằng chứng; kiểm tra build đích trước quyết định phát hành |

Người nhận phải mở được bằng chứng gốc và truy ngược từ quyết định tới từng lượt. Bàn giao đầy đủ tài liệu không tự biến một phần chưa đo thành PASS; mọi thay đổi engine, renderer hoặc yêu cầu đầu ra đều cần đánh giá lại phạm vi kết luận.

## Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân cần kiểm tra | Hậu quả nếu kết luận vội | Cách sửa có kiểm soát |
|---|---|---|---|
| Nhập 75% nhưng ảnh không đổi | Viewport override hoặc ứng dụng ghi đè lại | So hai cấu hình thực giống nhau | Readback, xác nhận input/output trong game view |
| FPS gần như cố định ở mọi hàng | Cap/VSync hoặc CPU giới hạn | Cho rằng giảm resolution không có lợi | Tách lượt PERF, đọc Frame/Game/Draw/GPU |
| Bảng chính sắc trong UI nhưng mờ trong world | Hai đường lấy mẫu khác nhau | Kết luận AA không tác động chữ | Chấm Text Render world, UI chỉ là đối chứng phụ |
| Rail nhấp nháy ở tất cả hàng | Thanh quá mảnh, góc mẫu khó hoặc nội dung gốc | Đổ mọi lỗi cho một thuật toán | Xem baseline và fixture, thử revision mới chung |
| Chữ rung dù camera đứng | Z-fighting, exposure hoặc asset sai | Tăng AA vô hạn mà không chữa gốc | Kiểm tra khoảng text/bảng và ánh sáng cố định |
| Chữ có viền sáng tối | Sharpen hoặc tương phản quá mạnh | Nhầm viền là chi tiết phục hồi | Khóa sharpen, so crop gốc ở 100% |
| Bảng lộ lại bị lưu vệt | Vấn đề temporal hoặc dữ liệu đầu vào | Chỉ chấm ảnh đứng để bỏ qua | Xem đúng đoạn lộ ra, kiểm tra buffers ở lượt riêng |
| Clip đầu hàng đẹp hơn cuối | Khác nhịp, nhiệt, background hoặc thứ tự | Xếp hạng theo nhiễu phiên | Đảo thứ tự, ghi điều kiện, lặp đủ lượt |
| GPU time thiếu nhưng bảng có số 0 | Người điền biến thiếu thành zero | PASS hiệu năng giả | Dùng NOT MEASURED và chặn P2 |
| p95 thấp bất thường | Tính trên trung bình giây hoặc bỏ các frame chậm | Che đuôi phân phối | Dùng duration từng frame và quy tắc loại đã đặt |
| MSAA được gắn nhãn trong Deferred | Không xác minh hỗ trợ | Báo cáo một phương pháp không thực chạy | Đánh N/A, không gộp nhánh Forward |
| Sau nâng engine kết quả khác | Pipeline/default thay đổi | So số đo khác phiên bản như cùng điều kiện | Lưu engine build, lập phiên benchmark mới |

Với lỗi vệt lưu, đừng lập tức điều chỉnh hàng loạt CVar nội bộ. Đầu tiên kiểm tra camera có dịch đúng tuyến, không bị teleport ngoài thiết kế; vật liệu có thật sự tĩnh; vùng che lộ đúng; phương pháp hiệu lực đúng. Nếu fixture cơ sở đạt nhưng asset của trò chơi có animation shader thì đó là một ca thử mở rộng khác, cần mô tả đầu vào riêng.

Nếu cần nghiên cứu MSAA, tạo nhánh thử riêng dùng Forward Shading, đọc danh sách hỗ trợ và khởi động lại theo yêu cầu của engine. Epic nêu các khác biệt về tính năng và khuyến nghị profile khi chuyển renderer. Chi phí trong ví dụ của Epic không phải số đo cho MAB-01. [Epic: Forward Shading Renderer, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/forward-shading-renderer-in-unreal-engine?application_version=5.6)

## Bài thực hành

Tự làm trước khi mở phần đáp án. Mỗi bài có đầu vào riêng; không cộng số liệu giữa các bài.

### Bài 1. Tính kích thước và tránh suy luận hiệu năng

Đầu ra 2560 × 1440, primary 62,5%, secondary không đổi. Tính kích thước nội bộ lý tưởng, số pixel và tỷ lệ diện tích so với đầu ra. Có được kết luận GPU time giảm đúng theo tỷ lệ ấy không? Nêu ít nhất hai lý do.

### Bài 2. Kiểm tra một hàng không hợp lệ

Một phiếu ghi ConfigId = TSR75, nhưng readback `r.AntiAliasingMethod` trả 2, primary trả 75 và Temporal Upsampling đang bật. Output đã đúng 1920 × 1080. Người đo muốn đổi tên file ảnh thành TSR75 cho đủ bảng. Hãy quyết định trạng thái phiếu và những việc cần làm trước lượt tiếp.

### Bài 3. Chọn cấu hình từ cổng bắt buộc

Dữ liệu **giả lập**: A có độ đọc 3, lỗi ổn định 0, vệt lưu 1, Frame p95 17,2 ms, GPU p95 16,0 ms. B có độ đọc 2, lỗi ổn định 1, vệt lưu 1, Frame p95 16,1 ms, GPU p95 14,7 ms. C có độ đọc 1, lỗi ổn định 0, vệt lưu 0, Frame p95 12,5 ms, GPU p95 11,8 ms. Giả sử đủ ba lượt hợp lệ và các cổng khác đạt. Theo MAB-01, chọn ai? Vì sao không lấy trung bình điểm chất lượng để cứu A hoặc C?

### Bài 4. Tính p95 và đọc bottleneck

Một lượt có 40 mẫu Frame time: 36 mẫu 10 ms, 2 mẫu 15 ms và 2 mẫu 25 ms. Tính median, p95 nearest rank, max. Sau khi giảm primary, GPU median giảm từ 9 xuống 6 ms nhưng Game median vẫn 18 ms và Frame median khoảng 18,5 ms. Có thể nói việc giảm primary đã thất bại hoàn toàn không? Kết luận nào có căn cứ hơn?

### Bài 5. Thiết kế chẩn đoán một biến

Bạn thấy chữ chính mất nét ở mọi cấu hình nhưng rail tương đối ổn. Hãy đề xuất hai giả thuyết khác nhau, mỗi giả thuyết có một phép thay đổi kiểm soát, dữ liệu cần lưu và điều kiện bác bỏ. Không đổi cùng lúc AA, cỡ chữ, exposure và sharpen.

<details>
<summary>Đáp án và hướng tự đối chiếu bài tập</summary>

**Bài 1:** 2560 × 0,625 = 1600; 1440 × 0,625 = 900. Số pixel lý tưởng là 1.440.000. Tỷ lệ là 0,625² = 0,390625, tức 39,0625% đầu ra. Không suy ra GPU giảm 60,9375%: có công việc không tỷ lệ cùng input, có chi phí tái dựng/đầu ra, và có khả năng giới hạn CPU. Kích thước thực phải được xác minh.

**Bài 2:** Nhãn và cấu hình không khớp, nên hàng TSR75 là INVALID. Dữ liệu này có thể mô tả một cấu hình TAAU75 nếu mọi điều kiện của cấu hình đó thật sự được chứng minh, nhưng không tự đổi tên để làm đầy ma trận sau khi nhìn kết quả. Giữ phiếu gốc, lý do và bằng chứng readback; áp dụng AA method đúng, kiểm tra override rồi chạy lại bằng RunId mới.

**Bài 3:** B đạt các ngưỡng đã cho: độ đọc ít nhất 2, lỗi và vệt không quá 1, Frame không quá 16,67 ms, GPU không quá 15 ms. A vượt cả hai ngân sách; C không đạt độ đọc. Cổng bắt buộc là quan hệ đồng thời, không phải điểm tổng có thể bù trừ. Chỉ được thay cổng trong một yêu cầu/profile mới, không chỉnh ngưỡng để hợp thức hóa bảng cũ.

**Bài 4:** Median = 10 ms. Vị trí p95 = ceil(0,95 × 40) = 38; mẫu thứ 37 và 38 là 15 ms nên p95 = 15 ms; max = 25 ms. Đuôi 25 ms vẫn cần được báo. Ở phần bottleneck, giảm primary có lợi cho GPU nhưng chưa giảm đáng kể thời gian Frame vì Game còn chi phối. Có thể giữ lợi ích dự phòng GPU, đồng thời điều tra công việc CPU; chưa được hứa đạt 60 fps.

**Bài 5:** Ví dụ giả thuyết thứ nhất: hàng chữ quá nhỏ tại góc nhìn bắt buộc. Tạo revision chỉ tăng cỡ chữ, giữ camera và AA; so khả năng phân biệt nét ở cùng output. Nếu vẫn mất nét tương tự ở cỡ đủ lớn, giả thuyết chưa được hỗ trợ. Giả thuyết thứ hai: text đồng phẳng gây z-fighting. Chỉ tăng khoảng cách text khỏi nền, giữ cỡ chữ và mọi thiết lập; nếu rung biến mất ở nhiều AA thì bằng chứng nghiêng về lỗi bố trí. Hai thử nghiệm phải có mã riêng, không gộp thành một lượt.


</details>

## Câu hỏi tự kiểm tra

1. Primary 50% có nghĩa là một nửa số pixel hay một phần tư số pixel nếu cả hai chiều cùng scale?
2. Vì sao một screenshot đứng yên chưa đủ để chọn TAAU hoặc TSR?
3. Vì sao không thể đưa MSAA vào bảng desktop Deferred chỉ bằng đổi giá trị AA?
4. Một ảnh overlay `stat unit` có cung cấp p95 của cả tuyến không?
5. Readback đúng CVar đã đủ khẳng định mọi lớp override và kích thước output đều đúng chưa?
6. Tại sao lượt thu chất lượng và lượt profiling cần RunId riêng?
7. Nếu mọi hàng đều không đọc được bảng bắt buộc, bước tiếp theo có nhất thiết là tăng sharpen không?
8. Khi nâng engine hoặc đổi renderer, điều gì trong hồ sơ cần làm lại?

<details>
<summary>Gợi ý trả lời câu hỏi tự kiểm tra</summary>

1. Một phần tư theo diện tích lý tưởng: 0,5 × 0,5 = 0,25. Đó không phải tỷ lệ GPU time.
2. Cần quan sát chuyển động, vùng mới lộ ra và thời gian ổn định, không chỉ hình đã tích lũy lâu.
3. Phải có hỗ trợ renderer/nền tảng thực; nếu không, nhãn phương pháp không đại diện một phép thử hợp lệ.
4. Không. Nó là trạng thái quan sát ở một thời điểm; p95 cần chuỗi mẫu và quy tắc phân vị đã khai báo.
5. Chưa. Cần kiểm tra camera/volume/game settings, screen-percentage policy và output thực.
6. Công cụ ghi hình có thể làm thay đổi tải; hai mode có mục tiêu và giới hạn frame rate khác nhau.
7. Không. Kiểm tra cỡ chữ, bố trí, font, khoảng cách, contrast và z-fighting trước; sửa có kiểm soát.
8. Lập phiên mới, ghi build/renderer mới, kiểm tra hỗ trợ và cài đặt hiệu lực, chạy lại dữ liệu liên quan. Không gộp số cũ như cùng điều kiện.

</details>

## Checklist nghiệm thu

- [ ] H1, yêu cầu đọc bảng tên và phạm vi desktop Deferred được giữ đúng.
- [ ] Đã ghi engine build, RHI, GPU, driver, build type và fixture revision thực.
- [ ] Fixture có 13 thanh, bảng chính ba cỡ chữ, bảng lộ lại và khối che.
- [ ] Chữ đúng chiều, đủ glyph, không z-fighting trước khi thử AA.
- [ ] Camera không nhận input tay, chạy đúng tuyến và các mốc 4/7/13/16/20 giây.
- [ ] Output được xác minh, không chỉ chép kích thước tab editor.
- [ ] Các biến ánh sáng, hậu kỳ, sharpen và scalability ngoài biến thử được khóa.
- [ ] Mỗi ConfigId có readback; cấu hình sai được ghi INVALID kèm lý do.
- [ ] QUALITY và PERF có bộ RunId, cách giới hạn nhịp và bằng chứng riêng.
- [ ] Đủ ba lượt hợp lệ; giữ cả dữ liệu xấu có ý nghĩa, không chọn một frame thuận lợi.
- [ ] Median/p95/max có đơn vị, N và công thức; không dùng số 0 cho dữ liệu chưa đo.
- [ ] Chất lượng đứng yên, ổn định chuyển động và vệt lưu được chấm riêng.
- [ ] Quyết định dựa trên cổng bắt buộc, không lấy tốc độ bù cho chữ không đọc được.
- [ ] Có hạn chế và phạm vi áp dụng; chưa chạy thì vẫn ghi NOT RUN/NOT MEASURED.
- [ ] Không coi bài thử này là Content QA toàn module hoặc phê duyệt phát hành trò chơi.

## Ghi nhớ khi bàn giao

**Kết luận:** Chọn bằng yêu cầu nội dung, điều kiện thử đã khóa và bằng chứng mở lại được, không bằng tên thuật toán. MAB-01 chỉ được đánh dấu đạt sau khi thực sự chạy; bản thiết kế này chưa chứng minh chất lượng hay hiệu năng của cấu hình nào.

## Tài liệu tham khảo

Đã đối chiếu nhánh UE 5.6. Các trang giải thích tính năng/công cụ, không phải số đo MAB-01.

- [Anti-Aliasing and Upscaling](https://dev.epicgames.com/documentation/en-us/unreal-engine/anti-aliasing-and-upscaling-in-unreal-engine?application_version=5.6): đối chiếu phương pháp, bảng hỗ trợ theo renderer/nền tảng và nhóm chất lượng AA trước khi lập ma trận.
- [Screen Percentage with Temporal Upscale](https://dev.epicgames.com/documentation/en-us/unreal-engine/screen-percentage-with-temporal-upscale-in-unreal-engine?application_version=5.6): tra vị trí primary/secondary trong pipeline và sự khác nhau giữa upscale không gian với TAAU.
- [Temporal Super Resolution](https://dev.epicgames.com/documentation/en-us/unreal-engine/temporal-super-resolution-in-unreal-engine?application_version=5.6): tra giới hạn tích lũy chi tiết theo độ phân giải và nhịp frame; không lấy ví dụ hiệu năng của Epic làm kết quả fixture.
- [Temporal Upscalers](https://dev.epicgames.com/documentation/en-us/unreal-engine/temporal-upscalers-in-unreal-engine?application_version=5.6): tra visualization đầu vào/đầu ra, depth và velocity để khoanh nguyên nhân vệt lưu trong lượt chẩn đoán riêng.
- [Rendering Settings](https://dev.epicgames.com/documentation/en-us/unreal-engine/rendering-settings-in-the-unreal-engine-project-settings?application_version=5.6): đối chiếu AA method, Temporal Upsampling và các mặc định hậu kỳ với cấu hình hiệu lực của phiên game.
- [Console Variables Reference](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-console-variables-reference?application_version=5.6): tra giá trị AA, screen percentage, dynamic resolution và giới hạn ngữ cảnh như r.SetRes; luôn truy vấn lại trên build thực.
- [Stat Commands](https://dev.epicgames.com/documentation/en-us/unreal-engine/stat-commands-in-unreal-engine?application_version=5.6): phân biệt chỉ số Frame/Game/Draw/GPU để định hướng kiểm tra; một ảnh overlay không thay chuỗi mẫu p95.
- [Unreal Insights](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-insights-in-unreal-engine?application_version=5.6) và [Trace Quick Start](https://dev.epicgames.com/documentation/en-us/unreal-engine/trace-quick-start-guide-in-unreal-engine?application_version=5.6): tra phiên ghi, kênh hoạt động, bookmark và cách mở lại trace để kiểm tra đúng khoảng tuyến.
- [Forward Shading Renderer](https://dev.epicgames.com/documentation/en-us/unreal-engine/forward-shading-renderer-in-unreal-engine?application_version=5.6): tra điều kiện bật renderer và MSAA, khởi động lại cùng các khác biệt tính năng; giữ nhánh này ngoài ma trận Deferred.
