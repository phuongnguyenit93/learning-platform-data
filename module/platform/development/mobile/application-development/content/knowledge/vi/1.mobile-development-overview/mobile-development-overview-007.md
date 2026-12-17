# Vai trò của cửa hàng ứng dụng, kênh phân phối và quản lý phiên bản

Khi phát triển ứng dụng di động, viết xong mã nguồn và tạo được tệp cài đặt mới chỉ là một phần công việc. Ứng dụng còn phải đến đúng nhóm người dùng, được cài đặt một cách đáng tin cậy, tiếp tục nhận bản cập nhật và hoạt động khi hệ điều hành hoặc dịch vụ phía máy chủ thay đổi. Vì vậy, **phân phối ứng dụng** và **quản lý phiên bản** là các khâu của quy trình phát triển, kiểm thử và phát hành ứng dụng trên Android và iOS.

Bài này giải thích vai trò của cửa hàng ứng dụng, các kênh phân phối phổ biến, cách nhận diện một bản phát hành và quy trình đưa phiên bản mới đến người dùng. Các ví dụ có xét đến SDK gốc, quyền truy cập, dữ liệu ngoại tuyến, tác vụ nền và khả năng tương thích với dịch vụ phía máy chủ. Dù ứng dụng được viết bằng công nghệ gốc hay đa nền tảng, các yêu cầu về ký ứng dụng, phiên bản, kiểm thử và phân phối vẫn cần được xử lý cho từng hệ điều hành.

## 1. Phân biệt các khái niệm

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Cửa hàng ứng dụng (app store)** | Nền tảng tiếp nhận, kiểm tra theo chính sách, giới thiệu và cung cấp ứng dụng cho người dùng. | Google Play trên Android; App Store trên iOS. |
| **Kênh phân phối (distribution channel)** | Cách và phạm vi một bản ứng dụng được cung cấp cho một nhóm người dùng. | Kiểm thử nội bộ, beta giới hạn, phát hành công khai, triển khai cho nhân viên doanh nghiệp. |
| **Bản dựng (build)** | Sản phẩm đầu ra từ một lần biên dịch và đóng gói, có cấu hình, mã và mã định danh bản dựng cụ thể. | Build Android `205` được tạo từ một commit xác định. |
| **Bản phát hành (release)** | Một build hoặc tập hợp build đã được phê duyệt để phân phối qua kênh và phạm vi xác định. | Phiên bản `2.3.0` phát hành cho 10% người dùng đủ điều kiện. |
| **Phiên bản (version)** | Thông tin giúp phân biệt các lần thay đổi ứng dụng và xác định thứ tự cập nhật. | `2.3.0` là phiên bản hiển thị; `205` là mã build nội bộ. |
| **Triển khai theo đợt (staged/phased rollout)** | Cho một phần người dùng đủ điều kiện nhận cập nhật trước, theo dõi rồi mở rộng phạm vi. | Phát hành từ nhóm nhỏ đến toàn bộ người dùng sau khi kiểm tra tỷ lệ lỗi. |

Một **kênh phân phối** không nhất thiết là một **cửa hàng ứng dụng**. Ví dụ, nhóm kiểm thử có thể nhận build qua TestFlight hoặc một dịch vụ phân phối thử nghiệm; doanh nghiệp có thể cài ứng dụng cho thiết bị do mình quản lý; người dùng Android có thể cài gói APK từ một nguồn khác nếu thiết bị và chính sách cho phép. Mỗi đường đi mang theo điều kiện kỹ thuật, mức độ kiểm soát và trách nhiệm bảo mật khác nhau.

## 2. Vì sao cửa hàng ứng dụng quan trọng?

### 2.1. Điểm tiếp cận và khám phá sản phẩm

Cửa hàng cung cấp công cụ tìm kiếm, phân loại, trang giới thiệu, ảnh chụp màn hình, đánh giá và thông tin hỗ trợ. Nhờ vậy, người dùng có thể tìm ứng dụng, xem mục đích và quyết định cài đặt. Với nhóm phát triển, chất lượng mô tả, hình ảnh, từ khóa phù hợp và phản hồi của người dùng ảnh hưởng đến khả năng tiếp cận sản phẩm.

