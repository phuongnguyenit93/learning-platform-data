# Giữ cấu hình thực hành có thể tái tạo và không chứa bí mật

## 1. Tái tạo môi trường không có nghĩa sao chép mọi dữ liệu

Một môi trường lab Keycloak có thể chạy tốt trên máy của một người nhưng khó dùng lại khi image không rõ phiên bản, cấu hình được sửa bằng tay mà không ghi nhận và mật khẩu nằm trong file chia sẻ. Đến khi cần đặt lại lab, người học không biết điều gì phải giữ và điều gì được phép tạo mới.

Một lab có thể tái tạo cần mô tả được:

- Phần mềm và phiên bản được chạy.
- Cấu hình máy chủ không nhạy cảm.
- Cấu trúc realm, client, role và group dùng để học.
- Cách nhận bí mật tại thời điểm cần dùng.
- Các bước khởi tạo, kiểm chứng, dừng và đặt lại dữ liệu.

Không cần làm cho mọi lần chạy có cùng mật khẩu, token, cookie, session ID hoặc định danh người dùng nội bộ. Các giá trị này có thể và nên được tạo riêng theo vòng đời của chúng. Điều cần lặp lại là cấu trúc và hành vi của bài thực hành.

Bài này tổ chức một bộ mẫu cho lab local, sử dụng Docker Compose và Keycloak. Các file, lệnh và đoạn JSON là ví dụ để người học tạo trong thư mục lab của mình; không phụ thuộc ứng dụng viết bằng ngôn ngữ cụ thể.

## 2. Tách bốn nhóm đầu vào

| Nhóm | Ví dụ | Có nên đưa vào bộ mẫu chia sẻ? |
|---|---|---|
| Artifact và lựa chọn ổn định | Phiên bản/digest image, chế độ chạy | Có, chốt rõ và quản lý phiên bản |
| Cấu hình không nhạy cảm | Tên realm lab, cổng local, redirect URI thử nghiệm | Có, khi không chứa thông tin nội bộ cần bảo vệ |
| Bí mật | Mật khẩu quản trị, DB password, client secret, khóa riêng | Không chứa giá trị thật; chỉ mô tả nguồn cấp |
| Dữ liệu trạng thái | Người dùng thật, phiên, token, dữ liệu volume | Không xem là file cấu hình để chia sẻ |

Một file có tên `config`, `.env` hoặc `realm-export.json` không tự thuộc nhóm an toàn. Phân loại theo nội dung thực tế.

Cũng cần xem thông tin xác thực đã băm là dữ liệu nhạy cảm. “Không có mật khẩu rõ” không có nghĩa có thể công bố bản ghi credential của người dùng.

```mermaid
flowchart LR
    R[Kho mẫu không có bí mật] --> C[Cấu hình môi trường lab]
    S[Bí mật được cấp lúc chạy] --> B[Khởi tạo có kiểm soát]
    C --> B
    B --> K[Keycloak]
    K --> V[(Volume và dữ liệu trạng thái)]
    T[Realm template đã kiểm tra] --> K
    K --> Q[Kiểm chứng hành vi]
```

## 3. Chốt artifact để kết quả có thể đối chiếu

Một bộ lab cần ghi rõ image được sử dụng. Tránh `latest` vì tên đó có thể trỏ đến nội dung khác theo thời điểm tải.

Các mức chốt thường gặp:

| Cách tham chiếu | Đặc điểm |
|---|---|
| Tag biến động như `latest` | Thuận tiện nhưng khó bảo đảm hai lần tải là cùng phần mềm |
| Tag phiên bản cụ thể | Dễ đọc và đối chiếu; vẫn cần hiểu chính sách registry về việc thay tag |
| Digest | Xác định nội dung artifact chặt hơn |

