# Cấp thông tin xác thực và cấu hình bằng biến môi trường

Trong module **SPRING_AI_CORE**, ứng dụng Spring Boot sử dụng Spring AI để gọi mô hình thông qua các abstraction như `ChatModel` và `ChatClient`. Để kết nối một provider, ứng dụng thường cần thông tin xác thực (API key hoặc credential tương đương), tên model và một số tùy chọn vận hành. Những giá trị này thay đổi theo môi trường chạy và có thể chứa bí mật, vì vậy cần được cấp cho ứng dụng qua cấu hình bên ngoài thay vì ghi trực tiếp vào mã nguồn.

Biến môi trường là một cách phổ biến để đưa cấu hình vào tiến trình Spring Boot. Spring Boot có thể ánh xạ biến môi trường vào các thuộc tính cấu hình và hỗ trợ placeholder để lấy giá trị từ môi trường. Nhờ đó, cùng một gói ứng dụng có thể chạy ở máy phát triển, môi trường kiểm thử và production với credential riêng cho từng môi trường.

Sau bài học, người học có thể:

- Phân biệt API key, thuộc tính cấu hình Spring Boot và biến môi trường.
- Cấu hình credential cho provider Spring AI bằng placeholder hoặc biến môi trường ánh xạ trực tiếp.
- Cấp biến môi trường trong terminal, IDE và môi trường triển khai.
- Bảo vệ secret, xoay vòng credential và xử lý trường hợp thiếu hoặc sai cấu hình.
- Kiểm tra kết nối mà không làm lộ API key trong log hoặc mã nguồn.

## 1. Vì sao không ghi API key vào mã nguồn?

API key cho phép ứng dụng xác thực với nhà cung cấp AI. Nếu key bị lộ, người khác có thể sử dụng quota, phát sinh chi phí hoặc truy cập tài nguyên thuộc phạm vi key đó. Ghi key trực tiếp trong Java, `application.yml`, file cấu hình được commit hoặc ví dụ gửi lên kho mã nguồn tạo ra rủi ro lâu dài: secret có thể còn trong lịch sử Git ngay cả khi đã xóa ở commit sau.

Hãy tách ba khái niệm:

| Khái niệm | Ví dụ | Mục đích |
|---|---|---|
| Credential | API key do provider cấp | Chứng minh quyền truy cập của ứng dụng với provider. |
| Thuộc tính Spring Boot | `spring.ai.openai.api-key` | Khóa cấu hình mà Spring AI/provider starter đọc. |
| Biến môi trường | `OPENAI_API_KEY` | Kênh cung cấp giá trị cấu hình cho tiến trình ứng dụng. |

Tên biến môi trường không nhất thiết trùng với tên thuộc tính Spring Boot. Ta có thể dùng placeholder để nối hai tên này. Một cách khác là đặt biến môi trường theo quy tắc ánh xạ thuộc tính của Spring Boot, ví dụ `SPRING_AI_OPENAI_API_KEY` tương ứng với `spring.ai.openai.api-key`.

Không đưa API key vào JavaScript chạy trên trình duyệt, ứng dụng di động, mã HTML, URL, tham số dòng lệnh được lưu trong lịch sử shell hoặc thông báo lỗi. Credential của provider phải nằm ở phía server và chỉ được cấp cho tiến trình thực sự cần gọi provider.

## 2. Cấu hình Spring AI bằng placeholder