Tuy nhiên, **được duyệt lên cửa hàng không đồng nghĩa ứng dụng sẽ có nhiều lượt tải**. Khám phá sản phẩm còn phụ thuộc vào nhu cầu, trải nghiệm, hỗ trợ và hoạt động tiếp thị.

### 2.2. Xác minh nguồn gốc và đặt ra yêu cầu phát hành

Các cửa hàng phổ biến sử dụng quy trình đăng ký nhà phát triển, yêu cầu ký ứng dụng, kiểm tra tính phù hợp với chính sách và cung cấp cơ chế báo cáo vi phạm. Điều này giúp xây dựng một lớp tin cậy giữa nhà phát triển và người cài đặt. Việc xem xét có thể liên quan đến quyền riêng tư, nội dung, hành vi thu thập dữ liệu, thanh toán hoặc các quyền nhạy cảm.

Lớp bảo vệ này **không bảo đảm mọi ứng dụng đều an toàn tuyệt đối**. Nhóm phát triển vẫn chịu trách nhiệm kiểm thử, bảo vệ dữ liệu, cấu hình quyền truy cập tối thiểu, quản lý khóa ký và xử lý lỗ hổng sau khi ứng dụng đã xuất bản.

### 2.3. Cung cấp bản cập nhật có kiểm soát

Với các ứng dụng đã cài, cửa hàng thường là nơi thiết bị kiểm tra và tải bản mới. Cơ chế cập nhật dựa vào danh tính ứng dụng, chữ ký hợp lệ và số hiệu phiên bản đáp ứng quy tắc của nền tảng. Tùy cửa hàng, nhà phát triển có thể chọn thời điểm mở phát hành, phân phối theo tỷ lệ hoặc nhóm người dùng và theo dõi tình trạng triển khai.

Các khả năng này đặc biệt hữu ích khi bản mới thay đổi cơ sở dữ liệu ngoại tuyến, quyền truy cập, logic tác vụ nền hoặc cách giao tiếp với API. Một lỗi xuất hiện ở nhóm nhỏ có thể được phát hiện trước khi cập nhật diện rộng.

### 2.4. Dịch vụ vận hành sau phát hành

Cửa hàng có thể cung cấp thống kê lượt cài đặt, báo cáo sự cố, phản hồi, cơ chế mua hàng hoặc thuê bao và công cụ quản lý phiên bản. Độ sâu của các dịch vụ khác nhau giữa nền tảng và loại tài khoản. Không nên xem thống kê từ cửa hàng là nguồn quan sát duy nhất: ứng dụng thường cần bổ sung telemetry, giám sát API, tỷ lệ crash, lỗi đồng bộ và kênh hỗ trợ người dùng, trên cơ sở tuân thủ yêu cầu quyền riêng tư.

## 3. Những kênh phân phối phổ biến

### 3.1. Trên Android

| Kênh | Đối tượng phù hợp | Điểm cần quản lý |
|---|---|---|
| **Google Play — kiểm thử nội bộ** | Nhân sự phát triển, QA, người thử được chỉ định. | Danh sách người thử, quyền truy cập bản thử, tính đúng đắn của build. |
| **Google Play — kiểm thử kín/mở** | Nhóm beta giới hạn hoặc nhóm người thử đủ điều kiện tham gia rộng hơn. | Phản hồi, lỗi thực tế, khả năng tương thích thiết bị trước khi ra production. |
| **Google Play — production** | Người dùng cuối đủ điều kiện theo phạm vi phát hành. | Chính sách cửa hàng, nội dung trang ứng dụng, rollout, hỗ trợ và cập nhật. |
| **Managed Google Play / quản lý thiết bị doanh nghiệp** | Thiết bị hoặc tài khoản thuộc tổ chức quản lý. | Quyền phân phối nội bộ, cấu hình quản trị, cập nhật theo chính sách doanh nghiệp. |
| **Phân phối APK trực tiếp hoặc qua cửa hàng khác** | Môi trường cho phép cài từ nguồn tương ứng, thiết bị chuyên dụng, thị trường/kênh đối tác. | Nguồn tải đáng tin cậy, ký gói, tính toàn vẹn, cơ chế cập nhật và hỗ trợ người dùng. |