Người phụ trách lab nên chọn một bản Keycloak phù hợp chính sách cập nhật, kiểm chứng các tùy chọn và giao diện của bản đó, rồi ghi lại tag hoặc digest trong cấu hình không nhạy cảm. Việc chốt phiên bản không thay thế hoạt động cập nhật; khi cần nâng, tạo một thay đổi được kiểm tra và ghi nhận rõ.

Không tự bịa một digest trong tài liệu. Digest phải lấy từ artifact thực tế. Với lab nhiều nền tảng CPU, cần hiểu tham chiếu đang chốt manifest đa nền tảng hay một image cho kiến trúc cụ thể.

Trong ví dụ dưới đây, `<APPROVED_VERSION>` là chỗ bắt buộc thay bằng phiên bản đã chốt trước khi chạy. Đây là ký hiệu mẫu, không phải một tag thực tế.

## 4. Bộ file đề xuất

```text
keycloak-repro-lab/
├── compose.yaml
├── compose.bootstrap.yaml
├── .env.example
├── .env
├── .gitignore
├── .dockerignore
├── realm-template/
│   └── learning-lab-realm.json
└── README.md
```

Trách nhiệm của từng phần:

- `compose.yaml`: mô tả cách chạy thường ngày, không chứa bí mật bootstrap.
- `compose.bootstrap.yaml`: phần bổ sung chỉ dùng khi cần khởi tạo quản trị, tham chiếu bí mật từ môi trường tiến trình.
- `.env.example`: các biến không nhạy cảm và chỗ cần điền.
- `.env`: cấu hình cục bộ đã điền; không cần chứa mật khẩu trong thiết kế này.
- `realm-template`: dữ liệu khai báo đã được kiểm tra, không có credential thật.
- `.gitignore`: giảm nguy cơ thêm file cục bộ hoặc dữ liệu xuất vào Git.
- `.dockerignore`: giảm nguy cơ gửi file nhạy cảm vào build context khi có bước build image.
- `README.md`: hướng dẫn vòng đời lab và các tiêu chí kiểm chứng.

Các bản dump, export chưa kiểm tra, HAR, ảnh chụp nhạy cảm và backup không nằm trong tập file chia sẻ mặc định.

## 5. Cấu hình chạy thường ngày

### 5.1. `.env.example` chỉ chứa dữ liệu không bí mật

```dotenv
KEYCLOAK_IMAGE=quay.io/keycloak/keycloak:<APPROVED_VERSION>
KEYCLOAK_HTTP_PORT=8080
LAB_ADMIN_USERNAME=lab-admin
```

Sau khi sao chép thành `.env`, thay `<APPROVED_VERSION>` bằng tag đã chốt của khóa học hoặc thay toàn bộ tham chiếu image bằng digest đã xác minh. Không chạy nguyên ký hiệu mẫu.

Nếu nhóm chọn lưu một hồ sơ cấu hình không nhạy cảm theo môi trường trong Git, có thể làm vậy theo quy ước rõ ràng. Điều cần giữ là không đưa giá trị bí mật vào hồ sơ đó và không phụ thuộc vào một file chỉ có trên máy tác giả mà người khác không biết phải tạo thế nào.

### 5.2. `compose.yaml`

```yaml
name: keycloak-repro-lab

services:
  keycloak:
    image: ${KEYCLOAK_IMAGE:?Set a pinned KEYCLOAK_IMAGE}
    command: ["start-dev", "--import-realm"]
    ports:
      - "127.0.0.1:${KEYCLOAK_HTTP_PORT:-8080}:8080"
    volumes:
      - keycloak_lab_data:/opt/keycloak/data
      - ./realm-template:/opt/keycloak/data/import:ro
    restart: "no"

volumes:
  keycloak_lab_data:
```

Thiết kế này có các chủ đích:

- Chỉ công bố HTTP trên loopback của host cho lab local.
- Giữ dữ liệu phát triển trong một named volume.
- Mount realm template ở chế độ chỉ đọc vào vị trí import của lab.
- Không đưa thông tin quản trị bootstrap vào cấu hình chạy thường ngày.
- Giữ tên project ổn định để không vô tình tạo một bộ volume khác do thay tên thư mục.