Giả sử ứng dụng dùng provider OpenAI và đã thêm starter Spring AI tương ứng vào build. Trong `src/main/resources/application.yml`, khai báo thuộc tính API key bằng placeholder:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
```

Trong cấu hình này:

- `spring.ai.openai.api-key` là thuộc tính credential của provider.
- `${OPENAI_API_KEY}` yêu cầu Spring Boot lấy giá trị từ biến môi trường có tên `OPENAI_API_KEY`.
- `spring.ai.openai.chat.options.model` chọn model chat theo tên do provider hỗ trợ.
- `OPENAI_CHAT_MODEL` cho phép thay model giữa các môi trường mà không sửa file cấu hình.

Tên thuộc tính và khả năng của từng provider phụ thuộc starter và phiên bản Spring AI đang dùng. Với provider khác, hãy dùng namespace và tài liệu cấu hình của starter tương ứng; không sao chép `spring.ai.openai.*` sang provider khác rồi giả định nó sẽ hoạt động.

Nếu model có thể dùng chung ở các môi trường, có thể khai báo tên model trực tiếp trong file cấu hình vì đây thường không phải secret. Nếu muốn cho phép giá trị mặc định, placeholder hỗ trợ dạng `${OPENAI_CHAT_MODEL:ten-model}`. Không nên đặt giá trị mặc định giả cho API key: cấu hình thiếu credential cần được phát hiện rõ ràng.

Một lựa chọn khác là bỏ placeholder và đặt trực tiếp biến môi trường theo tên thuộc tính:

```text
SPRING_AI_OPENAI_API_KEY
SPRING_AI_OPENAI_CHAT_OPTIONS_MODEL
```

Spring Boot dùng quy tắc relaxed binding để ánh xạ tên biến môi trường sang thuộc tính cấu hình. Cách này hữu ích khi muốn quản lý toàn bộ cấu hình bằng môi trường triển khai. Không cần khai báo đồng thời cả hai cách nếu chúng cùng đặt một thuộc tính; nhiều nguồn cấu hình có thể ghi đè lẫn nhau và khiến việc tìm giá trị thực tế khó hơn.

## 3. Cấp biến môi trường khi phát triển

Biến môi trường được đọc từ môi trường của tiến trình. Việc khai báo trong một terminal không tự động làm biến xuất hiện trong terminal khác hoặc trong một IDE đã mở trước đó. Hãy cấp biến trong đúng môi trường khởi chạy ứng dụng.

### 3.1. Windows PowerShell

Trong cửa sổ PowerShell dùng để chạy ứng dụng:

```powershell
$env:OPENAI_API_KEY = "<API_KEY_DUOC_CAP>"
$env:OPENAI_CHAT_MODEL = "<TEN_MODEL_PROVIDER_HO_TRO>"
.\mvnw spring-boot:run
```

Hoặc nếu dự án dùng Gradle Wrapper:

```powershell
$env:OPENAI_API_KEY = "<API_KEY_DUOC_CAP>"
$env:OPENAI_CHAT_MODEL = "<TEN_MODEL_PROVIDER_HO_TRO>"
.\gradlew bootRun
```

Các biến đặt bằng `$env:` có phạm vi trong tiến trình PowerShell hiện tại và tiến trình con được khởi chạy từ đó. Khi đóng cửa sổ, các biến này không còn trong phiên đó. Đây là cách thuận tiện để thử nghiệm cục bộ mà không lưu key vào file dự án.

### 3.2. Linux hoặc macOS

Trong terminal chạy ứng dụng:

```bash
export OPENAI_API_KEY="<API_KEY_DUOC_CAP>"
export OPENAI_CHAT_MODEL="<TEN_MODEL_PROVIDER_HO_TRO>"
./mvnw spring-boot:run
```

Với Gradle Wrapper, dùng `./gradlew bootRun`. Lệnh `export` áp dụng cho shell hiện tại và các tiến trình con được khởi chạy từ shell đó.

Không chụp màn hình hoặc chia sẻ terminal có chứa giá trị key. Khi cần xác nhận biến đã được cấp, hãy kiểm tra sự hiện diện của biến mà không in giá trị bí mật ra màn hình hoặc log.

### 3.3. Cấu hình trong IDE

Khi chạy ứng dụng từ IntelliJ IDEA, Eclipse hoặc IDE khác, tiến trình ứng dụng thường được tạo bởi IDE thay vì terminal đang mở. Vì vậy, biến đã đặt trong một terminal riêng có thể không được IDE nhìn thấy.

Trong cấu hình Run/Debug của IDE:

1. Mở cấu hình chạy ứng dụng Spring Boot.
2. Tìm phần Environment variables hoặc môi trường chạy.
3. Thêm `OPENAI_API_KEY` và `OPENAI_CHAT_MODEL` với giá trị tương ứng.
4. Lưu cấu hình ở phạm vi cá nhân hoặc dùng cơ chế secret của IDE/nhóm nếu có.
5. Khởi chạy lại ứng dụng để tiến trình nhận giá trị mới.

Tránh commit file cấu hình chạy cá nhân nếu file đó chứa secret. Tên biến và cấu hình không bí mật có thể được ghi trong tài liệu onboarding để mọi thành viên thiết lập nhất quán.

## 4. File `.env` và cấu hình theo môi trường

Nhiều công cụ phát triển hỗ trợ file `.env` với cú pháp dạng `TEN_BIEN=gia_tri`. Tuy nhiên, Spring Boot không tự động nạp file `.env` chỉ vì file đó nằm ở thư mục gốc dự án. Một công cụ chạy, plugin IDE, Docker Compose hoặc thư viện dotenv có thể nạp file này, nhưng đó là hành vi của công cụ bổ sung chứ không phải mặc định của Spring Boot.

Ví dụ nội dung file `.env` cục bộ:

```dotenv
OPENAI_API_KEY=<API_KEY_DUOC_CAP>
OPENAI_CHAT_MODEL=<TEN_MODEL_PROVIDER_HO_TRO>
```

Nếu dự án chọn sử dụng `.env`, cần xác định rõ thành phần nào đọc file và chuyển các cặp tên/giá trị thành môi trường của tiến trình. Không tự giả định placeholder `${OPENAI_API_KEY}` sẽ đọc file `.env` trực tiếp.

Nếu lưu file `.env` trên máy phát triển, hãy thêm file chứa secret vào `.gitignore`, ví dụ:

```gitignore
.env
.env.*
!.env.example
```

File `.env.example` chỉ nên chứa tên biến và giá trị minh họa không thể dùng để xác thực:

```dotenv
OPENAI_API_KEY=
OPENAI_CHAT_MODEL=
```

Không sao chép key thật vào `.env.example`, tài liệu, ảnh chụp màn hình hoặc file cấu hình mẫu. Quy tắc `.gitignore` không xóa một file đã được Git theo dõi; nếu secret từng được commit, cần gỡ khỏi lịch sử/quy trình phân phối theo hướng dẫn của nhóm và thu hồi hoặc xoay vòng key ngay.

Spring Boot cũng hỗ trợ cấu hình theo profile như `application-dev.yml` hoặc `application-prod.yml`. Profile có thể thay đổi model, timeout hay các tùy chọn không bí mật. Với credential, tiếp tục dùng biến môi trường hoặc secret store được môi trường triển khai cấp vào; tránh tạo file profile chứa key thật rồi commit.

## 5. Cấp credential trong môi trường triển khai

Trong production, biến môi trường thường được quản lý bởi nền tảng triển khai hoặc hệ thống quản lý secret. Quy trình khái quát là:

1. Tạo credential riêng cho ứng dụng hoặc môi trường tại provider.
2. Lưu credential trong secret manager hoặc kho secret của nền tảng triển khai.
3. Cấp quyền đọc secret tối thiểu cho workload/identity chạy ứng dụng.
4. Ánh xạ secret thành biến môi trường hoặc nguồn cấu hình được Spring Boot hỗ trợ.
5. Khởi động hoặc triển khai lại workload để tiến trình nhận cấu hình mới.
6. Theo dõi lỗi xác thực và chi phí sử dụng mà không ghi giá trị credential vào log.

Ví dụ cấu hình Docker Compose có thể tham chiếu biến môi trường của máy chạy Compose:

```yaml
services:
  spring-ai-app:
    image: spring-ai-app:latest
    environment:
      OPENAI_API_KEY: ${OPENAI_API_KEY}
      OPENAI_CHAT_MODEL: ${OPENAI_CHAT_MODEL}