Khi phát hành qua Google Play, định dạng tải lên thường là **Android App Bundle (`.aab`)**; Google Play tạo các gói cài đặt phù hợp để cung cấp đến thiết bị. Với phân phối trực tiếp, tệp cài đặt phổ biến là **APK (`.apk`)**. AAB và APK không thay thế nhau trong mọi kênh: cần chọn định dạng theo yêu cầu của nơi tiếp nhận.

Với **Play App Signing**, cần phân biệt **khóa dùng ký bản tải lên (upload key)** và **khóa ký ứng dụng phân phối cho thiết bị (app signing key)**. Việc bảo quản khóa và quản trị quyền truy cập là một phần của quy trình phát hành. Nếu chuyển sang kênh khác, phải lập kế hoạch để danh tính chữ ký vẫn cho phép người dùng cập nhật hợp lệ; không nên mặc định APK ký bằng một khóa bất kỳ sẽ cập nhật được bản cài từ Play.

### 3.2. Trên iOS

| Kênh | Đối tượng phù hợp | Điểm cần quản lý |
|---|---|---|
| **App Store** | Ứng dụng công khai cho người dùng đủ điều kiện. | Xét duyệt, thông tin quyền riêng tư, metadata và lịch phát hành. |
| **TestFlight** | Nhân sự nội bộ và nhóm thử nghiệm beta được mời. | Thời hạn hiệu lực build thử, quyền mời, phản hồi và quy trình xem xét dành cho thử nghiệm bên ngoài khi áp dụng. |
| **Custom Apps qua Apple Business Manager / School Manager** | Các tổ chức hoặc trường học được chỉ định. | Phân phối tới tổ chức đúng đối tượng, quản lý thiết bị/tài khoản và quy trình phê duyệt tương ứng. |
| **Phân phối nội bộ doanh nghiệp / Ad Hoc** | Trường hợp doanh nghiệp hoặc thiết bị thử đáp ứng điều kiện chương trình Apple. | Chứng chỉ, provisioning, danh sách thiết bị khi yêu cầu, phạm vi sử dụng hợp lệ. |
| **Các phương án phân phối thay thế được nền tảng hỗ trợ** | Trường hợp thỏa điều kiện khu vực và chương trình áp dụng. | Quy định địa phương, điều kiện tham gia, ký ứng dụng, cài đặt và cập nhật riêng. |

Trên iOS, **khả năng phân phối ngoài App Store có điều kiện và thay đổi theo khu vực, phiên bản hệ điều hành, loại chương trình và chính sách Apple**. Không được suy luận rằng mọi ứng dụng iOS đều có thể đăng một tệp `.ipa` lên website và cho mọi người cài đặt giống như APK Android. Trước khi chọn kênh, cần kiểm tra hướng dẫn hiện hành của Apple cho đúng hình thức phân phối.

### 3.3. Chọn kênh theo mục tiêu

| Nhu cầu | Hướng lựa chọn thường hợp lý | Câu hỏi phải trả lời |
|---|---|---|
| Kiểm tra chức năng trước khi ra mắt | Track thử nghiệm của Google Play, TestFlight hoặc hệ thống phân phối build thử. | Ai được cài? Cách thu thập lỗi và thu hồi quyền truy cập? |
| Ra mắt sản phẩm đại chúng | Kênh công khai phù hợp với Android/iOS và thị trường mục tiêu. | Thời gian xét duyệt, yêu cầu chính sách, phạm vi quốc gia/thiết bị? |
| Ứng dụng cho nhân viên công ty | Phân phối được quản lý cho doanh nghiệp. | Thiết bị do ai quản lý? Nhân viên rời công ty thì thu hồi quyền ra sao? |
| Ứng dụng trên thiết bị Android chuyên dụng, hoạt động ngoại tuyến | Kênh doanh nghiệp hoặc APK trực tiếp nếu phù hợp. | Thiết bị nhận hotfix và xác minh chữ ký thế nào khi mạng yếu? |
| Cần phát hành ở nhiều cửa hàng/khu vực | Quy trình nhiều kênh với cấu hình, kiểm thử và giám sát riêng. | Các kênh có cùng khóa ký, cùng build, cùng dịch vụ thanh toán và lịch cập nhật không? |