`start-dev` và database phát triển phục vụ một instance học tập. Chúng không thay cho thiết kế database, TLS, backup và tính sẵn sàng cao của hệ thống vận hành.

### 5.3. `compose.bootstrap.yaml`

```yaml
services:
  keycloak:
    environment:
      KC_BOOTSTRAP_ADMIN_USERNAME: ${LAB_ADMIN_USERNAME:-lab-admin}
      KC_BOOTSTRAP_ADMIN_PASSWORD: ${KC_BOOTSTRAP_ADMIN_PASSWORD:?Provide bootstrap password for this invocation}
```

Các biến bootstrap cần phù hợp phiên bản Keycloak đã chốt. Không trộn tên biến và hành vi từ các hướng dẫn thuộc những dòng phiên bản khác nhau.

File này không có mật khẩu thật. Nó chỉ yêu cầu mật khẩu được cung cấp cho lệnh khởi tạo. Khi chỉ đọc `compose.yaml`, các lệnh vận hành thường ngày không cần giải quyết một biến bí mật bootstrap đã bị xóa khỏi môi trường.

Việc tách override cũng tránh một lỗi vận hành phổ biến: đặt biểu thức bắt buộc chứa password trong file chính, rồi sau khi xóa biến password lại không thể chạy `logs`, `ps` hoặc `down` vì Compose từ chối đọc cấu hình.

## 6. Nhận mật khẩu ngoài file cấu hình

Có nhiều cách cấp bí mật lúc chạy: nhập tương tác, công cụ quản lý bí mật hoặc khả năng của nền tảng triển khai. Với lab local, có thể nhập tương tác để tránh đưa mật khẩu vào file và lịch sử lệnh.

Ví dụ PowerShell sau giả định đang dùng một terminal lab riêng và chưa đặt sẵn `KC_BOOTSTRAP_ADMIN_PASSWORD` cho mục đích khác:

```powershell
$labBootstrapPassword = Read-Host 'Mat khau quan tri cho lab moi' -AsSecureString

try {
    $env:KC_BOOTSTRAP_ADMIN_PASSWORD = [System.Net.NetworkCredential]::new('', $labBootstrapPassword).Password

    docker compose -f compose.yaml -f compose.bootstrap.yaml config --quiet
    if ($LASTEXITCODE -ne 0) {
        throw 'Cau hinh Compose khong hop le'
    }

    docker compose -f compose.yaml -f compose.bootstrap.yaml up -d
    if ($LASTEXITCODE -ne 0) {
        throw 'Khong khoi tao duoc container lab'
    }
}
finally {
    Remove-Item Env:KC_BOOTSTRAP_ADMIN_PASSWORD -ErrorAction SilentlyContinue
    $labBootstrapPassword.Dispose()
}
```

Mật khẩu không xuất hiện như một chuỗi literal trong lệnh được ghi lịch sử. `finally` xóa biến môi trường khỏi tiến trình PowerShell sau thao tác, kể cả khi có lỗi.

Tuy nhiên, cách này vẫn chuyển bí mật thành giá trị môi trường của container. Người có quyền quản trị Docker hoặc quyền xem metadata container có thể có khả năng truy cập nó. Đây là một lựa chọn thực dụng cho lab local, không phải một kho bí mật an toàn cho mọi mô hình đe dọa.

Không in biến môi trường, không chạy cấu hình Compose đầy đủ rồi chia sẻ đầu ra, và không hiểu `SecureString` là bằng chứng bí mật chưa bao giờ tồn tại dưới dạng rõ khi được chuyển cho ứng dụng.

### Sau khi bootstrap thành công

Dùng file chính để xem trạng thái và log:

```text
docker compose ps
docker compose logs --tail 100 keycloak
```