```

Lệnh Compose và cách nạp biến cần được thực hiện trong môi trường triển khai phù hợp. Cấu hình `environment` ở trên chuyển giá trị vào container; nó không tự tạo secret an toàn. Với production, hãy lấy giá trị từ cơ chế secret của nền tảng thay vì đặt key trực tiếp trong file Compose được lưu trong Git.

`env_file` của Docker Compose có thể thuận tiện cho môi trường phát triển, nhưng file được tham chiếu vẫn là một file chứa secret cần bảo vệ. Đối với Kubernetes hoặc nền tảng cloud, sử dụng Secret/secret manager cùng cơ chế phân quyền, mã hóa, audit và rotation mà nền tảng cung cấp. Hạn chế số người và workload có thể đọc credential.

## 6. Bảo vệ và quản lý vòng đời API key

Credential cần được quản lý như một tài sản bảo mật:

- **Phạm vi tối thiểu:** tạo key dành riêng cho ứng dụng hoặc môi trường nếu provider hỗ trợ; chỉ cấp quyền và hạn mức cần thiết.
- **Tách môi trường:** không dùng chung key phát triển, staging và production. Việc tách giúp giới hạn ảnh hưởng khi một môi trường bị lộ.
- **Lưu trữ:** ưu tiên secret manager hoặc cơ chế secret tích hợp của nền tảng. Hạn chế lưu secret dạng văn bản trong file trên máy cá nhân.
- **Không ghi log:** không log toàn bộ environment, object cấu hình, request header `Authorization`, URL có key hoặc exception chứa request đã gắn credential.
- **Không gửi về client:** backend gọi provider và giữ credential; frontend chỉ gọi API của ứng dụng.
- **Xoay vòng:** tạo key mới, cập nhật secret, triển khai tiến trình dùng key mới, xác nhận hoạt động rồi thu hồi key cũ theo quy trình provider.
- **Ứng phó rò rỉ:** thu hồi key bị lộ càng sớm càng tốt, xem lại lịch sử sử dụng/chi phí, kiểm tra nơi key đã xuất hiện và cấp credential thay thế.

Biến môi trường giúp tách cấu hình khỏi mã nguồn, nhưng không tự biến secret thành an toàn tuyệt đối. Người có quyền truy cập tiến trình, máy chủ, cấu hình triển khai hoặc dump bộ nhớ có thể vẫn tiếp cận giá trị. Do đó, cần kết hợp quản lý quyền, secret store, log an toàn và giám sát sử dụng.

## 7. Kiểm tra cấu hình và xử lý lỗi

Khi ứng dụng không gọi được provider, hãy kiểm tra theo thứ tự:

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Placeholder không được phân giải | Biến môi trường chưa được cấp cho tiến trình hoặc tên biến sai. | Kiểm tra tên placeholder và sự hiện diện của biến trong đúng terminal/IDE/container chạy ứng dụng; không in giá trị key. |
| Lỗi xác thực hoặc HTTP 401/403 | Key sai, đã bị thu hồi, thiếu quyền hoặc thuộc tài khoản/project không phù hợp. | Kiểm tra trạng thái credential và quyền tại provider; cấp lại qua secret store nếu cần. |
| Không tạo được `ChatModel` | Thiếu provider starter, sai namespace thuộc tính hoặc cấu hình không hợp lệ. | Kiểm tra dependency, tên property theo phiên bản Spring AI và log khởi động đã được che secret. |
| Model không tồn tại hoặc không được phép | Tên model sai hoặc credential không có quyền dùng model đó. | Đối chiếu model ID và quyền của project/provider. |
| Chạy từ terminal được nhưng IDE lỗi | IDE không nhận biến được đặt trong terminal khác. | Cấu hình biến trong Run/Debug hoặc khởi động IDE từ môi trường đã cấp biến. |
| Hoạt động cục bộ nhưng lỗi trong container | Biến chỉ có trên host, chưa được truyền vào container hoặc workload. | Kiểm tra cấu hình môi trường/secret của container và khởi động lại workload sau khi cập nhật. |

Nếu placeholder bắt buộc không có giá trị, Spring có thể báo lỗi khi nạp cấu hình hoặc khởi tạo bean tùy thời điểm thuộc tính được sử dụng. Hãy để ứng dụng thất bại rõ ràng khi thiếu credential cần thiết thay vì âm thầm dùng một key giả hoặc giá trị mặc định không hợp lệ.

Không ghi nội dung biến môi trường vào log để chẩn đoán. Có thể kiểm tra biến đã tồn tại bằng phép kiểm tra boolean, kiểm tra tên thuộc tính đã bind mà không hiển thị giá trị hoặc xem thông báo lỗi đã được lọc. Không bật log mức TRACE/DEBUG cho request provider trong production nếu chưa xác nhận các header và payload nhạy cảm được che đúng cách.

## 8. Kiểm thử mà không phụ thuộc secret thật

Không phải mọi bài kiểm thử đều cần gọi provider thật. Nên tách các lớp kiểm thử:

| Loại kiểm thử | Mục tiêu | Có cần API key thật? |
|---|---|---|
| Unit test logic ứng dụng | Kiểm tra prompt, xử lý response, validator và xử lý lỗi với mock/fake. | Không. |
| Kiểm thử cấu hình | Kiểm tra tên property, placeholder, profile và binding. | Thường không; có thể dùng giá trị giả trong môi trường test. |
| Integration test với provider | Kiểm tra xác thực và gọi model thực tế. | Có, nhưng dùng key riêng, hạn mức thấp và môi trường được kiểm soát. |
| Smoke test sau triển khai | Xác nhận cấu hình và kết nối theo cách có giới hạn. | Có thể cần; bảo vệ endpoint và tránh gọi model liên tục. |

Ví dụ, unit test cho service có thể mock `ChatModel` để trả về `ChatResponse` đã dựng sẵn. Test đó xác minh logic ứng dụng mà không cần key hoặc chi phí gọi model. Integration test dùng provider thật nên cần được phân loại riêng, tránh chạy tự động trong mọi vòng build nếu làm phát sinh chi phí hoặc phụ thuộc mạng ngoài.

Không dùng endpoint liveness để gọi model liên tục. Việc gọi provider trong health check có thể tạo chi phí, kích hoạt rate limit và khiến ứng dụng bị đánh dấu không khỏe khi provider gặp sự cố ngắn hạn. Nếu cần readiness phụ thuộc provider, thiết kế kiểm tra có giới hạn và cân nhắc tác động đến khả năng phục vụ các chức năng khác của ứng dụng.

## 9. Quy trình thiết lập hoàn chỉnh

Một quy trình thiết lập cục bộ có thể thực hiện như sau:

1. Thêm provider starter tương thích với phiên bản Spring AI đang dùng và cấu hình dependency management của dự án.
2. Khai báo thuộc tính provider trong `application.yml`, tham chiếu API key qua `${OPENAI_API_KEY}`.
3. Nhận API key từ nguồn được phê duyệt và cấp vào terminal hoặc Run/Debug configuration của IDE.
4. Cấp tên model hợp lệ qua `OPENAI_CHAT_MODEL` hoặc khai báo giá trị không bí mật trong file cấu hình.
5. Khởi động ứng dụng và kiểm tra log khởi động để phát hiện lỗi cấu hình, bảo đảm log không chứa credential.
6. Chạy một integration test có kiểm soát hoặc thao tác thử nghiệm giới hạn để xác nhận provider chấp nhận credential.
7. Xóa key khỏi phiên môi trường khi hoàn tất nếu không còn cần; với key có dấu hiệu lộ, thu hồi và xoay vòng.

Trước khi triển khai, hãy xác nhận secret được lưu trong kho phù hợp, quyền đọc đã giới hạn, biến được cấp cho đúng workload và quy trình thay key đã được kiểm thử. Mỗi môi trường nên có cấu hình riêng và có thể thay đổi mà không cần sửa hoặc đóng gói lại mã nguồn.

## 10. Checklist an toàn cho cấu hình Spring AI

- [ ] Provider starter và namespace thuộc tính khớp với phiên bản Spring AI đang dùng.
- [ ] API key được lấy từ biến môi trường hoặc secret store.
- [ ] Không có credential thật trong mã nguồn, Git, file mẫu hoặc tài liệu.
- [ ] Biến môi trường được cấp cho đúng tiến trình (terminal, IDE hoặc container).
- [ ] Tên model và các tùy chọn được provider hỗ trợ.
- [ ] Credential được tách theo môi trường và có quyền tối thiểu.
- [ ] Log không ghi API key, Authorization header hoặc toàn bộ cấu hình nhạy cảm.
- [ ] Unit test không cần key thật; integration test dùng credential riêng và có giới hạn.
- [ ] Đã có quy trình xoay vòng và thu hồi key khi cần.
- [ ] Frontend không nhận hoặc lưu credential của provider.

Khi dùng biến môi trường và secret store đúng cách, ứng dụng Spring Boot có thể giữ mã nguồn ổn định trong khi credential và tùy chọn provider được quản lý theo từng môi trường. Đây là bước thiết lập cần thiết để sử dụng `ChatModel`, `ChatClient` và các tính năng Spring AI một cách có kiểm soát, dễ triển khai và an toàn hơn.
