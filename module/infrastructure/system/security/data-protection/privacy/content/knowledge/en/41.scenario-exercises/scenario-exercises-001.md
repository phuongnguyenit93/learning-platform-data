# Thiết kế biểu mẫu đăng ký tài khoản

## 1. Tình huống: đăng ký nhanh nhưng vẫn tôn trọng quyền riêng tư

Một nhóm sản phẩm đang xây dựng nền tảng học trực tuyến **LearnSpace**. Người dùng có thể là học viên trưởng thành, học sinh chưa thành niên hoặc phụ huynh/người giám hộ tạo và quản lý tài khoản cho trẻ. Nhóm muốn thiết kế biểu mẫu đăng ký mới để giảm bỏ dở trong quá trình tạo tài khoản, đồng thời bảo vệ dữ liệu cá nhân ngay từ bước đầu.

Bản thiết kế ban đầu yêu cầu người dùng nhập họ tên đầy đủ, ngày sinh, giới tính, số điện thoại, email, địa chỉ nhà, trường học, nghề nghiệp của phụ huynh, ảnh giấy tờ tùy thân và mật khẩu. Một checkbox duy nhất có nội dung “Tôi đồng ý với mọi điều khoản và nhận thông tin từ LearnSpace” được chọn sẵn. Sau khi bấm đăng ký, toàn bộ trường được gửi cho analytics và CRM.

Thiết kế này tạo ra nhiều câu hỏi: trường nào thực sự cần để tạo tài khoản? Có cần biết ngày sinh chính xác hay chỉ cần xác định nhóm tuổi? Marketing có thể là điều kiện để mở tài khoản không? Một trẻ em có thể tự đăng ký hay cần người giám hộ trong một số tình huống? Dữ liệu được gửi tới hệ thống nào, lưu bao lâu và người dùng thực hiện quyền của mình bằng cách nào?

**Bài thực hành này yêu cầu bạn thiết kế lại biểu mẫu đăng ký tài khoản theo Privacy by Design và data minimization.** Bạn sẽ phân tích mục đích, lựa chọn trường, viết nội dung minh bạch, tách lựa chọn theo mục đích, mô tả luồng dữ liệu và xác định kiểm thử trước khi phát hành.

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, bài thuộc chương **Thực hành theo tình huống**. Bài tập áp dụng các nguyên tắc bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu: mục đích xử lý, giảm thu thập, minh bạch, chia sẻ có kiểm soát, lưu giữ và xóa, quyền của chủ thể dữ liệu và đánh giá tác động quyền riêng tư.

### Kết quả cần đạt

Sau khi hoàn thành, bạn có thể:

- Phân rã một biểu mẫu đăng ký thành các mục đích xử lý cụ thể.
- Phân biệt trường bắt buộc, trường tùy chọn, trường chỉ cần trong một tình huống và trường không nên thu.
- Thiết kế nội dung thông báo ngắn gọn, dễ hiểu và đường dẫn tới thông tin chi tiết.
- Tách điều kiện tạo tài khoản khỏi lựa chọn analytics, marketing hoặc mục đích không cần thiết.
- Xây dựng luồng phù hợp cho người dùng trưởng thành, trẻ em và người giám hộ theo chính sách áp dụng.
- Chuyển thiết kế giao diện thành request DTO, API validation, lưu trữ, retention và quyền truy cập.
- Viết test cases để chứng minh form không thu, gửi hoặc lưu dữ liệu ngoài mục đích đã duyệt.

## 2. Hồ sơ dự án và các giả định cần làm rõ

### 2.1. Bối cảnh sản phẩm

LearnSpace cung cấp:

- Tạo tài khoản và đăng nhập;
- Truy cập khóa học;
- Lưu tiến độ và kết quả học tập;
- Gửi thông báo phục vụ tài khoản;
- Hỗ trợ người dùng và phụ huynh;
- Phân tích tổng hợp chất lượng tính năng;
- Có thể triển khai hoạt động tiếp thị riêng nếu người dùng đủ điều kiện và lựa chọn phù hợp.

Người dùng có thể thuộc nhiều nhóm tuổi. Một số tính năng có thể có giới hạn tuổi, yêu cầu người giám hộ hoặc điều kiện riêng theo quốc gia. Do đó, nhóm không được tự suy ra một ngưỡng tuổi duy nhất cho mọi chức năng.

### 2.2. Giả định sử dụng trong bài tập

Các thông tin dưới đây chỉ là giả định để thực hành:

| Hạng mục | Giả định |
| --- | --- |
| Quốc gia/khu vực | Sản phẩm có thể được cung cấp ở nhiều khu vực; cần xác định quy tắc theo khu vực trước khi triển khai |
| Nhóm người dùng | Người trưởng thành, người chưa thành niên và phụ huynh/người giám hộ |
| Mục đích tạo tài khoản | Xác thực tài khoản, cung cấp dịch vụ học và quản lý tiến độ |
| Kênh liên hệ | Email có thể đủ cho bản MVP; số điện thoại chỉ cần nếu có chức năng cụ thể dựa trên SMS |
| Analytics | Có thể dùng sự kiện tổng hợp và kỹ thuật; không mặc định cần tracking quảng cáo cá nhân |
| Marketing | Là mục đích riêng, không cần để cung cấp chức năng học cốt lõi |
| Dữ liệu học tập | Chỉ được tạo khi người dùng sử dụng dịch vụ; không nhất thiết hỏi trong form đăng ký |
| Nhà cung cấp | Có dịch vụ gửi email và công cụ quan sát hệ thống; vai trò, dữ liệu nhận và retention cần được kiểm tra |

**Giới hạn quan trọng:** bài tập không đưa ra kết luận pháp lý về ngưỡng tuổi, căn cứ xử lý hoặc thời hạn lưu dữ liệu cho mọi quốc gia. Trong dự án thật, Legal/Privacy owner phải xác định yêu cầu theo khu vực, loại dịch vụ, nhóm người dùng và hoạt động xử lý. Các giá trị ví dụ không được chuyển thẳng thành cấu hình pháp lý.

### 2.3. Các bên liên quan

| Vai trò | Nhu cầu |
| --- | --- |
| Học viên | Tạo tài khoản nhanh, hiểu dữ liệu nào được yêu cầu và dùng để làm gì |
| Phụ huynh/người giám hộ | Hỗ trợ tài khoản trẻ khi quy trình áp dụng yêu cầu |
| Product Owner | Tăng tỷ lệ hoàn thành đăng ký và cung cấp trải nghiệm rõ ràng |
| Privacy/Legal | Xác định mục đích, căn cứ, minh bạch, lựa chọn và quyền |
| Developer | Xây API, lưu trữ và kiểm soát dữ liệu đúng thiết kế |
| Security | Bảo vệ xác thực, chống lạm dụng và giới hạn truy cập |
| Marketing/Analytics | Chỉ sử dụng dữ liệu trong phạm vi mục đích và lựa chọn phù hợp |
| Vendor owner | Kiểm soát nhà cung cấp email, analytics và bên xử lý phụ |