Đợi Keycloak sẵn sàng, đăng nhập quản trị và xác nhận dữ liệu khởi tạo đã được lưu. Sau đó có thể tạo lại service bằng cấu hình thường ngày:

```text
docker compose up -d
```

Compose áp dụng file chính, không có environment bootstrap từ override. Với cùng named volume đã khởi tạo thành công, tài khoản quản trị vẫn nằm trong dữ liệu; không cần tiếp tục giữ mật khẩu bootstrap trong cấu hình container chỉ để chạy hàng ngày.

Bước này không tự thay hoặc thu hồi mật khẩu của tài khoản đã tạo. Khi cần quản lý mật khẩu hiện hữu, dùng quy trình quản trị phù hợp. Đổi biến bootstrap không phải cơ chế đặt lại mật khẩu cho một hệ thống đã có dữ liệu.

## 7. Realm template chỉ chứa cấu trúc đã duyệt

Một realm mẫu có thể mô tả realm, client public phục vụ lab, role và group mà không chứa credential.

Ví dụ `realm-template/learning-lab-realm.json`:

```json
{
  "realm": "learning-lab",
  "enabled": true,
  "registrationAllowed": false,
  "resetPasswordAllowed": false,
  "verifyEmail": false,
  "roles": {
    "realm": [
      {
        "name": "learner",
        "description": "Role dung trong bai thuc hanh"
      }
    ]
  },
  "groups": [
    {
      "name": "learners",
      "realmRoles": ["learner"]
    }
  ],
  "clients": [
    {
      "clientId": "learning-web",
      "protocol": "openid-connect",
      "enabled": true,
      "publicClient": true,
      "standardFlowEnabled": true,
      "directAccessGrantsEnabled": false,
      "serviceAccountsEnabled": false,
      "redirectUris": [
        "http://localhost:3000/auth/callback"
      ],
      "webOrigins": [
        "http://localhost:3000"
      ]
    }
  ]
}
```

Schema và hành vi import phải được kiểm tra với phiên bản đã chốt. Mẫu này chỉ tạo cấu trúc phục vụ các bài học tiếp theo; nó không tạo ứng dụng tại cổng 3000 và không chứng minh redirect/callback của ứng dụng đã hoạt động.

Client public không có client secret để đóng gói. Không chọn public client chỉ để né quản lý bí mật khi kiến trúc ứng dụng thực sự cần confidential client. Loại client phải theo khả năng giữ bí mật và mô hình giao thức của ứng dụng.

Mẫu không chứa tài khoản người dùng và mật khẩu cố định. Sau khởi tạo, người học có thể tạo `learner01` qua giao diện quản trị rồi đặt mật khẩu riêng cho lượt lab. Runbook cần ghi rõ bước đó để việc thiếu user không bị hiểu là lỗi import.

### Import lúc khởi động không phải cơ chế đồng bộ mọi thay đổi

Với quy trình import realm lúc khởi động của bản phân phối phù hợp, realm chưa tồn tại có thể được tạo từ file mẫu. Khi realm đã tồn tại, không mặc định rằng sửa JSON rồi restart sẽ ghi đè mọi dữ liệu cũ.

Cần phân biệt:

- **Khởi tạo sạch:** database chưa có realm, áp dụng mẫu để tạo cấu trúc ban đầu.
- **Cập nhật hệ thống đang có:** thay đổi cấu hình qua API/quản trị hoặc một quy trình migration được thiết kế.
- **Đặt lại lab:** xóa có chủ đích dữ liệu lab rồi khởi tạo lại từ mẫu.

Không dùng mong đợi “mỗi lần start đều đồng bộ về JSON” nếu công cụ đang dùng không cung cấp hành vi đó. Cũng không dùng import như một cách sửa dữ liệu vận hành mà chưa đánh giá phạm vi và khả năng ghi đè.

## 8. Không coi export là file cấu hình an toàn sẵn có

Một bản export có thể rất hữu ích để xem cấu trúc hiện tại nhưng chưa chắc phù hợp đưa vào kho mẫu.