**Nguyên tắc:** chọn kênh từ nhu cầu người dùng, môi trường thiết bị, yêu cầu pháp lý/chính sách và khả năng vận hành cập nhật; không chọn chỉ vì thao tác đăng tải ban đầu có vẻ dễ hơn.

## 4. Quản lý phiên bản: nhận biết bản nào đang chạy

### 4.1. Phiên bản hiển thị và mã bản dựng là hai việc khác nhau

Người dùng thường thấy chuỗi như `2.3.0`; hệ thống phân phối còn cần một định danh build để phân biệt lần cập nhật. Hai thông tin này phục vụ các mục tiêu khác nhau:

- **Phiên bản hiển thị:** mô tả mốc tính năng/sửa lỗi, giúp người dùng và bộ phận hỗ trợ trao đổi dễ hiểu. Nhóm có thể áp dụng quy ước `MAJOR.MINOR.PATCH` (`2.3.1`), nhưng đây là quy ước quản lý sản phẩm, không phải một định dạng SemVer bắt buộc cho mọi cửa hàng.
- **Mã build:** xác định lần đóng gói và hỗ trợ quy tắc tải lên/cập nhật; có thể khác giữa Android và iOS dù cùng phát hành một tập tính năng.
- **Mã nguồn và artefact:** commit, nhánh hoặc tag, cấu hình build, mã băm tệp phát hành giúp truy tìm chính xác một bản khi xử lý sự cố. Chỉ lưu chuỗi `2.3.0` là chưa đủ.

| Thuộc tính | Android | iOS |
|---|---|---|
| Định danh ứng dụng | `applicationId` / tên package; cần được quản lý ổn định cho chuỗi cập nhật. | Bundle identifier (`CFBundleIdentifier`); cần nhất quán với cấu hình phân phối. |
| Phiên bản hiển thị | `versionName`, ví dụ `2.3.0`. | `CFBundleShortVersionString`, ví dụ `2.3.0`. |
| Mã bản dựng | `versionCode`, số nguyên; bản cập nhật phát hành qua Play phải tuân thủ thứ tự tăng. | `CFBundleVersion`; quản lý tăng theo quy tắc tải build của App Store Connect, đặc biệt khi tải các build của cùng phiên bản. |
| Định dạng phân phối thường gặp | `.aab` trên Google Play; `.apk` ở một số kênh khác. | `.ipa` được gửi qua quy trình phân phối iOS được hỗ trợ. |

Ví dụ, cùng một lần ra mắt tính năng có thể dùng **Android `versionName=2.3.0`, `versionCode=205`** và **iOS `CFBundleShortVersionString=2.3.0`, `CFBundleVersion=105`**. Không có yêu cầu hai mã build phải bằng nhau. Điều quan trọng là xác định được build nào tạo từ nguồn nào, có chữ ký gì và đã đến tay nhóm người dùng nào.

### 4.2. Quy tắc đặt phiên bản và nhánh phát hành

Một quy ước dễ duy trì là:

- **MAJOR:** thay đổi lớn về trải nghiệm hoặc giao diện/hợp đồng tương thích, theo chính sách của nhóm.
- **MINOR:** bổ sung tính năng tương thích với hệ thống hiện có.
- **PATCH:** sửa lỗi, tinh chỉnh nhỏ, bản vá bảo mật.

Ví dụ: `2.2.4` → `2.3.0` khi thêm chế độ đồng bộ ngoại tuyến; `2.3.0` → `2.3.1` khi sửa lỗi danh sách bị nhân đôi. **Không đổi mỗi chuỗi hiển thị mà quên tăng mã build theo yêu cầu nền tảng.** Trong CI/CD, nên tự động hóa việc kiểm tra định danh, chuỗi phiên bản và mã build đã từng xuất bản để tránh gửi nhầm gói.