## 3. Bước 1 — Liệt kê mục đích trước khi chọn trường

Không bắt đầu bằng câu hỏi “form nên có những trường nào?”. Bắt đầu bằng **“Tổ chức cần làm việc gì và trường nào thật sự cần để thực hiện việc đó?”**

### 3.1. Bảng mục đích

| Purpose ID | Mục đích | Hành động hệ thống | Dữ liệu tối thiểu có thể cần |
| --- | --- | --- | --- |
| P-01 | Tạo và xác thực tài khoản | Tạo principal, xác minh kênh liên hệ | Email hoặc một định danh đăng nhập được chọn; credential được bảo vệ |
| P-02 | Cung cấp dịch vụ học | Gắn tiến độ và quyền truy cập vào tài khoản | Account ID; tùy tính năng có thể dùng tên hiển thị |
| P-03 | Hỗ trợ tài khoản | Trao đổi và giải quyết vấn đề | Kênh liên hệ và nội dung người dùng chủ động gửi khi cần |
| P-04 | An toàn tài khoản | Phát hiện truy cập bất thường, chống lạm dụng | Sự kiện kỹ thuật tối thiểu, thời điểm, kết quả xác thực và tín hiệu rủi ro cần thiết |
| P-05 | Analytics sản phẩm | Đo chất lượng tính năng ở mức phù hợp | Event code, nhóm tính năng, dữ liệu tổng hợp hoặc định danh ngắn hạn nếu thật sự cần |
| P-06 | Marketing | Gửi nội dung quảng bá theo lựa chọn hợp lệ | Kênh liên hệ và trạng thái lựa chọn riêng |
| P-07 | Quy trình liên quan trẻ em/người giám hộ | Áp dụng điều kiện tuổi hoặc xác nhận người giám hộ khi cần | Kết quả/nhóm tuổi hoặc bằng chứng tối thiểu tương xứng với rủi ro |

Mục đích P-05 và P-06 không mặc nhiên là điều kiện của P-01 hoặc P-02. Không dùng việc tạo tài khoản làm lý do để thu thập dữ liệu cho mọi mục đích tương lai.

### 3.2. Câu hỏi kiểm tra từng mục đích

Với mỗi mục đích, hãy trả lời:

1. Kết quả nghiệp vụ cụ thể là gì?
2. Có thể hoàn thành bằng dữ liệu ít hơn không?
3. Có thể xử lý sau khi tạo tài khoản thay vì ở bước đăng ký không?
4. Có thể dùng nhóm/giá trị tổng hợp thay vì dữ liệu nhận diện trực tiếp không?
5. Ai nhận dữ liệu và có mục đích riêng không?
6. Người dùng được thông báo và lựa chọn thế nào?
7. Khi nào dữ liệu không còn cần thiết và cần xóa ở đâu?

**Nguyên tắc:** nếu một trường không gắn được với mục đích hợp lệ, cụ thể và cần thiết, không đưa trường đó vào form chỉ vì “có thể hữu ích sau này”.

## 4. Bước 2 — Phân loại từng trường dữ liệu

Hãy xem xét biểu mẫu ban đầu và quyết định trường nào giữ, đổi, chuyển bước hoặc loại bỏ.

### 4.1. Ma trận quyết định

| Trường ban đầu | Quyết định đề xuất cho bản MVP | Lý do/mục đích | Điều kiện hoặc biện pháp |
| --- | --- | --- | --- |
| Email | Giữ nếu là phương thức đăng nhập được chọn | Tạo tài khoản và xác minh kênh liên hệ | Không hiển thị công khai; xác minh qua luồng an toàn; hạn chế dùng cho marketing |
| Mật khẩu | Giữ nếu hệ thống dùng password login | Xác thực | Chỉ gửi qua TLS; lưu hash chuyên dụng; không ghi log; hỗ trợ passkey/SSO khi phù hợp |
| Tên đầy đủ | Không mặc định bắt buộc | Có thể cần cho hiển thị hoặc một số nghiệp vụ cụ thể | Cân nhắc tên hiển thị hoặc bổ sung sau |
| Ngày sinh đầy đủ | Không thu mặc định | Chỉ cần nếu phải xác định điều kiện tuổi hoặc tính năng cụ thể yêu cầu | Cân nhắc nhóm tuổi/kết quả đạt ngưỡng; xác minh theo rủi ro |
| Giới tính | Bỏ khỏi form đăng ký nếu không có mục đích bắt buộc rõ | Không cần để tạo tài khoản hoặc cung cấp khóa học cốt lõi | Nếu tính năng cụ thể cần dữ liệu này, đánh giá riêng và cho lựa chọn phù hợp |
| Số điện thoại | Tùy chọn hoặc chỉ xuất hiện khi tính năng cần SMS | Có thể dùng cho xác minh hoặc hỗ trợ nếu thực sự cần | Không thu cùng email nếu một kênh là đủ; không dùng tự động cho quảng cáo |
| Địa chỉ nhà | Loại bỏ trong MVP học trực tuyến | Không cần để tạo tài khoản học | Chỉ thu trong nghiệp vụ riêng có mục đích và thông báo |
| Trường học | Không bắt buộc | Có thể hữu ích cho tính năng lớp học cụ thể | Cho nhập sau, dùng mã trường/nhóm nếu phù hợp |
| Nghề nghiệp phụ huynh | Loại bỏ | Không liên quan đến việc tạo tài khoản học | Không suy đoán mục đích quảng cáo |
| Ảnh giấy tờ tùy thân | Không thu trong form tiêu chuẩn | Rủi ro lớn, chỉ cân nhắc khi phương pháp xác minh tương xứng thực sự cần | Dùng quy trình xác minh riêng và hạn chế nhận/lưu bằng chứng gốc |
| Lựa chọn marketing | Giữ thành lựa chọn riêng, không chọn sẵn | Gửi nội dung quảng bá nếu có cơ sở và lựa chọn hợp lệ | Tách khỏi điều kiện sử dụng dịch vụ |
| Lựa chọn analytics | Chỉ thêm khi hoạt động cần lựa chọn theo luật/chính sách áp dụng | Đo lường sản phẩm | Tách mục đích, kiểm tra trạng thái trước khi phát event |

### 4.2. Bản thiết kế tối thiểu đề xuất

Với luồng tạo tài khoản cơ bản của người dùng đã đủ điều kiện tự đăng ký theo chính sách áp dụng:

| Trường | Bắt buộc? | Thời điểm |
| --- | --- | --- |
| Email hoặc định danh đăng nhập được hỗ trợ | Có, chọn một phương thức phù hợp | Đăng ký |
| Mật khẩu hoặc phương thức xác thực thay thế | Theo phương thức đăng nhập | Đăng ký/xác thực |
| Xác nhận thông báo quyền riêng tư/điều khoản theo quy trình | Hiển thị thông tin và ghi nhận sự kiện cần thiết theo thiết kế | Trước khi hoàn tất |
| Lựa chọn nhận marketing | Không | Có thể chọn riêng, mặc định không chọn |
| Lựa chọn analytics tùy quy tắc áp dụng | Không gộp vào marketing | Trước khi kích hoạt hoạt động cần lựa chọn |