Tùy phương thức và phạm vi export, dữ liệu có thể chứa hoặc tham chiếu:

- Người dùng, email và các thuộc tính nhận dạng.
- Credential hoặc dữ liệu xác thực đã băm.
- Client secret.
- Thông tin xác thực SMTP hoặc nhà cung cấp danh tính.
- Cấu hình thành phần liên kết có giá trị nhạy cảm.
- Khóa hoặc thông tin cần bảo vệ theo cơ chế đang dùng.

Một số cách export có thể che hoặc bỏ một số trường. Điều đó không đảm bảo mọi trường khác đều an toàn. Placeholder che bí mật cũng có thể làm file không dùng được để tái tạo hành vi như mong muốn.

### Ưu tiên xây mẫu theo danh sách cho phép

Cách dễ kiểm soát hơn là bắt đầu bằng mẫu nhỏ chỉ chứa các trường cần cho bài học, rồi thêm từng phần có chủ đích. Không lấy một bản export lớn từ hệ thống thật và chỉ xóa các trường có tên `password`.

Tên trường không phải công cụ phát hiện bí mật hoàn chỉnh. Bí mật có thể nằm trong `config`, `value`, một chuỗi JSON lồng hoặc cấu trúc đặc thù nhà cung cấp. Mã hóa Base64 cũng không làm dữ liệu trở thành không bí mật.

Một quy trình chuyển export thành mẫu có thể gồm:

1. Giữ bản export thô ở nơi riêng có quyền truy cập phù hợp.
2. Chọn các đối tượng cấu hình cần cho bài học.
3. Loại bỏ dữ liệu người dùng và giá trị xác thực.
4. Thay địa chỉ nội bộ bằng các giá trị lab có chủ đích.
5. Kiểm tra cả các trường lồng và cấu hình nhà cung cấp.
6. Import vào một môi trường lab sạch.
7. Kiểm chứng hành vi được mô tả, không chỉ việc JSON hợp lệ.

Export realm không thay thế mọi loại backup. Nó có phạm vi, tính nhất quán và khả năng khôi phục riêng. Không dùng việc có một file JSON để kết luận có thể phục hồi đầy đủ database, phiên và toàn bộ trạng thái của Keycloak.

## 9. Git và build context là hai đường rò rỉ khác nhau

### 9.1. `.gitignore`

Ví dụ:

```gitignore
.env
.env.*
!.env.example
secrets/
exports/
backups/
*.har
*.key
*.p12
*.pfx
```

Danh sách này giảm nguy cơ thêm file cục bộ thường gặp. Không bỏ qua toàn bộ `*.json` vì realm template JSON là một phần cần quản lý phiên bản.

`.gitignore` không bảo vệ file đã được Git theo dõi. Nó cũng không ngăn một người cố tình thêm file bị ignore. Khi bí mật đã từng được commit, xóa file ở commit mới chưa xóa nội dung khỏi lịch sử.

Cần kiểm tra thay đổi trước khi commit và có cơ chế quét bí mật phù hợp. Công cụ quét hỗ trợ phát hiện, không phải bằng chứng rằng mọi chuỗi nhạy cảm đã được loại bỏ.

### 9.2. `.dockerignore`

Nếu về sau lab có Dockerfile riêng, build context là một đường cần kiểm soát riêng:

```dockerignore
.git/
.env
.env.*
secrets/
exports/
backups/
*.har
*.key
*.p12
*.pfx
```

File bị Git ignore vẫn có thể được gửi vào build context nếu Docker không được cấu hình loại trừ. Một lệnh `COPY . ...` quá rộng có thể vô tình đóng gói dữ liệu không cần thiết.

Không đưa bí mật vào image bằng `ARG`, `ENV` hoặc file được copy rồi xóa ở bước sau. Layer, cache build hoặc log có thể vẫn giữ dữ liệu. Cũng không đặt realm export chưa kiểm tra vào image chỉ để “mang cấu hình theo container”.