Một bản thử có thể giữ cùng phiên bản hiển thị nhưng dùng mã build mới, chẳng hạn `2.3.0 (105)` → `2.3.0 (106)`. Sau khi phát hành `2.3.1`, nhóm cần lưu mối liên hệ giữa bản thử, bản được xét duyệt và bản đã phát hành thực tế; không giả định mọi build được tải lên đều đã đến người dùng.

### 4.3. Tương thích quan trọng hơn số phiên bản đẹp

Ứng dụng di động không cập nhật đồng thời như một website: người dùng có thể giữ phiên bản cũ trong nhiều tuần, tắt tự động cập nhật, mất mạng hoặc dùng hệ điều hành chưa được hỗ trợ. Khi nâng cấp, cần xét ít nhất bốn chiều:

1. **Ứng dụng ↔ API phía máy chủ:** API mới có tiếp tục phục vụ client cũ không? Nếu bỏ một trường JSON hoặc thay đổi cơ chế xác thực, bản đã cài có thể hỏng trước khi kịp cập nhật.
2. **Ứng dụng ↔ dữ liệu trên thiết bị:** khi đổi schema cơ sở dữ liệu ngoại tuyến, migration có bảo toàn ghi chú, tệp đính kèm và hàng đợi chưa đồng bộ không?
3. **Ứng dụng ↔ hệ điều hành:** SDK mục tiêu, quyền truy cập, giới hạn tác vụ nền và chính sách thông báo có thể thay đổi giữa các bản Android/iOS.
4. **Ứng dụng ↔ dịch vụ và kênh phân phối:** chứng chỉ, push notification, đăng nhập, mua hàng trong ứng dụng hoặc cơ chế cấp phép có phụ thuộc cấu hình riêng cho từng môi trường không?

Ví dụ, server chuyển từ `GET /notes` sang `GET /v2/notes` ngay trong ngày ra mắt, trong khi một nửa người dùng chưa cập nhật. Nếu xóa endpoint cũ lập tức, bản cũ có thể không đồng bộ. Cách an toàn hơn là **triển khai server tương thích trước**, cho cả hai phiên bản cùng hoạt động một thời gian, đo tỷ lệ client đã nâng cấp rồi mới lên kế hoạch loại bỏ endpoint cũ.

## 5. Quy trình phát hành từ build đến người dùng

```mermaid
flowchart TD
    A[Chốt tính năng và phiên bản] --> B[Build và ký ứng dụng]
    B --> C[Kiểm thử chức năng, thiết bị và nâng cấp dữ liệu]
    C --> D{Đạt tiêu chí phát hành?}
    D -->|Chưa| A
    D -->|Đạt| E[Phân phối nội bộ / beta]
    E --> F[Chuẩn bị metadata và gửi xét duyệt nếu cần]
    F --> G[Phát hành có kiểm soát]
    G --> H[Theo dõi crash, API, đồng bộ và phản hồi]
    H --> I{Chỉ số đạt ngưỡng?}
    I -->|Có| J[Mở rộng phát hành]
    I -->|Không| K[Tạm dừng mở rộng và xử lý lỗi]
    K --> L[Build bản vá với mã build mới]
    L --> C
```

### Bước 1 — Chốt nội dung và khả năng tương thích

Đóng danh sách tính năng, xác định thiết bị/hệ điều hành hỗ trợ, thay đổi quyền, API, dữ liệu cục bộ và kế hoạch chuyển đổi. Nếu phát hành Android và iOS cùng lúc, kiểm tra tính năng có hoạt động tương đương ở cả hai hệ điều hành hay không; một tính năng tác vụ nền có thể chịu giới hạn khác nhau.

### Bước 2 — Tạo artefact có thể truy vết