Trường hiển thị tên, lớp học, ảnh đại diện, sở thích hoặc mục tiêu học tập có thể được hỏi **sau khi tài khoản được tạo**, vào đúng thời điểm người dùng sử dụng tính năng cần chúng. Việc trì hoãn giúp giảm dữ liệu yêu cầu ở thời điểm nhạy cảm đầu tiên.

**Không có nghĩa email luôn là bắt buộc.** Sản phẩm có thể chọn đăng nhập bằng passkey, SSO hoặc định danh khác. Mục tiêu là thu một phương thức đủ dùng, có thông báo và có kiểm soát, không mặc định thu nhiều kênh cùng lúc.

## 5. Bước 3 — Thiết kế luồng tuổi và người giám hộ

LearnSpace có người dùng chưa thành niên, vì vậy cần xác định rõ tính năng nào có điều kiện tuổi, ngưỡng nào áp dụng theo khu vực, khi nào cần người giám hộ và mức bảo đảm phù hợp.

### 5.1. Không dùng một checkbox để giải quyết mọi tình huống

Một checkbox “Tôi đã đủ 18 tuổi và đồng ý mọi điều khoản” có các vấn đề:

- Người dùng có thể khai sai;
- Ngưỡng tuổi không nhất thiết là 18 cho mọi tính năng hoặc khu vực;
- Xác minh tuổi không đồng nghĩa xác minh danh tính;
- Xác minh tuổi không đồng nghĩa có sự đồng ý của người giám hộ;
- Một lựa chọn không thể đại diện cho mọi mục đích xử lý.

### 5.2. Luồng quyết định minh họa

~~~mermaid
flowchart TD
    A[Người dùng bắt đầu đăng ký] --> B[Thông tin ngắn về nhóm người dùng và điều kiện áp dụng]
    B --> C{Có cần đánh giá tuổi cho tính năng này?}
    C -->|Không| D[Tiếp tục luồng đăng ký phù hợp]
    C -->|Có| E[Chọn age assurance tương xứng]
    E --> F{Kết quả đủ tin cậy?}
    F -->|Đạt điều kiện| G[Cấp quyền đúng tính năng]
    F -->|Chưa rõ| H[Phương án xác minh thay thế hoặc hỗ trợ]
    F -->|Chưa đáp ứng| I[Trải nghiệm an toàn/giới hạn phù hợp]
    H --> J{Cần guardian flow theo chính sách?}
    J -->|Có| K[Quy trình riêng cho phụ huynh/người giám hộ]
    J -->|Không| I
    K --> L[Xác nhận thẩm quyền và phạm vi cần thiết]
    L --> M[Thông báo, ghi nhận và áp quyền phù hợp]
~~~

Sơ đồ là cách phân luồng sản phẩm, không quy định tuổi hoặc căn cứ pháp lý. Luồng thật cần căn cứ vào quốc gia/khu vực, tính năng, nhóm dữ liệu và nghĩa vụ áp dụng. Khi chưa có đủ bằng chứng, không mặc định cho phép tính năng bị giới hạn; cũng không cần khóa mọi nội dung an toàn khác.

### 5.3. Thu kết quả tối thiểu

Nếu mục tiêu chỉ là xác nhận đạt ngưỡng, hệ thống chính có thể chỉ cần kết quả phạm vi hẹp như:

~~~json
{
  "claimType": "age_at_least",
  "minimumAgeProven": 16,
  "assuranceLevel": "verified",
  "audience": "learnspace",
  "expiresAt": "2026-12-01T00:00:00Z",
  "purpose": "restricted_feature_access"
}
~~~

Đây là payload minh họa đã được bên xác minh kiểm chứng, **không phải dữ liệu để client tự điền**. Server phải xác minh nguồn, chữ ký/tính toàn vẹn, audience, thời hạn và ràng buộc yêu cầu. Con số trong ví dụ không phải ngưỡng mặc định. Không nhận ngày sinh hoặc ảnh giấy tờ vào bảng hồ sơ nếu kết quả tối thiểu đã đủ cho mục đích.

### 5.4. Phụ huynh/người giám hộ

Khi quy định hoặc thiết kế an toàn yêu cầu, quy trình người giám hộ phải:

- Nêu vì sao cần người giám hộ và hoạt động nào cần xác nhận;
- Xác định thẩm quyền theo mức phù hợp, không chỉ dựa vào việc người lớn tự xưng;
- Chỉ thu thông tin cần để thực hiện bước xác nhận;
- Ghi rõ phạm vi, thời điểm và phiên bản thông tin đã được trình bày;
- Có cách rút lại hoặc cập nhật trạng thái theo điều kiện áp dụng;
- Không mặc định cho người giám hộ quyền xem mọi nội dung riêng tư của trẻ.

**Đồng ý của người giám hộ là một quyết định riêng, không phải kết quả phụ của việc xác minh tuổi.** Căn cứ xử lý dữ liệu trẻ em và vai trò của người giám hộ phải được xác định cho từng hoạt động.

## 6. Bước 4 — Viết thông báo dễ hiểu và đúng thời điểm

Một biểu mẫu privacy-first giúp người dùng hiểu trước khi gửi dữ liệu:

1. Ai cung cấp dịch vụ và mục đích chính của việc tạo tài khoản?
2. Những trường nào cần thiết để tạo và bảo vệ tài khoản?
3. Những dữ liệu nào có thể được thu sau khi sử dụng tính năng?
4. Dữ liệu được chia sẻ với nhà cung cấp nào và để làm gì?
5. Lựa chọn analytics/marketing nào là riêng biệt?
6. Người dùng có thể xem, sửa, yêu cầu xóa hoặc thực hiện quyền khác bằng cách nào?

### 6.1. Nội dung ngắn trên form mẫu

> **Tạo tài khoản LearnSpace**
>
> Chúng tôi sử dụng thông tin đăng nhập để tạo và bảo vệ tài khoản, cung cấp khóa học và hỗ trợ khi bạn cần. Các thông tin bổ sung như tên hiển thị hoặc lớp học có thể được hỏi sau, khi bạn chọn sử dụng tính năng tương ứng.
>
> Chúng tôi chia sẻ dữ liệu cần thiết với các nhà cung cấp phục vụ vận hành theo phạm vi được xác định. Bạn có thể xem thông tin về mục đích, dữ liệu, bên nhận, thời hạn và quyền của mình trong **Thông báo quyền riêng tư**.

Đoạn trên chỉ là nội dung mẫu. Trước khi phát hành, cần thay bằng tên pháp nhân/đơn vị cung cấp thực tế, nhóm dữ liệu, nhà cung cấp, mục đích và cách thực hiện quyền đang được hệ thống hỗ trợ. Không tuyên bố “chỉ dùng dữ liệu để tạo tài khoản” nếu hệ thống còn dùng dữ liệu cho nhiều mục đích khác.