## 10. Viết runbook đủ để người khác tái tạo

Một `README.md` cho lab nên mô tả theo vòng đời, không chỉ đưa một lệnh `docker compose up`.

Nội dung tối thiểu:

```text
1. Mục tiêu và giới hạn của lab
2. Phiên bản Docker/Compose và image Keycloak đã chốt
3. Các file cần có, biến không nhạy cảm cần điền
4. Cách nhận bí mật cho lần bootstrap
5. Lệnh khởi tạo và dấu hiệu sẵn sàng
6. Địa chỉ quản trị, realm và tài khoản người học cần tạo
7. Các kết quả cần kiểm chứng
8. Cách dừng nhưng giữ dữ liệu
9. Cách đặt lại dữ liệu lab
10. Cách cập nhật phiên bản và báo lỗi đã loại bỏ bí mật
```

Không ghi mật khẩu thật vào runbook. Có thể ghi tên tài khoản lab không nhạy cảm và hướng dẫn lấy/đặt mật khẩu bằng cơ chế phù hợp.

Nếu một thao tác được thực hiện qua giao diện, hãy ghi rõ đối tượng, trường và kết quả mong đợi. Ví dụ: “tạo user `learner01` trong realm `learning-lab`, đặt mật khẩu riêng, không cấp quyền quản trị”. Tránh chỉ ghi “cấu hình như lần trước”.

Tài liệu nên chỉ rõ phần nào đã được kiểm chứng trên phiên bản khóa học. Khi nâng phiên bản, đánh giá lại import, tùy chọn bootstrap và các bước giao diện thay vì chỉ sửa tag trong một dòng.

## 11. Kiểm chứng khả năng tái tạo bằng một lượt sạch

Một môi trường đã tồn tại lâu có thể che việc thiếu đầu vào. Ví dụ, realm còn trong volume làm người học tưởng file import mới đã áp dụng; tài khoản admin cũ làm bootstrap có vẻ hoạt động dù biến mới sai.

Do đó, kiểm chứng tái tạo cần một phạm vi sạch và riêng cho lab, không dùng dữ liệu đang cần giữ. Quy trình có thể là:

1. Kiểm tra bộ file mẫu không chứa bí mật và không dựa vào đường dẫn chỉ có ở máy tác giả.
2. Chốt image và tạo `.env` không bí mật từ mẫu.
3. Khởi tạo với bí mật mới nhận tại thời điểm chạy.
4. Xác nhận Keycloak sẵn sàng và realm mẫu đã có.
5. Tạo người dùng thử nghiệm theo runbook.
6. Kiểm tra đăng nhập và metadata OIDC.
7. Tạo lại container nhưng giữ volume để kiểm tra tính bền.
8. Nếu cần, đặt lại dữ liệu lab rồi lặp lại với một bí mật khác.

Các tiêu chí nên theo hành vi:

| Kiểm chứng | Kết quả cần có |
|---|---|
| Phần mềm | Đúng image/tag hoặc digest đã chốt |
| Cấu trúc | Có realm, client, role và group dự kiến |
| URL | Discovery có issuer đúng địa chỉ lab |
| Xác thực | User thử nghiệm đăng nhập được theo chính sách đã mô tả |
| Bí mật | Bộ file chia sẻ không chứa giá trị credential của lượt chạy |
| Tái khởi động | Dữ liệu còn khi chỉ tạo lại container |
| Đặt lại | Có thể tạo lab mới với bí mật mới theo cùng runbook |

Không yêu cầu token hoặc UUID sinh ra ở hai lượt sạch phải giống nhau. Những giá trị đó không phải tiêu chí tái tạo cấu trúc của bài học.

## 12. Dừng, giữ dữ liệu và đặt lại có chủ đích

Dừng và loại bỏ container nhưng giữ named volume:

```text
docker compose down
```