Biên dịch bản release, cấu hình chính xác environment, định danh ứng dụng, số hiệu build và ký bằng danh tính phù hợp. Trong pipeline, quản lý khóa hoặc chứng chỉ qua kho bí mật và phân quyền hạn chế; ghi lại commit/tag, thời điểm, mã băm artefact và kết quả kiểm thử. Không đưa khóa ký hay thông tin nhạy cảm vào repository.

### Bước 3 — Kiểm thử đúng đường nâng cấp thực tế

Ngoài cài mới, phải thử **nâng từ phiên bản người dùng đang chạy**: giữ dữ liệu ngoại tuyến, xử lý đồng bộ dở dang, đổi quyền, hủy/khởi tạo lại công việc nền và khôi phục khi mất mạng. Thử thiết bị thật, các phiên bản OS còn hỗ trợ và điều kiện mạng bất ổn; kiểm tra bản cũ vẫn tương tác an toàn với backend mới.

### Bước 4 — Chạy thử qua kênh giới hạn

Mời QA và người dùng thử, quy định thời gian nhận phản hồi, ghi nhận crash và các hành vi khó tái hiện. Bản beta phải được nhận diện rõ để tránh nhầm với production. Số liệu thử nghiệm chỉ có ý nghĩa khi nhóm biết **build, kênh, thiết bị và nhóm người dùng** tương ứng.

### Bước 5 — Chuẩn bị thông tin cửa hàng và xét duyệt

Kiểm tra tên, mô tả, ảnh chụp màn hình, thông tin liên hệ, khai báo quyền riêng tư và việc sử dụng quyền, phân loại độ tuổi, nội dung bản cập nhật và yêu cầu chính sách liên quan đến sản phẩm. Quy trình và thời gian xét duyệt có thể khác theo cửa hàng, loại ứng dụng và từng lần gửi, vì vậy lịch ra mắt cần có khoảng dự phòng.

### Bước 6 — Phát hành theo đợt và giám sát

Nếu kênh hỗ trợ, mở bản mới cho nhóm nhỏ trước rồi tăng dần. Theo dõi tỷ lệ crash, ANR trên Android, lỗi đăng nhập, thời gian khởi động, lỗi đồng bộ, tỷ lệ hoàn thành tác vụ quan trọng và khiếu nại hỗ trợ. So sánh theo **phiên bản/build và hệ điều hành**, tránh đánh giá chỉ dựa vào tổng lượt cài đặt.

### Bước 7 — Ứng phó sự cố sau khi phát hành

Khi phát hiện lỗi nặng, có thể tạm dừng mở rộng rollout nếu kênh cho phép, vô hiệu hóa tính năng qua cấu hình từ xa đã chuẩn bị, khắc phục phía server hoặc gửi bản vá mới. **Không mặc định cửa hàng có thể tự động hạ cấp ứng dụng đã cài về build cũ:** trên nhiều luồng cập nhật, thiết bị chỉ chấp nhận phiên bản/build mới đáp ứng quy tắc tăng. Bản vá thường cần mã build cao hơn; migration dữ liệu cũng phải xét trường hợp không thể quay lại schema cũ.

## 6. Ví dụ: phát hành ứng dụng ghi chú có chế độ ngoại tuyến

Giả sử nhóm phát triển **Sổ tay cá nhân**, một ứng dụng Android và iOS cho phép tạo ghi chú khi mất mạng, lưu dữ liệu trên thiết bị và đồng bộ khi kết nối trở lại. Phiên bản hiện tại là `1.4.2`; bản `1.5.0` bổ sung đính kèm ảnh và lịch đồng bộ nền.

**Các rủi ro cần giải quyết trước khi công bố:**

- **Dữ liệu ngoại tuyến:** cơ sở dữ liệu phải bổ sung thông tin tệp đính kèm mà không làm mất ghi chú cũ. Bản cập nhật không được xóa hàng đợi thao tác chưa đồng bộ.
- **Quyền truy cập:** cơ chế chọn ảnh nên xin quyền phù hợp và giải thích rõ nhu cầu; hành vi giữa các phiên bản hệ điều hành phải được kiểm tra.
- **Tác vụ nền:** Android và iOS có chính sách lập lịch, giới hạn thời gian và điều kiện chạy khác nhau. Không hứa đồng bộ đúng một thời điểm cố định nếu hệ điều hành không bảo đảm.
- **API:** server mới phải tiếp tục xử lý yêu cầu từ ứng dụng `1.4.2` trong giai đoạn người dùng chuyển dần sang `1.5.0`.
- **Kênh phát hành:** dùng nhóm thử nội bộ trước, sau đó beta giới hạn, rồi phát hành công khai theo phạm vi được hỗ trợ.