### 6.2. Nội dung quanh lựa chọn riêng

Ví dụ:

> [ ] **Tôi muốn nhận email giới thiệu khóa học, sự kiện và ưu đãi từ LearnSpace.** Tôi có thể thay đổi lựa chọn sau trong phần cài đặt tài khoản.

Lựa chọn phải:

- Mặc định không chọn khi cần một opt-in;
- Có ngôn ngữ cụ thể, dễ hiểu;
- Không được gộp vào điều kiện tạo tài khoản;
- Không bị đánh dấu bằng một nút “Chấp nhận tất cả” mà không có cách chọn riêng phù hợp;
- Ghi nhận trạng thái và phiên bản nội dung khi cần chứng minh;
- Có cách rút lại và dừng gửi về sau.

Với analytics, phải xác định hoạt động cụ thể và yêu cầu theo khu vực. Không sao chép nội dung checkbox marketing sang analytics; hai mục đích có thể có căn cứ và quy tắc khác nhau.

### 6.3. Thông báo theo lớp

| Lớp | Nội dung |
| --- | --- |
| Ngay trên form | Mục đích tài khoản, trường bắt buộc, lựa chọn riêng và link thông báo |
| Thông báo quyền riêng tư đầy đủ | Dữ liệu, mục đích, căn cứ áp dụng, bên nhận, retention, quyền và liên hệ |
| Ngữ cảnh tính năng | Thông báo bổ sung khi bật vị trí, upload ảnh, dùng analytics hoặc liên kết tài khoản |
| Cài đặt tài khoản | Xem và thay đổi lựa chọn, yêu cầu quyền theo quy trình |

Không bắt người dùng đọc một văn bản quá dài ngay trong form. Tuy nhiên, link chi tiết phải dễ tìm, nội dung rõ và không giấu thông tin quan trọng.

## 7. Bước 5 — Thiết kế form và trạng thái hiển thị

### 7.1. Bố cục gợi ý

~~~text
+--------------------------------------------------+
|                 Tạo tài khoản                    |
| Tạo tài khoản để tiếp tục học trên LearnSpace.   |
|                                                  |
| Email đăng nhập *                                |
| [____________________________________________]   |
|                                                  |
| Mật khẩu *                                       |
| [____________________________________________]   |
| Hướng dẫn về độ dài và cách tạo mật khẩu an toàn |
|                                                  |
| [ ] Tôi muốn nhận email marketing (tùy chọn)     |
|                                                  |
| Thông tin về việc xử lý dữ liệu và quyền của bạn |
| nằm trong [Thông báo quyền riêng tư].            |
|                                                  |
|            [Tạo tài khoản]                       |
|                                                  |
| Đã có tài khoản? Đăng nhập                       |
+--------------------------------------------------+
~~~

Các dấu * cho biết trường bắt buộc theo thiết kế mẫu. Có thể thay đổi phương thức đăng nhập để không cần mật khẩu; không được mặc định email và password là lựa chọn duy nhất. Nếu cần kiểm tra độ tuổi trước một tính năng, đưa bước đó vào luồng riêng có giải thích và phương án phù hợp, thay vì thêm một trường ngày sinh không có mục đích rõ ràng vào mọi form.

### 7.2. Trạng thái giao diện cần thiết kế

| Trạng thái | Hành vi |
| --- | --- |
| Mới mở form | Chưa gửi request chứa dữ liệu đăng ký; các lựa chọn tùy chọn chưa được chọn |
| Validation lỗi | Hiển thị lỗi cho người dùng, không lặp log chứa toàn bộ dữ liệu đã nhập |
| Đang gửi | Ngăn gửi lặp không cần thiết; tránh lộ dữ liệu trong URL |
| Tạo tài khoản thành công | Xác nhận bước tiếp theo, ví dụ xác minh email; không tiết lộ thông tin quá mức |
| Email đã tồn tại | Thông điệp không cho phép dò tài khoản nếu rủi ro và thiết kế yêu cầu tránh account enumeration |
| Chờ xác minh | Chỉ giữ trạng thái cần thiết; token xác minh có thời hạn và không đưa vào analytics |
| Lỗi dịch vụ | Không ghi raw form vào error tracker; đưa lựa chọn thử lại phù hợp |
| Rút lại lựa chọn | Cập nhật trạng thái trên server và dừng luồng tương ứng theo quy tắc áp dụng |

### 7.3. Khả năng tiếp cận

- Có nhãn gắn đúng trường; không dùng placeholder làm nhãn duy nhất.
- Báo lỗi bằng văn bản, gắn với trường và thông báo cho trình đọc màn hình.
- Không dựa riêng vào màu sắc để thể hiện lỗi hoặc trạng thái đồng ý.
- Điều hướng bàn phím và thứ tự focus dễ hiểu.
- Giải thích yêu cầu mật khẩu và xác minh bằng ngôn ngữ rõ ràng.
- Không tạo bộ đếm thời gian gây áp lực chia sẻ dữ liệu không cần thiết.
- Có trải nghiệm phù hợp trên thiết bị di động và đường truyền yếu.

## 8. Bước 6 — Chuyển thiết kế thành request và mô hình dữ liệu

Giao diện ít trường nhưng API vẫn nhận một entity lớn có thể dẫn tới mass assignment hoặc thu thập dữ liệu ngoài dự kiến. Hợp đồng API cần thể hiện đúng allowlist.

### 8.1. Request DTO tối thiểu

Ví dụ JSON:

~~~json
{
  "email": "learner@example.test",
  "password": "example-password-not-for-production",
  "marketingEmail": false,
  "privacyNoticeVersion": "notice-v3"
}
~~~

Đây là fixture minh họa; không dùng mật khẩu mẫu trong production hoặc trong dữ liệu kiểm thử thật. Nếu người dùng chọn passkey/SSO, request và mô hình credential sẽ khác. Không đưa role, tenantId, ageVerified, accountStatus hoặc trường điều khiển quyền vào payload do client tự quyết định.

### 8.2. Mẫu Java/Spring Boot

~~~java
public record RegistrationRequest(
    @NotBlank @Email String email,
    @NotBlank @Size(min = 12, max = 128) String password,
    boolean marketingEmail,
    @NotBlank String privacyNoticeVersion
) {}

public record RegistrationResponse(
    String accountRef,
    String nextStep
) {}

@RestController
@RequestMapping("/api/registration")
public class RegistrationController {
    private final RegistrationService registrationService;

    public RegistrationController(RegistrationService registrationService) {
        this.registrationService = registrationService;
    }

    @PostMapping
    public ResponseEntity<RegistrationResponse> register(
        @Valid @RequestBody RegistrationRequest request
    ) {
        RegistrationResponse result = registrationService.register(request);
        return ResponseEntity.accepted().body(result);
    }
}
~~~