Lần sau dùng cấu hình thường ngày để tiếp tục:

```text
docker compose up -d
```

Muốn bắt đầu lại toàn bộ trạng thái của đúng lab này:

```text
docker compose down --volumes
```

Lệnh có `--volumes` xóa dữ liệu trong named volume thuộc cấu hình lab, bao gồm realm, user và mật khẩu đã lưu. Chỉ thực hiện khi đang ở đúng thư mục/project và không còn cần dữ liệu đó. Sau reset, chạy lại bước bootstrap và quy trình khởi tạo.

Không dùng các lệnh dọn toàn bộ Docker trên máy chỉ để đặt lại một bài thực hành. Phạm vi dọn dẹp phải khớp phạm vi lab.

Nếu một nhóm muốn giữ dữ liệu qua nhiều bài, cần nói rõ “tiếp tục trên volume hiện có” hay “bắt đầu từ trạng thái sạch”. Hai chế độ đó có điều kiện và kết quả import khác nhau.

## 13. Khi phát hiện bí mật đã lọt vào file chia sẻ

Một bí mật đã xuất hiện trong kho mã nguồn, image, log hoặc file chia sẻ phải được xử lý theo phạm vi lộ thực tế. Việc đổi tên file hoặc thêm `.gitignore` sau đó không thu hồi bí mật.

Trình tự xử lý phù hợp thường gồm:

- Thu hồi hoặc luân chuyển credential đã lộ.
- Xác định những nơi đã lưu bản sao, gồm lịch sử Git, registry, artifact, log và hệ thống hỗ trợ.
- Loại bỏ hoặc hạn chế truy cập các bản sao theo quy trình của nơi lưu.
- Kiểm tra các tài khoản/dịch vụ dùng lại cùng credential.
- Sửa bộ mẫu để lỗi không lặp lại ở lượt khởi tạo sau.

Với token ngắn hạn cũng không nên xem việc “sắp hết hạn” là đủ nếu nó đã cho phép truy cập trong khoảng bị lộ. Với khóa riêng hoặc credential dùng lâu dài, phạm vi xử lý có thể rộng hơn một file.

Trong lab, lựa chọn quan trọng từ đầu là không dùng lại mật khẩu hoặc khóa của hệ thống thật. Nhờ vậy, thao tác học tập và khắc phục không kéo theo phạm vi ảnh hưởng ngoài bài thực hành.

## 14. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| `.env` luôn là file bí mật | Tùy nội dung; trong thiết kế này `.env` chỉ giữ cấu hình không nhạy cảm |
| Đã ignore thì không thể lộ | Ignore không xóa lịch sử, không áp dụng cho mọi đường chia sẻ |
| Có realm export là tái tạo được tất cả | Export có phạm vi và có thể chứa dữ liệu nhạy cảm hoặc thiếu phần cần cho phục hồi |
| Xóa password khỏi JSON là đã sạch | Còn client secret, credential hash, provider config và nhiều trường lồng khác |
| Biến môi trường không bao giờ bị đọc | Quyền quản trị host/container có thể cho phép xem chúng |
| Sửa JSON rồi restart luôn cập nhật realm | Import khởi tạo khác cơ chế migration/đồng bộ cấu hình hiện hữu |
| Cùng tag nghĩa là mọi lần đều cùng image | Cần hiểu tính bất biến của tag và dùng digest khi yêu cầu chặt hơn |
| Tái tạo phải dùng cùng mật khẩu | Có thể giữ cùng cấu trúc với bí mật mới theo mỗi lượt |

Một bộ lab tốt cho phép người khác dựng lại cùng hành vi từ các đầu vào rõ ràng, trong khi giá trị bí mật được cấp riêng và dữ liệu trạng thái có vòng đời được mô tả. Với Keycloak, sự phân tách này giúp học realm, client, đăng nhập và quản trị phiên mà không biến file thực hành thành nơi lưu thông tin xác thực.