Nhóm có thể ghi nhật ký phát hành như sau (các mã build chỉ là ví dụ):

| Giai đoạn | Phiên bản hiển thị | Android `versionCode` | iOS `CFBundleVersion` | Điều kiện chuyển bước |
|---|---|---:|---:|---|
| QA nội bộ | `1.5.0` | 150 | 80 | Kiểm tra cài mới, cập nhật từ `1.4.2`, dữ liệu ngoại tuyến và đồng bộ. |
| Beta sau sửa lỗi | `1.5.0` | 151 | 81 | Không còn lỗi nghiêm trọng, số liệu và phản hồi đạt tiêu chí của nhóm. |
| Phát hành công khai | `1.5.0` | 152 | 82 | Build đã được chấp thuận cho kênh tương ứng và có kế hoạch giám sát. |
| Hotfix nếu phát hiện lỗi | `1.5.1` | 153 | 83 | Vá lỗi, thử đường nâng cấp trên dữ liệu thật mô phỏng, kiểm soát rollout. |

Ba bản `1.5.0` ở bảng trên **không phải cùng một build**; chỉ bản được chọn phát hành mới là căn cứ đánh giá lỗi của nhóm người dùng production. Nếu build `152` làm mất dữ liệu chưa đồng bộ khi nâng cấp, việc dừng phát hành chỉ giúp giới hạn số người bị ảnh hưởng. Nhóm còn phải bảo vệ dữ liệu của người đã cài, phát hành cách khôi phục khả thi và sửa migration bằng build mới.

## 7. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Tăng `versionName` nhưng không tăng `versionCode` hoặc mã build theo quy tắc nền tảng. | Tải lên bị từ chối hoặc chuỗi cập nhật không hợp lệ. | Tự động kiểm tra phiên bản trong pipeline và đối chiếu lịch sử phát hành. |
| Đánh đồng bản đã upload, bản đã duyệt và bản người dùng đang chạy. | Đánh giá sai phạm vi sự cố và kế hoạch hỗ trợ. | Lưu trạng thái của từng kênh, build, phạm vi rollout và chỉ số cài đặt thực tế. |
| Thử cài mới nhưng không thử nâng cấp. | Mất dữ liệu, lỗi migration, xung đột hàng đợi đồng bộ. | Tạo bộ dữ liệu cũ đại diện và thử nâng cấp trên thiết bị. |
| Thay đổi API hoặc quyền đột ngột. | Ứng dụng cũ ngừng hoạt động; bản mới lỗi trên một số OS. | Thiết kế tương thích theo giai đoạn, kiểm thử nhiều phiên bản và thiết bị. |
| Phát hành trực tiếp mà không có kế hoạch thu hồi sự cố. | Lỗi nhanh chóng lan ra số lượng lớn người dùng. | Rollout theo đợt, chuẩn bị cơ chế tạm dừng, feature flag và bản vá. |
| Phân phối APK/IPA không theo kênh được hỗ trợ hoặc quản lý khóa sơ sài. | Người dùng không cài/cập nhật được, tăng rủi ro giả mạo và mất quyền kiểm soát phát hành. | Xác nhận điều kiện kênh, danh tính ứng dụng, khóa ký và cách cập nhật trước khi gửi build. |

## 8. Checklist trước khi bấm phát hành