Đoạn code minh họa hợp đồng nhận dữ liệu, chưa phải triển khai đầy đủ. Hệ thống thực tế cần xác minh phiên bản thông báo được phát hành, kiểm tra lựa chọn marketing theo cơ chế đã duyệt, chống lạm dụng, xác minh email, quản lý credential an toàn, giới hạn rate và xử lý retry/idempotency.

**Lưu ý về checkbox marketing:** giá trị false hoặc true không tự chứng minh đã có một lựa chọn hợp lệ. Nếu cần chứng minh lựa chọn, hãy lưu event có thời điểm, phiên bản nội dung, kênh, trạng thái, nguồn và lịch sử rút lại theo yêu cầu; tránh ghi raw IP/thiết bị nếu không cần cho mục đích chứng minh.

### 8.3. Lưu trạng thái lựa chọn tách khỏi hồ sơ tài khoản

Một mô hình khái niệm:

| Bản ghi | Trường chính | Mục đích |
| --- | --- | --- |
| Account | accountRef, loginIdentifier, credentialVerifier, createdAt, status | Vận hành tài khoản |
| PrivacyChoice | accountRef, purposeCode, choice, noticeVersion, recordedAt, source | Quản lý lựa chọn theo mục đích |
| VerificationState | accountRef hoặc sessionRef, claimType, assurance, expiry, issuerRef | Kết quả xác minh trong phạm vi |
| AuditEvent | actorRef, actionCode, resourceRef, outcome, occurredAt | Giải trình thao tác với quyền truy cập hạn chế |

Không cần copy nội dung checkbox, email hoặc bằng chứng xác minh vào mọi bảng. Tách quyền đọc/ghi và retention theo mục đích. Trạng thái “đã xác minh tuổi” không nên trở thành một cờ vĩnh viễn dùng cho mọi chức năng.

### 8.4. Ví dụ xử lý lựa chọn marketing

~~~java
public void recordMarketingChoice(
    String accountRef,
    boolean optedIn,
    String noticeVersion,
    Instant recordedAt
) {
    // Chỉ ghi nhận cho đúng mục đích marketing.
    // Không suy rộng lựa chọn này sang analytics hoặc chia sẻ khác.
    choiceRepository.append(
        accountRef,
        "MARKETING_EMAIL",
        optedIn,
        noticeVersion,
        recordedAt
    );
}
~~~

Ví dụ mô tả ý tưởng event lịch sử; dự án thực cần xác định nguồn thời gian đáng tin, người thực hiện, cách rút lại, xác minh tính hợp lệ và quyền truy cập. Nếu một người đổi ý nhiều lần, cần lịch sử để hiểu trạng thái hiện tại và chứng minh yêu cầu đã được áp dụng.

## 9. Bước 7 — Xác định chia sẻ và logging ngay từ lúc đăng ký

### 9.1. Data flow từ form

~~~mermaid
flowchart LR
    U[Người dùng] --> F[Registration Form]
    F --> API[Registration API]
    API --> V[Validation + Abuse Protection]
    V --> S[Registration Service]
    S --> DB[(Account Store)]
    S --> C[Privacy Choice Store]
    S --> E[Minimal verification event]
    E --> M[Email Service]
    API -.-> A[Security Audit]
    S -.-> O[Operational Metrics]
    S -.-> X[Analytics có điều kiện]
~~~

Mỗi đường cần trả lời: trường nào được gửi, vì sao, bên nào nhận, có được lưu hay không và trong bao lâu. Không gửi toàn bộ request đăng ký sang analytics chỉ để đếm số lần bấm nút.

### 9.2. Payload theo mục đích

| Đích đến | Trường có thể cần | Trường không nên gửi mặc định |
| --- | --- | --- |
| Account Service | Login identifier, credential input được xử lý an toàn | Địa chỉ nhà, giới tính, nghề nghiệp phụ huynh nếu không cần |
| Email Provider | Email đích, loại thông báo, token trong cơ chế an toàn phù hợp | Nội dung form đầy đủ, ngày sinh, thông tin học tập |
| Analytics | Registration started/completed, purpose code, phiên bản trải nghiệm ở mức tối thiểu | Email, password, token, nội dung form, ngày sinh |
| Security Audit | Event code, actor/account reference, outcome, timestamp | Raw request body hoặc secret |
| Marketing Platform | Kênh liên hệ và trạng thái lựa chọn marketing hợp lệ | Tất cả người đăng ký khi chưa có lựa chọn phù hợp |

Không giả định nhà cung cấp không lưu metadata. Kiểm tra SDK, API, retry queue, log của bên nhận, subprocessor và retention theo hợp đồng. Một endpoint email có thể nhận cả địa chỉ đích và nội dung thông báo; hãy xác định nội dung tối thiểu thay vì đưa mọi trường hồ sơ vào email.

## 10. Bước 8 — Quy định lưu giữ và xóa dữ liệu

Form đăng ký là thời điểm bắt đầu một vòng đời dữ liệu, không phải lý do lưu mọi thông tin vô thời hạn.

| Loại dữ liệu | Mục đích | Câu hỏi retention | Điểm cần kiểm soát |
| --- | --- | --- | --- |
| Định danh đăng nhập | Đăng nhập và quản lý tài khoản | Khi nào tài khoản đóng và khi nào dữ liệu không còn cần? | Khóa truy cập, xóa/ẩn theo policy, xử lý yêu cầu |
| Credential verifier | Xác thực | Khi nào cần vô hiệu hóa hoặc xóa? | Không lưu mật khẩu gốc; xử lý credential khi đóng tài khoản |
| Privacy choice history | Chứng minh và thực hiện lựa chọn | Cần giữ thông tin chứng minh trong bao lâu theo căn cứ? | Giới hạn truy cập, không giữ nội dung thừa |
| Verification result | Cấp tính năng theo điều kiện | Khi nào claim hết hiệu lực? | TTL, audience, mục đích và quy trình làm mới |
| Email notification log | Gửi và hỗ trợ thông báo | Metadata cần tồn tại bao lâu? | Không lưu token hoặc body thừa |
| Analytics event | Đo chất lượng | Khi nào phải tổng hợp hoặc xóa? | Tách định danh, hạn chế liên kết và quyền truy cập |
| Security event | Bảo vệ tài khoản | Hạn giữ theo mục đích an ninh và nghĩa vụ | Schema tối thiểu, audit access và TTL |

Không tự gán thời hạn như 30, 90 hay 365 ngày cho mọi dữ liệu. Hạn phải được phê duyệt theo mục đích, quy định, rủi ro và khả năng thực thi. Dữ liệu ở cache, event queue, analytics, backup và vendor cần được đưa vào bản đồ xóa.

### 10.1. Khi tài khoản đóng

Quy trình có thể gồm:

1. Xác minh yêu cầu và người thực hiện phù hợp.
2. Xác định dữ liệu thuộc tài khoản, bản sao và các bên nhận.
3. Kiểm tra ngoại lệ giữ dữ liệu có căn cứ và giới hạn phạm vi.
4. Ngừng hoạt động marketing/analytics theo trạng thái lựa chọn và quy tắc áp dụng.
5. Xóa hoặc xử lý dữ liệu ở DB, cache, index, queue, export và bên xử lý.
6. Áp chính sách cho backup và tránh dữ liệu đã xóa xuất hiện lại sau restore.
7. Ghi nhận kết quả tối thiểu và phản hồi người yêu cầu.

### 10.2. Quyền thay đổi lựa chọn

Người dùng cần có nơi dễ tìm để thay đổi lựa chọn theo mục đích. Khi rút lại marketing, hệ thống không nên tiếp tục gửi email quảng bá chỉ vì một bản sao ở marketing platform chưa được cập nhật. Cần đồng bộ trạng thái và có cơ chế đối soát.

## 11. Bước 9 — Kiểm thử biểu mẫu và backend

Một thiết kế chỉ được nghiệm thu sau khi chứng minh giao diện, API và các hệ thống đích hành xử phù hợp. Dùng dữ liệu tổng hợp, tránh dùng hồ sơ học viên thật.

### 11.1. Bộ test chức năng và privacy

| Test ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| REG-01 | Mở form mới | Chỉ hiển thị trường cần cho luồng cơ bản |
| REG-02 | Gửi form hợp lệ | Tạo tài khoản và chuyển bước tiếp theo |
| REG-03 | Bỏ trống email/định danh bắt buộc | Validation rõ; không tạo tài khoản |
| REG-04 | Gửi thêm trường role, tenantId, isAdmin | Từ chối hoặc bỏ theo hợp đồng; không thay đổi quyền |
| REG-05 | Chọn không nhận marketing | Tài khoản vẫn được tạo nếu đáp ứng điều kiện khác |
| REG-06 | Chưa chọn marketing | Không tự ghi nhận opt-in |
| REG-07 | Chọn rồi rút lại marketing | Trạng thái được cập nhật và luồng gửi quảng bá dừng theo quy tắc |
| REG-08 | Kiểm tra analytics khi chưa có lựa chọn cần thiết | Không có request thuộc mục đích bị chặn |
| REG-09 | Kiểm tra log với marker giả | Password, token và nội dung form không xuất hiện trái phép |
| REG-10 | Đăng ký trong kịch bản tuổi chưa xác định | Không cấp nhầm tính năng giới hạn; cung cấp phương án phù hợp |
| REG-11 | Guardian flow được yêu cầu | Chỉ thu thông tin cần và ghi đúng phạm vi xác nhận |
| REG-12 | Tài khoản đã đóng | Xóa/đối soát các kho theo policy và không tái xuất hiện sau restore |
| REG-13 | Provider email lỗi | Retry an toàn; không gửi raw form vào error tracker |
| REG-14 | Hai request đăng ký đồng thời | Idempotency và xử lý trùng không làm lộ tài khoản |
| REG-15 | Người dùng khác cố truy vấn trạng thái xác minh | Không đọc kết quả của tài khoản khác |

### 11.2. Ví dụ kiểm thử API không cho mass assignment

~~~java
@Test
void registrationCannotAssignPrivilegedFields() throws Exception {
    String body = """
        {
          "email": "learner@example.test",
          "password": "synthetic-password-for-test-only",
          "marketingEmail": false,
          "privacyNoticeVersion": "notice-v3",
          "role": "ADMIN",
          "tenantId": "another-tenant"
        }
        """;

    mockMvc.perform(post("/api/registration")
            .contentType(MediaType.APPLICATION_JSON)
            .content(body))
        .andExpect(status().isBadRequest());
}

@Test
void marketingChoiceIsNotRequiredForAccountCreation() throws Exception {
    String body = """
        {
          "email": "learner2@example.test",
          "password": "synthetic-password-for-test-only",
          "marketingEmail": false,
          "privacyNoticeVersion": "notice-v3"
        }
        """;

    mockMvc.perform(post("/api/registration")
            .contentType(MediaType.APPLICATION_JSON)
            .content(body))
        .andExpect(status().isAccepted());
}
~~~

Đây là test minh họa. Test thật cần cấu hình fixture, security, validation, service và contract tương ứng. Nếu API được thiết kế để bỏ qua trường không nằm trong DTO thay vì trả 400, tiêu chí cần ghi đúng hợp đồng; điều quan trọng là client không thể gán quyền hoặc thay đổi thuộc tính ngoài allowlist.

### 11.3. Kiểm thử network và telemetry

- Đặt listener trước khi mở form để quan sát request ngay từ đầu.
- Thử các trạng thái chưa chọn, từ chối, đồng ý và rút lại.
- Kiểm tra hostname, loại sự kiện và trường được gửi; làm sạch URL/query/body trước khi lưu artifact.
- Kiểm tra request qua SDK, service worker, mobile background và server-to-server khi có.
- Gửi chuỗi marker giả trong trường không được log, rồi rà application log, APM, crash report và error tracker.
- Không đính HAR nguyên bản vào ticket rộng quyền nếu có cookie, token hoặc dữ liệu cá nhân.

### 11.4. Kiểm thử khả năng tiếp cận

- Dùng bàn phím để đi qua mọi trường và checkbox;
- Kiểm tra label và thông báo lỗi với screen reader;
- Phóng to và dùng màn hình nhỏ;
- Xác nhận lựa chọn tùy chọn không bị che khuất hoặc khó phân biệt;
- Kiểm tra thông báo có thể hiểu, không chỉ dựa vào màu hoặc biểu tượng.

## 12. Bước 10 — Đánh giá rủi ro và quyết định phát hành

### 12.1. Risk register mẫu

| Risk ID | Kịch bản | Tác động cá nhân | Biện pháp đề xuất | Bằng chứng |
| --- | --- | --- | --- | --- |
| R-01 | Form yêu cầu quá nhiều trường | Thu thập vượt mục đích, tăng hậu quả khi lộ | Loại/hoãn trường, purpose mapping | Field inventory và product review |
| R-02 | Checkbox gộp tài khoản, analytics và marketing | Người dùng khó hiểu và không có lựa chọn riêng | Tách mục đích, mặc định không chọn khi cần opt-in | UX review, state tests |
| R-03 | Trẻ em tự khai tuổi để mở tính năng hạn chế | Cấp quyền không phù hợp | Age assurance theo rủi ro và chính sách | Decision flow, backend tests |
| R-04 | Request body có role hoặc tenantId | Mass assignment và chiếm quyền | DTO allowlist, server-side authorization | Negative API tests |
| R-05 | Password/token xuất hiện trong log | Chiếm tài khoản hoặc truy cập trái phép | Secret redaction, no-body logging | Marker scan, log review |
| R-06 | Email được gửi sang marketing khi chưa chọn | Sử dụng sai mục đích và mất quyền lựa chọn | Purpose-specific choice gate và suppression | Vendor payload/consent test |
| R-07 | Dữ liệu vẫn tồn tại sau khi đóng tài khoản | Lưu quá hạn và sử dụng ngoài mục đích | Deletion workflow, downstream reconciliation | Delete/restore evidence |