- [ ] Đã chọn đúng kênh và nhóm người nhận cho Android, iOS; đã xác nhận điều kiện phân phối và xét duyệt hiện hành.
- [ ] Định danh ứng dụng, thông tin phiên bản, mã build, chữ ký và cấu hình production hợp lệ.
- [ ] Build có thể truy vết tới commit/tag và kết quả kiểm thử; thông tin khóa ký được quản lý an toàn.
- [ ] Đã thử cả cài mới và cập nhật từ các phiên bản còn được hỗ trợ, kể cả dữ liệu offline chưa đồng bộ.
- [ ] API phía máy chủ tương thích với các phiên bản cũ trong thời gian chuyển tiếp.
- [ ] Đã kiểm tra quyền, thông báo, tác vụ nền và hành vi theo các phiên bản Android/iOS mục tiêu.
- [ ] Metadata, khai báo quyền riêng tư, mô tả cập nhật và kênh hỗ trợ đã được chuẩn bị.
- [ ] Có tiêu chí cho phép mở rộng rollout, chỉ số giám sát và người chịu trách nhiệm xử lý sự cố.
- [ ] Có phương án dừng rollout, sửa lỗi và phát hành hotfix với mã build mới khi cần.

## 9. Tự kiểm tra kiến thức

**Câu hỏi 1.** Vì sao bản `2.0.0` tải lên cửa hàng không nhất thiết là bản đang chạy trên mọi thiết bị?

**Câu hỏi 2.** Đội phát triển vừa bổ sung trường bắt buộc vào API đăng nhập. Vì sao thay đổi server phải được phối hợp với lịch cập nhật ứng dụng?

**Câu hỏi 3.** Bản Android phát hành công khai đã dùng `versionCode=310`. Nhóm phát hiện lỗi và muốn phát hành hotfix hiển thị là `2.0.1`, nhưng đặt `versionCode=309`. Rủi ro là gì?

**Câu hỏi 4.** Một ứng dụng chạy trên thiết bị doanh nghiệp Android và có lúc mất mạng trong nhiều ngày. Khi chọn kênh phân phối, cần xác định thêm những điều gì ngoài cách cài đặt lần đầu?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Bản tải lên có thể đang chờ duyệt, được phát hành theo đợt, chưa tới một số quốc gia/thiết bị hoặc người dùng chưa cập nhật.
2. Phiên bản cũ vẫn được sử dụng; thay đổi phá vỡ hợp đồng API sẽ khiến client cũ lỗi. Nên triển khai khả năng tương thích và chuyển đổi có giám sát.
3. Quy tắc cập nhật bằng mã build tăng trên Google Play không được đáp ứng; cần chọn `versionCode` hợp lệ cao hơn mã đã dùng.
4. Cần xác định ai kiểm soát thiết bị và nguồn cài; cách phân phối hotfix khi ngoại tuyến, kiểm tra chữ ký, bảo vệ dữ liệu, quản lý phiên bản, giám sát và hỗ trợ khi kết nối trở lại.

</details>

## 10. Tài liệu chính thức để kiểm tra quy định hiện hành

Quy định cửa hàng, yêu cầu SDK mục tiêu, điều kiện chương trình phân phối và biểu mẫu quyền riêng tư thay đổi theo thời gian. Khi chuẩn bị một bản phát hành thực tế, hãy kiểm tra trực tiếp các tài liệu của nền tảng thay vì chỉ dựa vào ví dụ trong bài:

- [Android Developers — Publish your app](https://developer.android.com/studio/publish)
- [Google Play Console Help — Release your app](https://support.google.com/googleplay/android-developer/answer/9859751)
- [Android Developers — Version your app](https://developer.android.com/studio/publish/versioning)
- [Apple Developer — Distribute your app](https://developer.apple.com/distribute/)
- [Apple Developer — App Store Connect](https://developer.apple.com/app-store-connect/)
- [Apple Developer — TestFlight](https://developer.apple.com/testflight/)

Kết quả cần đạt sau bài học là hiểu **cửa hàng tạo ra cơ chế tiếp cận và cập nhật đáng tin cậy**, **kênh phân phối xác định ai nhận bản nào**, còn **quản lý phiên bản và khả năng tương thích** bảo đảm người dùng chuyển giữa các bản ứng dụng mà không làm gián đoạn trải nghiệm hay mất dữ liệu.