### 12.2. Quyết định phát hành minh họa

| Điều kiện | Trạng thái |
| --- | --- |
| Trường đăng ký đã gắn mục đích và owner | Đạt |
| Trường không cần đã loại hoặc chuyển bước | Đạt |
| Marketing là lựa chọn riêng, không chọn sẵn | Đạt sau khi test |
| Analytics gate đã kiểm tra tất cả SDK | Chưa đạt nếu còn SDK chưa được kiểm kê |
| Backend chống mass assignment và account enumeration | Cần kết quả test trên build phát hành |
| Luồng tuổi/guardian đã được Privacy/Legal duyệt | Chưa phát hành tính năng phụ thuộc nếu chưa duyệt |
| Retention, xóa và vendor đã có bằng chứng | Cần xác nhận ở môi trường tích hợp |

**Kết luận minh họa:** có thể phát hành phần đăng ký cơ bản nếu các kiểm soát bắt buộc đã đạt và không phụ thuộc vào luồng còn chưa được phê duyệt. Các tính năng có điều kiện tuổi, analytics hoặc vendor chưa xác minh cần giữ trạng thái chờ. Đây là quyết định quản trị giả định, không phải kết luận về một sản phẩm thực tế.

## 13. Bài tập thực hành cho người học

### Nhiệm vụ A — Rà soát form hiện tại

Đọc lại biểu mẫu ban đầu ở Mục 1. Với từng trường, ghi:

- Mục đích cụ thể;
- Có cần ở thời điểm đăng ký hay không;
- Bắt buộc/tùy chọn/chỉ cần ở luồng riêng/loại bỏ;
- Hệ thống và bên nhận;
- Retention hoặc sự kiện kết thúc;
- Rủi ro nếu trường bị lộ hoặc dùng sai.

**Sản phẩm:** một field inventory có owner và quyết định cho từng trường.

### Nhiệm vụ B — Viết lại giao diện

Thiết kế form cho:

1. Người dùng đã đủ điều kiện tự đăng ký;
2. Người dùng cần luồng xác minh tuổi;
3. Người dùng cần quy trình người giám hộ;
4. Người dùng không muốn nhận marketing;
5. Người dùng chưa chọn một hoạt động analytics cần lựa chọn.

**Sản phẩm:** wireframe hoặc mô tả màn hình, thông báo ngắn, checkbox riêng và trạng thái lỗi.

### Nhiệm vụ C — Mô tả API và data flow

Viết request/response schema, các service nhận dữ liệu, log, event, vendor và dữ liệu lưu trữ. Chỉ ra trường nào không được phép xuất hiện trong từng payload.

**Sản phẩm:** JSON contract, sơ đồ DFD và ma trận field-by-destination.

### Nhiệm vụ D — Viết test và tiêu chí nghiệm thu

Chọn ít nhất tám test từ Mục 11 và thêm hai test của riêng bạn. Phải có:

- Một test dữ liệu không được thu/gửi;
- Một test permission hoặc mass assignment;
- Một test lựa chọn marketing/analytics;
- Một test retention hoặc xóa;
- Một test cho luồng trẻ em/người giám hộ hoặc lý do luồng đó chưa được bật.

**Sản phẩm:** test matrix gồm ID, tiền điều kiện, bước chạy, expected, observed, artifact và owner.

### Nhiệm vụ E — Viết quyết định Privacy by Design

Tóm tắt những gì thay đổi so với form ban đầu, rủi ro còn lại, quyết định cần Privacy/Legal, điều kiện phát hành và trigger cần rà soát.

**Sản phẩm:** một bản quyết định ngắn có người chịu trách nhiệm và ngày rà soát.

## 14. Phiếu làm việc có thể điền

### 14.1. Ma trận trường đăng ký

| Trường | Purpose ID | Bắt buộc? | Thời điểm thu | Bên nhận | Retention trigger | Quyết định |
| --- | --- | --- | --- | --- | --- | --- |
| [Điền] | [Điền] | [Điền] | [Điền] | [Điền] | [Điền] | [Giữ/đổi/hoãn/bỏ] |
| [Điền] | [Điền] | [Điền] | [Điền] | [Điền] | [Điền] | [Giữ/đổi/hoãn/bỏ] |
| [Điền] | [Điền] | [Điền] | [Điền] | [Điền] | [Điền] | [Giữ/đổi/hoãn/bỏ] |

### 14.2. Ma trận mục đích và lựa chọn

| Mục đích | Cần để tạo tài khoản? | Cần lựa chọn riêng? | Cách rút lại/thay đổi | Bằng chứng |
| --- | --- | --- | --- | --- |
| Cung cấp dịch vụ học | [Có/Không + lý do] | [Theo căn cứ áp dụng] | [Quy trình] | [Artifact] |
| Analytics | [Có/Không] | [Theo hoạt động/khu vực] | [Quy trình] | [Artifact] |
| Marketing | [Không trong thiết kế này] | [Lựa chọn riêng khi cần] | [Unsubscribe/settings] | [Artifact] |
| Chống gian lận | [Chỉ dữ liệu cần thiết] | [Đánh giá căn cứ] | [Theo policy] | [Artifact] |

### 14.3. Quyết định phát hành

| Câu hỏi | Kết luận và bằng chứng |
| --- | --- |
| Mục đích có rõ và được duyệt? | [Điền] |
| Có trường nào chưa chứng minh cần thiết? | [Điền] |
| Có dữ liệu trẻ em hoặc điều kiện tuổi? | [Điền] |
| Lựa chọn có tách theo mục đích? | [Điền] |
| API/SDK/log có gửi đúng trường? | [Điền] |
| Retention và xóa có thể kiểm chứng? | [Điền] |
| Rủi ro tồn dư và quyết định? | [Điền] |
| Owner và ngày rà soát? | [Điền] |

## 15. Rubric tự đánh giá

| Tiêu chí | 0 — Chưa đạt | 1 — Đạt một phần | 2 — Đạt |
| --- | --- | --- | --- |
| Xác định mục đích | Liệt kê trường trước, mục đích mơ hồ | Có mục đích nhưng chưa gắn từng trường | Mỗi trường gắn mục đích cụ thể và owner |
| Tối thiểu hóa | Giữ toàn bộ trường ban đầu | Bỏ một số trường nhưng chưa giải thích | Loại/hoãn trường thừa, có phương án ít dữ liệu hơn |
| Minh bạch | Checkbox gộp hoặc nội dung khó hiểu | Có thông báo nhưng thiếu bên nhận/quyền | Thông báo theo lớp, đúng lúc và dễ hiểu |
| Lựa chọn | Marketing/analytics bị gộp hoặc chọn sẵn | Có tách nhưng chưa có luồng rút lại | Tách mục đích và thực thi lựa chọn ở client/server |
| Trẻ em/người giám hộ | Dùng một checkbox tuổi chung | Có phân luồng nhưng thiếu chính sách | Mức assurance, guardian flow và ngoại lệ được xác định theo bối cảnh |
| Backend/API | Tin vào client, nhận entity tự do | Có DTO nhưng thiếu negative tests | Allowlist, validation, quyền server-side và test |
| Chia sẻ | Không có data flow | Có sơ đồ nhưng thiếu payload/vendor | Ma trận field-by-destination và kiểm soát bên nhận |
| Retention/quyền | Không có quy trình kết thúc | Có policy nhưng ít bằng chứng | Có trigger, xóa downstream, backup và quyền cá nhân |
| Kiểm thử | Chỉ test tạo tài khoản thành công | Có privacy test nhưng chưa đầu cuối | Có positive/negative test, artifacts an toàn và owner |
| Quản trị | Không có người duyệt | Có reviewer nhưng rủi ro mở chưa rõ | Có decision, risk owner, điều kiện phát hành và lịch rà soát |

Tổng điểm tối đa là 20. Điểm chỉ hỗ trợ thảo luận chất lượng thiết kế, không phải chứng nhận pháp lý. Một mục có điểm 0 ở phân quyền, xử lý trẻ em, lựa chọn bắt buộc hoặc xóa dữ liệu có thể là lý do phải hoãn tính năng liên quan dù tổng điểm cao.

## 16. Đáp án gợi ý và phần cần tranh luận

### 16.1. Đáp án gợi ý cho bản MVP

Một phương án có thể chấp nhận trong giả định của bài:

- Giữ một phương thức đăng nhập cần thiết và credential được bảo vệ;
- Không bắt nhập tên đầy đủ, giới tính, địa chỉ, trường học, nghề nghiệp phụ huynh hoặc ảnh giấy tờ trong form cơ bản;
- Không thu ngày sinh đầy đủ nếu chưa chứng minh cần; đặt luồng age assurance riêng khi tính năng thực sự yêu cầu;
- Tách lựa chọn marketing; không chọn sẵn và không dùng làm điều kiện cung cấp khóa học;
- Analytics chỉ nhận event tối thiểu và tuân theo lựa chọn/căn cứ đã xác định;
- Không log password, verification token hoặc raw request;
- Ghi inventory, bên nhận, retention và đường thực hiện quyền ngay trong thiết kế;
- Cấp quyền và kiểm tra mọi điều kiện tại server.

### 16.2. Vì sao có thể có nhiều đáp án đúng?

Một sản phẩm bán khóa học có giao hàng vật lý có thể cần địa chỉ nhận hàng ở bước thanh toán. Một sản phẩm cấp chứng chỉ chính thức có thể cần thông tin tên pháp lý ở giai đoạn cấp chứng chỉ. Một hệ thống trường học có thể cần mã lớp hoặc quan hệ phụ huynh để vận hành dịch vụ được trường đặt hàng. Nhưng các trường đó không tự động cần thiết **ngay lúc tạo tài khoản cho mọi người**.

Người học cần giải thích:

1. Trường dữ liệu phục vụ một tính năng xác định nào?
2. Có thu muộn hơn, dùng mã hoặc lựa chọn ít dữ liệu hơn không?
3. Ai được xem và dữ liệu được chia sẻ với ai?
4. Có thông báo và cơ chế thực hiện quyền thích hợp không?
5. Có thể xóa hoặc thay đổi khi mục đích kết thúc không?

### 16.3. Các câu hỏi debrief

1. Trường nào trong form ban đầu không cần cho mục đích tạo tài khoản? Hãy giải thích từng trường.
2. Vì sao ngày sinh đầy đủ có thể thay bằng một kết quả đạt ngưỡng trong một số trường hợp?
3. Nếu nhóm Marketing muốn bắt buộc nhận quảng cáo để bù chi phí dịch vụ, họ cần đánh giá những vấn đề gì?
4. Một checkbox đã bỏ chọn có đủ để chứng minh SDK không gửi analytics chưa?
5. Nếu vendor gửi token xác minh vào log, dữ liệu đăng ký có còn được bảo vệ đúng thiết kế không?
6. Khi người dùng rút lại lựa chọn marketing, hệ thống nào cần cập nhật?
7. Nếu dữ liệu đã tới backup hoặc vendor, quy trình xóa cần làm rõ những gì?
8. Những quyết định nào phải được Privacy/Legal hoặc người có thẩm quyền duyệt trước khi phát hành?

## 17. Checklist hoàn tất bài thực hành

| Hạng mục | Điều kiện hoàn tất |
| --- | --- |
| Mục đích | Mọi trường được gắn với mục đích cụ thể, không có trường “để dành” |
| Data minimization | Trường thừa bị loại, hoãn hoặc có giải trình và phê duyệt |
| Thông báo | Nội dung trên form và thông báo chi tiết nhất quán với hành vi thật |
| Consent/choice | Tách mục đích, trạng thái mặc định đúng, có đường rút lại/thay đổi |
| Age/guardian | Ngưỡng, mức assurance và vai trò người giám hộ được xác định theo bối cảnh |
| Form UX | Có nhãn, lỗi rõ, khả năng tiếp cận và không ép chia sẻ dữ liệu |
| API | DTO allowlist, validation và authorization ở server |
| Data flow | Đã kiểm tra DB, analytics, email, logs, cache, queue và vendor |
| Retention | Có trigger, hạn, ngoại lệ, xóa và xử lý backup |
| Data subject rights | Có workflow tiếp nhận, xác minh và thực hiện yêu cầu |
| Test evidence | Có kết quả positive/negative, log đã lọc và artifact an toàn |
| Approval | Có owner, reviewer, rủi ro tồn dư, điều kiện phát hành và lịch rà soát |

## 18. Ghi nhớ

- **Bắt đầu từ mục đích, không bắt đầu từ danh sách trường.** Một trường chỉ nên được thu khi cần cho mục đích cụ thể và đã xem xét phương án ít dữ liệu hơn.
- **Giữ form đăng ký cơ bản gọn.** Những thông tin chỉ cần cho một tính năng có thể được hỏi đúng thời điểm sử dụng tính năng đó.
- **Thông báo và lựa chọn phải tách bạch.** Marketing, analytics, tạo tài khoản, xác minh tuổi và đồng ý của người giám hộ không phải một checkbox chung.
- **Không tin hoàn toàn vào giao diện.** API cần DTO allowlist, validation, quyền ở server, logging an toàn và test chống mass assignment.
- **Trẻ em cần luồng phù hợp với rủi ro và quy định áp dụng.** Không dùng một câu hỏi tuổi chung để thay thế age assurance hoặc guardian consent khi các bước đó thực sự cần.
- **Đăng ký chỉ là điểm bắt đầu của vòng đời dữ liệu.** Phải biết dữ liệu đi đâu, ai nhận, lưu bao lâu, cách thay đổi lựa chọn và cách thực hiện quyền/xóa.
- **Thiết kế tốt phải có bằng chứng.** Wireframe, data map, API contract, test, retention plan và phê duyệt cùng chứng minh Privacy by Design đã được đưa vào sản phẩm.
