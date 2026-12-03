# Không dùng credential mặc định

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện **credential mặc định** trong ứng dụng, thiết bị, container, cơ sở dữ liệu, pipeline CI/CD và dịch vụ cloud; giải thích vì sao chúng tạo ra lỗ hổng ngay cả khi hệ thống chưa bị khai thác.
2. Phân biệt credential chung của nhà cung cấp, credential mẫu, credential sinh riêng cho từng bản cài đặt và danh tính dịch vụ cấp phát động.
3. Thiết kế quy trình **cấp phát ban đầu (bootstrap)**, lưu trữ, sử dụng, xoay vòng và thu hồi credential theo nguyên tắc mặc định an toàn và đặc quyền tối thiểu.
4. Áp dụng nguyên tắc **không có credential hợp lệ thì từ chối khởi động hoặc từ chối thao tác cần xác thực**, thay vì tự quay về mật khẩu dự phòng.
5. Đưa ra tiêu chí kiểm thử và bằng chứng review kiến trúc trước khi triển khai.

## 1. Credential mặc định là gì và nguy hiểm ở đâu?

**Credential** là thông tin hoặc vật liệu xác thực dùng để chứng minh danh tính hay quyền truy cập: mật khẩu, API key, access token, private key, SSH key, chứng chỉ kết hợp với khóa riêng, hoặc bí mật kết nối giữa các dịch vụ.

**Credential mặc định** là credential được cung cấp sẵn hoặc được dùng làm giá trị dự phòng trước khi người triển khai cấp phát một credential thích hợp. Rủi ro lớn nhất phát sinh khi **nhiều bản cài đặt dùng chung một bí mật đã biết, dễ đoán hoặc có thể tìm được trong tài liệu, mã nguồn, image hay ví dụ cấu hình**.

Ví dụ:

- Tài khoản quản trị có mật khẩu mẫu chung cho mọi bản cài đặt.
- Ứng dụng tự sử dụng chuỗi `changeme` nếu biến môi trường `DB_PASSWORD` chưa được khai báo.
- API key demo được đóng gói trong image và vô tình chấp nhận ở production.
- Thiết bị hoặc appliance dùng một khóa SSH riêng được sao chép vào mọi thiết bị.
- Hệ thống staging và production cùng dùng một service token được tạo từ bản cấu hình mẫu.
- Tài khoản hoặc token khởi tạo còn hiệu lực sau khi quy trình cài đặt hoàn tất.

**Một tên tài khoản như `admin` tự nó không phải bí mật.** Vấn đề cốt lõi là cơ chế xác thực, quyền hạn và bí mật đi kèm: có thể đoán, được chia sẻ, bị lộ, tồn tại không cần thiết hay không được thay thế. Đổi tên người dùng không đủ nếu mật khẩu vẫn giống nhau trên mọi hệ thống.

### Phân biệt các trường hợp thường bị gộp chung

| Loại | Ví dụ | Đánh giá |
|---|---|---|
| Bí mật mặc định dùng chung | Cùng một mật khẩu quản trị trong mọi bản cài | **Không chấp nhận** cho môi trường thực; người biết bí mật ở một nơi có thể thử ở nhiều nơi. |
| Bí mật mẫu trong tài liệu | `YOUR_PASSWORD_HERE` hoặc `changeme` | Chỉ là ký hiệu hướng dẫn; hệ thống phải từ chối nếu bị sử dụng làm credential thực. |
| Bí mật sinh ngẫu nhiên riêng cho mỗi bản cài | Mỗi thiết bị có một mật khẩu ban đầu mạnh, khác nhau | Có thể phù hợp cho bootstrap nếu được bàn giao an toàn, giới hạn quyền và thay thế/thu hồi theo chính sách. |
| Credential tạm thời một lần | Token mời thiết lập tài khoản, có thời hạn và ràng buộc đối tượng | Hữu ích cho onboarding khi được sinh an toàn, giới hạn mục đích, hết hạn và không tái sử dụng. |
| Danh tính workload cấp phát động | Workload identity hoặc token ngắn hạn do hệ thống tin cậy cấp | Thường tốt hơn bí mật tĩnh dài hạn, nhưng vẫn cần quản lý quyền, xác thực nguồn cấp và vòng đời. |

Không nên đánh giá chỉ bằng độ dài mật khẩu. Một mật khẩu dài nhưng **giống nhau trên mọi môi trường**, có trong kho mã nguồn hoặc đã lộ vẫn là lựa chọn sai.

## 2. Một sự cố bắt đầu từ giá trị dự phòng

Giả sử nhóm phát triển ứng dụng đặt lịch dùng PostgreSQL. Để tiện chạy local, cấu hình ban đầu viết:

```python
# VÍ DỤ KHÔNG AN TOÀN — chỉ để phân tích
import os

db_user = os.getenv("DB_USER", "scheduler")
db_password = os.getenv("DB_PASSWORD", "changeme")
```

Khi triển khai production, pipeline quên truyền `DB_PASSWORD`. Ứng dụng vẫn khởi động và cố kết nối bằng mật khẩu mẫu. Nếu cơ sở dữ liệu cũng được tạo bằng bộ cài có giá trị tương ứng, hệ thống vô tình hoạt động với một credential dễ đoán. Lỗi không nằm ở người dùng đăng nhập, mà nằm ngay trong **quyết định kiến trúc về trạng thái khi thiếu cấu hình**.

Một kịch bản tấn công có thể diễn ra:

1. Kẻ tấn công xác định được một dịch vụ hoặc cổng quản trị có thể tiếp cận.
2. Họ kiểm tra thông tin mặc định công khai của phần mềm hoặc image đang chạy.
3. Nếu credential mẫu còn hiệu lực, họ có thể xác thực như một tài khoản hợp lệ.
4. Quyền rộng của tài khoản đó khiến một lỗi cấu hình ban đầu dẫn đến đọc dữ liệu, sửa cấu hình hoặc di chuyển sang thành phần khác.

Sơ đồ thể hiện mối quan hệ giữa các quyết định:

```mermaid
flowchart TD
    A["Triển khai bản cài mới"] --> B{"Credential đã được cấp phát hợp lệ?"}
    B -- "Không" --> C["Từ chối khởi động thành phần nhạy cảm"]
    B -- "Có" --> D{"Credential có phạm vi và danh tính phù hợp?"}
    D -- "Không" --> C
    D -- "Có" --> E["Kết nối đến dịch vụ đích"]
    E --> F["Kiểm tra quyền của hành động/tài nguyên"]
    F --> G["Thực hiện thao tác được phép"]
```

Quy tắc ở đây là **fail closed**: thiếu hoặc không lấy được credential cần thiết phải tạo ra lỗi có thể quan sát, không kích hoạt credential chung làm đường dự phòng. Từ chối khởi động một thành phần bắt buộc có thể làm giảm tính sẵn sàng tạm thời, nhưng tránh đưa hệ thống vào trạng thái chạy với danh tính không được quản lý.

## 3. Nhận diện nơi credential mặc định có thể tồn tại

Chỉ kiểm tra form đăng nhập là chưa đủ. Một hệ thống có thể sở hữu nhiều loại credential ở nhiều ranh giới tin cậy.

| Thành phần | Credential cần rà soát | Rủi ro điển hình |
|---|---|---|
| **Ứng dụng web và API** | Tài khoản quản trị, API key, secret ký phiên/JWT, tài khoản hỗ trợ | Bất kỳ người nào biết bí mật chung có thể giả mạo tài khoản hoặc phiên. |
| **Cơ sở dữ liệu / cache / message broker** | Mật khẩu tài khoản ứng dụng, tài khoản root/admin, token quản trị | Truy cập trực tiếp vào dữ liệu hoặc điều khiển hệ thống. |
| **Container / VM / appliance** | Mật khẩu mặc định, SSH private key, tài khoản image mẫu | Nhiều máy bị truy cập bằng cùng một bí mật. |
| **Cloud / IaC** | Access key, credential service account, secret trong biến Terraform hoặc manifest | Lộ credential qua Git, state, log và bản sao cấu hình. |
| **CI/CD** | Token triển khai, credential của runner, biến mẫu trong pipeline | Một token được tái sử dụng có thể ảnh hưởng nhiều môi trường hoặc dự án. |
| **Hệ thống bên thứ ba** | API key sandbox, mật khẩu quản trị của plugin hoặc dashboard | Key thử nghiệm bị chấp nhận nhầm hoặc vẫn còn quyền ở môi trường thực. |
| **Quy trình cài đặt và phục hồi** | Mã mời, mật khẩu bootstrap, recovery key | Bí mật dùng một lần trở thành cửa hậu tồn tại lâu dài. |

Các bề mặt phụ cần chú ý gồm bản image đã xuất bản, tệp cấu hình mẫu được copy sang production, snapshot của máy ảo, bản sao lưu, kho artifact, lịch sử commit và tập lệnh chạy khi khởi động.

### Ranh giới tin cậy cần ghi rõ

Trong một ứng dụng có trình duyệt → API → cơ sở dữ liệu, trình duyệt **không** phải nơi giữ bí mật của máy chủ. Mọi secret đưa vào JavaScript phía client, ứng dụng di động phát hành công khai hoặc giao diện HTML cần được coi là **có thể bị trích xuất**, dù tên biến là `CLIENT_SECRET`.

Tương tự, đi qua mạng nội bộ không khiến credential mặc định trở nên an toàn. Nếu một workload bị chiếm quyền, bí mật chung có thể cho phép truy cập sang các workload khác. Phân tách danh tính, bí mật và quyền của từng workload là cách giảm phạm vi thiệt hại.

## 4. Thiết kế cấp phát ban đầu (secure bootstrap)

Bài toán thực tế là: khi hệ thống chưa có tài khoản hoặc secret nào, làm thế nào để thiết lập an toàn mà không mở một mật khẩu chung?

Quy trình có thể gồm các giai đoạn:

```mermaid
stateDiagram-v2
    [*] --> ChuaCauHinh
    ChuaCauHinh --> ChoXacMinh: Bắt đầu cấp phát
    ChoXacMinh --> SanSang: Danh tính hợp lệ, secret duy nhất
    ChoXacMinh --> HetHan: Token khởi tạo hết hạn
    HetHan --> ChoXacMinh: Quy trình cấp phát lại được kiểm soát
    SanSang --> XoayVong: Đổi credential hoặc key
    XoayVong --> SanSang: Xác minh key mới và thu hồi key cũ
```

### 4.1. Xác minh người hoặc thành phần được phép bootstrap

Phương thức phù hợp tùy môi trường:

- **SaaS:** dùng luồng mời quản trị đầu tiên qua kênh đã xác minh, mã thiết lập chỉ dùng một lần và có thời hạn; yêu cầu chính sách xác thực phù hợp, chẳng hạn MFA cho tài khoản có quyền cao.
- **Thiết bị:** dùng mã thiết lập hoặc credential mạnh, **riêng cho từng thiết bị**, bàn giao qua kênh gắn với thiết bị; ràng buộc bước kích hoạt với người có quyền sở hữu. Tránh bí mật chung cho cả lô thiết bị.
- **Service-to-service:** ưu tiên workload identity, danh tính gắn với hạ tầng hoặc chứng chỉ/token ngắn hạn do hệ thống tin cậy cấp thay vì ghi sẵn API key trong image.
- **Hệ thống tự quản lý:** nhà vận hành cấp phát credential riêng từ công cụ quản lý bí mật trước khi khởi động; bước đầu tiên không có “tài khoản cứu hộ” dùng chung không thể thu hồi.

Không sử dụng câu hỏi bảo mật dễ đoán, mã mời không giới hạn thời gian hoặc đường kích hoạt public không được xác thực làm cách bỏ qua bước bootstrap.

### 4.2. Sinh credential duy nhất và đủ mạnh

Nếu bắt buộc phải sử dụng secret tĩnh, tạo bằng **bộ sinh số ngẫu nhiên an toàn mật mã (CSPRNG)** và phân biệt cho từng chủ thể hoặc bản cài. Ví dụ minh họa cách tạo giá trị ngẫu nhiên trong Python:

```python
import secrets

def create_service_secret() -> str:
    # 32 byte ngẫu nhiên từ nguồn phù hợp mật mã;
    # đây là ví dụ tạo secret, chưa bao gồm khâu lưu trữ.
    return secrets.token_urlsafe(32)

# Chuyển trực tiếp giá trị sang secret manager qua kênh an toàn.
# Không in secret ra log, không commit vào Git và không đóng gói vào image.
```

Độ dài, định dạng và chính sách của credential phải tương thích với bên xác thực. Với **mật khẩu do con người nhập**, nên sử dụng cơ chế thiết lập và xác thực theo chính sách mật khẩu của hệ thống; token ngẫu nhiên và mật khẩu người dùng có yêu cầu trải nghiệm, khôi phục và phòng chống đoán khác nhau.

Không viết secret được sinh vào stdout của pipeline, đường dẫn artifacts công khai hoặc lệnh shell xuất hiện trong lịch sử. Nếu cần bàn giao secret lần đầu, dùng một kênh bí mật được bảo vệ và hạn chế người xem.

### 4.3. Đóng luồng bootstrap sau khi hoàn tất

Sau khi danh tính chính thức đã được tạo:

1. Thu hồi hoặc làm hết hạn mã khởi tạo.
2. Không còn đăng ký endpoint `/setup` cho người dùng thông thường; nếu bắt buộc duy trì, nó phải kiểm tra trạng thái và quyền một cách độc lập.
3. Xác minh rằng tài khoản mẫu, token mời hoặc credential cũ không thể dùng lại.
4. Ghi sự kiện thiết lập và chủ thể thực hiện vào hệ thống audit phù hợp, **không ghi giá trị bí mật**.
5. Có quy trình khôi phục quyền quản trị riêng với xác minh danh tính và phê duyệt, không dùng lại mật khẩu khởi tạo chung.

Việc yêu cầu người dùng “đổi mật khẩu ngay lần đầu đăng nhập” chỉ là một lớp. Nếu mật khẩu chung vẫn cho phép đăng nhập trước khi đổi, nó có thể bị lợi dụng trong khoảng thời gian từ lúc cài đặt đến lần đăng nhập đầu tiên.

## 5. Cấu hình an toàn: không có secret thì không có phiên đăng nhập giả

Một lỗi phổ biến là coi việc thiếu secret như tình huống tiện ích cho nhà phát triển:

```python
# KHÔNG AN TOÀN: fallback cho phép production khởi động với secret mẫu
password = os.getenv("DATABASE_PASSWORD") or "example-password"
```

Một thiết kế tốt hơn là lấy bí mật từ nguồn được cấp phép, kiểm tra sự hiện diện và từ chối khởi động phần phụ thuộc khi không lấy được:

```python
from collections.abc import Callable


class MissingCredentialError(RuntimeError):
    pass


def require_database_password(
    read_secret: Callable[[str], str | None]
) -> str:
    # read_secret là adapter tới secret manager hoặc cơ chế cấp phát bảo vệ.
    password = read_secret("orders/database/app-password")
    if not password:
        # Thông báo lỗi không chứa giá trị secret.
        raise MissingCredentialError(
            "Database credential has not been provisioned"
        )
    return password
```

Đoạn code minh họa **một điều kiện bắt buộc** (secret tồn tại). Nó không tự chứng minh bí mật mạnh, duy nhất hay chưa bị lộ. Các thuộc tính đó phải được đảm bảo từ **quy trình cấp phát**, chính sách quản lý và cơ chế xác thực của dịch vụ đích. Không nên kiểm tra độ mạnh bằng cách chỉ so secret với một danh sách nhỏ các chuỗi phổ biến: những bí mật chia sẻ hoặc bị lộ vẫn có thể vượt qua kiểm tra đó.

### Mặc định an toàn khác nhau giữa các loại cấu hình

| Trường hợp | Hành vi đề xuất |
|---|---|
| Thiếu secret bắt buộc để kết nối CSDL production | Không khởi động thành phần phụ thuộc; phát cảnh báo vận hành, không lộ secret. |
| Không truy cập được hệ thống cấp phát credential | Không dùng secret mẫu thay thế; retry có giới hạn hoặc giữ thành phần ở trạng thái chưa sẵn sàng. |
| Không xác minh được token gọi API | Từ chối yêu cầu, không tự chuyển sang danh tính anonymous có quyền cao. |
| Chưa có quyền quản trị ban đầu | Chuyển sang quy trình bootstrap được xác minh, không mở tài khoản admin chung. |
| Credential có hạn hoặc bị thu hồi | Dừng sử dụng credential cũ, lấy credential mới theo quy trình; không quay lại khóa cũ vô thời hạn. |
| Môi trường phát triển cần dữ liệu thử nghiệm | Sinh credential riêng cho môi trường, bảo đảm không dùng được ở staging hoặc production. |

**Không ghi giá trị secret khi báo lỗi.** Thông tin vận hành cần đủ để biết *secret nào chưa được cấp phát* và *thành phần nào không sẵn sàng*, nhưng không làm lộ mật khẩu, token hoặc private key.

## 6. Lưu trữ và sử dụng credential theo ranh giới tin cậy

Sinh secret tốt rồi đặt nó vào Git hoặc image vẫn không an toàn. Cần xem xét đường đi của secret từ lúc được cấp phát đến khi bị thu hồi.

### 6.1. Nguồn cấp phát

Một kiến trúc thường dùng **secret manager** có phân quyền: workload xác thực bằng danh tính được hạ tầng cấp, chỉ đọc được các secret cần cho chức năng của mình. Có thể dùng certificate authority hoặc identity provider để cấp credential động nếu dịch vụ hỗ trợ.

Ví dụ với ứng dụng `orders-api`, quyền đọc `orders/prod/database-app` nên chỉ cấp cho danh tính workload production tương ứng. Worker xuất hóa đơn dùng danh tính khác và secret riêng. Không cho mọi ứng dụng quyền đọc toàn bộ kho bí mật.

### 6.2. Đưa secret vào workload

Ví dụ manifest Kubernetes dưới đây **tham chiếu** secret đã tồn tại, không ghi mật khẩu thật:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      serviceAccountName: orders-api
      containers:
        - name: api
          image: registry.example.org/orders-api:1.0.0
          env:
            - name: DATABASE_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: orders-database
                  key: app-password
                  optional: false
```

Ý nghĩa: nếu tham chiếu không tồn tại, container sẽ không được cấu hình bình thường với một giá trị mật khẩu dự phòng. Tuy nhiên:

- Kubernetes **Secret không mặc nhiên đồng nghĩa với mã hóa an toàn ở mọi nơi**; cần kiểm soát RBAC, mã hóa khi lưu nếu được hỗ trợ/cấu hình, quyền truy cập của node và phương án cung cấp secret.
- Environment variable có thể xuất hiện qua cơ chế chẩn đoán, crash dump hoặc quyền truy cập vào tiến trình. Với rủi ro cao, cân nhắc cơ chế mount file giới hạn quyền, secret provider hoặc credential động.
- Địa chỉ image trên chỉ là ký hiệu ví dụ; triển khai thật cần chính sách xác thực image và quản lý chuỗi cung ứng.
- Secret phải được tạo qua kênh bảo vệ phù hợp, **không** ghi chuỗi đã mã hóa Base64 vào Git rồi coi đó là mã hóa.

### 6.3. Mô hình quyền

Đặc quyền tối thiểu phải áp dụng **sau khi** việc xác thực thành công. Ví dụ, dù mật khẩu DB đã là duy nhất, dùng nó để kết nối bằng vai trò quản trị có thể khiến mọi lỗi ở API ảnh hưởng toàn bộ cơ sở dữ liệu.

| Danh tính | Quyền nên có | Quyền cần loại bỏ nếu không phục vụ nhiệm vụ |
|---|---|---|
| Order API | Đọc/ghi các bảng nghiệp vụ cần thiết và phạm vi tenant được phép | Quyền superuser, tạo role, đọc mọi database |
| Report worker | Đọc tập dữ liệu được ủy quyền; ghi vào đúng kho báo cáo | Quản lý IAM, thay cấu hình cloud, xóa mọi bucket |
| Pipeline triển khai | Chỉ triển khai phiên bản của dịch vụ và môi trường đã định | Đọc toàn bộ secret của mọi dự án; quyền quản trị toàn tổ chức |
| Người vận hành | Quyền quản trị theo vai trò, có xác thực mạnh và audit | Tài khoản dùng chung không gắn với cá nhân |

Credential duy nhất làm giảm khả năng xâm nhập hàng loạt; **giới hạn quyền** làm giảm tác động khi credential đó vẫn bị lộ.

## 7. Quản lý vòng đời: không chỉ đổi mật khẩu lần đầu

Không có credential mặc định là yêu cầu xuyên suốt quá trình vận hành.

### 7.1. Kiểm kê

Với mỗi credential, lưu thông tin *không nhạy cảm*: danh tính chủ sở hữu, thành phần sử dụng, mục đích, phạm vi quyền, môi trường, nguồn cấp, cách thay thế, chính sách hết hạn/thu hồi và liên hệ vận hành. **Không lưu giá trị bí mật vào bảng kiểm kê.**

### 7.2. Xoay vòng (rotation)

Với credential có thể cần thay khi thay đổi nhân sự, nghi ngờ bị lộ hoặc theo chính sách, một quy trình an toàn gồm:

1. Cấp credential mới, độc lập với credential cũ, với quyền tương đương hoặc hẹp hơn.
2. Cập nhật tham chiếu tại workload và kiểm tra kết nối bằng credential mới.
3. Chuyển các instance, tác vụ nền và pipeline sang credential mới theo kế hoạch.
4. Thu hồi credential cũ khi mọi thành phần đã chuyển; nếu bị lộ, ưu tiên thu hồi sớm, cân nhắc gián đoạn có kiểm soát.
5. Xác minh credential cũ không còn hợp lệ và ghi lại kết quả mà không lộ giá trị.

Một số hệ thống hỗ trợ giai đoạn hai credential cùng có hiệu lực để tránh gián đoạn, một số không. **Không giả định** luôn có thể xoay vòng không downtime; quyết định cần theo đặc tính dịch vụ và rủi ro. Với token động ngắn hạn, luồng cấp mới/thu hồi có thể do nền tảng quản lý thay cho quy trình mật khẩu thủ công.

### 7.3. Thu hồi và phục hồi

Khi xóa một workload, kết thúc tích hợp hoặc thu hồi quyền nhân sự, cần vô hiệu hóa credential tương ứng. Khôi phục từ backup cũ không được tự làm sống lại credential đã bị thu hồi. Khóa khôi phục và quyền “break glass” cần có chủ sở hữu, kênh cất giữ, phê duyệt và audit riêng; tránh biến chúng thành mật khẩu mặc định mới.

### 7.4. Phát hiện lạm dụng

Theo dõi đăng nhập bất thường, lỗi xác thực liên tiếp, credential sử dụng ngoài môi trường hoặc vị trí dự kiến, thay đổi quyền, truy cập secret manager trái phép. Hạn chế dò đoán bằng biện pháp phù hợp như rate limit, MFA, kiểm soát mạng và khóa/tạm khóa theo chính sách, nhưng lưu ý việc dò quét credential mặc định là vấn đề **phòng ngừa ngay từ cấu hình**, không chỉ trông chờ giám sát.

## 8. So sánh các phương án xác thực giữa các dịch vụ

Giả sử `orders-api` cần truy cập `billing-api`. Có ba phương án:

| Phương án | Đặc điểm | Đánh đổi / rủi ro |
|---|---|---|
| **Một API key dùng chung cho cả hệ thống** | Dễ cấu hình lúc đầu | Bất kỳ dịch vụ nào bị lộ key có thể ảnh hưởng diện rộng; khó quy trách nhiệm và thu hồi chọn lọc. |
| **API key riêng cho từng workload, lưu trong secret manager** | Có thể giới hạn và thu hồi theo danh tính; thay đổi từng dịch vụ | Cần quản lý cấp phát, phân phối và rotation. |
| **Workload identity + token ngắn hạn hoặc mTLS** | Giảm nhu cầu quản lý secret tĩnh lâu dài; danh tính gắn với workload | Cần hạ tầng tin cậy, xác minh issuer/audience, quản lý chứng chỉ/token và chính sách cấp quyền. |

Phương án nào cũng phải xác định:

- **Ai cấp danh tính?** Có thể tin tưởng nguồn cấp đó vì sao?
- **Bên nhận xác minh điều gì?** Chữ ký, issuer, audience, thời hạn, danh tính kết nối và trạng thái thu hồi nếu phù hợp.
- **Phạm vi quyền là gì?** Dịch vụ được gọi hành động nào và với dữ liệu nào?
- **Khi cấp phát hoặc xác minh thất bại thì sao?** Từ chối thao tác nhạy cảm và ghi lỗi vận hành phù hợp.

Đối với hệ thống nhiều tenant, credential của dịch vụ **không tự mang quyền truy cập mọi tenant**. Dịch vụ vẫn phải kiểm tra người dùng hoặc tác vụ có quyền trên tenant và tài nguyên cụ thể.

## 9. Thiết kế để không tái xuất hiện credential mặc định

Một bản phát hành hôm nay an toàn vẫn có thể bị lỗi khi thêm module, sao chép cấu hình, đổi image hoặc khôi phục backup. Vì vậy cần đưa yêu cầu vào **quy trình thay đổi và triển khai**, không để thành một lần sửa thủ công.

### 9.1. Trước khi build

- Rà soát image, dependency và cấu hình mẫu; loại tài khoản demo và secret thử nghiệm khỏi artifact được phát hành.
- Cấm secret thật trong mã nguồn và mẫu IaC; dùng cơ chế quét secret trong repository và pipeline, kết hợp review vì công cụ quét có thể bỏ sót.
- Đảm bảo chương trình không có `password = config or SAMPLE_PASSWORD` hoặc đường đăng nhập đặc quyền dự phòng.
- Mô tả cách cấp phát ban đầu và kênh phục hồi trước khi hệ thống chạy lần đầu.

### 9.2. Trước khi đưa lên production

- Cấp danh tính riêng cho production, độc lập với local, test và staging.
- Xác minh credential thực sự được cấp từ nguồn tin cậy, chính sách quyền khớp mục đích và đường truy cập bí mật được giới hạn.
- Thử triển khai trong môi trường tương đương production **khi không cung cấp secret**; hệ thống phải thất bại an toàn, không dùng mẫu.
- Kiểm tra tài khoản demo, endpoint setup, key thử nghiệm và thông tin đăng nhập cũ đã bị vô hiệu hóa.
- Kiểm tra bí mật không xuất hiện trong container image, tệp cấu hình công khai, log, trace, metrics, thông báo lỗi và artifact pipeline.

### 9.3. Sau khi triển khai

- Có giám sát việc cấp phát, xoay vòng và sử dụng credential theo danh tính workload.
- Phát hiện tài khoản chung không còn chủ sở hữu, quyền mở rộng ngoài yêu cầu và secret tồn tại quá vòng đời.
- Định kỳ xác minh cơ chế bootstrap đã đóng, credential cũ bị thu hồi và backup phục hồi không tạo ra quyền không còn hợp lệ.
- Khi nghi ngờ secret bị lộ, thực hiện thu hồi/xoay vòng và điều tra phạm vi ảnh hưởng, kể cả bản sao trong pipeline và hệ thống quan sát.

## 10. Kịch bản thực hành: bộ cài ứng dụng bán hàng

Một nhóm chuẩn bị phát hành một ứng dụng bán hàng có các đặc điểm:

1. Bộ cài cung cấp tài khoản quản trị cùng một mật khẩu cho mọi khách hàng.
2. Backend dùng `DATABASE_PASSWORD`; khi biến này trống, nó dùng một mật khẩu mẫu.
3. Worker và API cùng dùng một API key có quyền đọc mọi secret.
4. Pipeline CI/CD sao chép cùng tập biến cấu hình từ staging sang production.
5. Endpoint `/setup/admin` có thể gọi lại sau khi hệ thống đã có quản trị viên.
6. Người vận hành có thể đổi mật khẩu bằng cách sửa file cấu hình và restart dịch vụ.

### Yêu cầu thiết kế lại

Hãy đề xuất thay đổi bảo đảm không có credential chung còn hiệu lực sau triển khai. Mỗi thay đổi phải nêu **ranh giới tin cậy**, **hành vi khi lỗi** và **bằng chứng kiểm tra**.

### Gợi ý lời giải

| Vấn đề | Quyết định kiến trúc | Bằng chứng chấp nhận |
|---|---|---|
| Mật khẩu admin chung | Bỏ mật khẩu mẫu. Khởi tạo quản trị viên bằng lời mời xác minh hoặc credential ngẫu nhiên riêng cho bản cài; áp dụng MFA theo mức rủi ro. | Hai bản cài không chia sẻ bí mật; credential mẫu không đăng nhập được. |
| DB password fallback | Secret bắt buộc cấp phát trước; thiếu secret thì app không ready và không kết nối bằng mật khẩu mẫu. | Test xóa secret đầu vào; startup thất bại có kiểm soát, log không lộ giá trị. |
| Key chung quyền rộng | Tách danh tính worker và API; cấp quyền đúng secret hoặc API cần dùng, ưu tiên credential ngắn hạn. | Worker không đọc được secret của API hoặc môi trường khác. |
| Dùng lại cấu hình staging | Phân vùng secret store và quyền theo môi trường; mỗi môi trường cấp credential riêng. | Credential staging thất bại khi xác thực ở production. |
| Endpoint setup tồn tại | Chỉ cho phép bootstrap có xác minh, một lần/hết hạn; đóng hoặc từ chối luồng khi hoàn tất. | Sau khi tạo admin, token bootstrap cũ bị vô hiệu hóa. |
| Sửa file bằng tay | Dùng kênh cấp phát và rotation có kiểm soát, cập nhật các instance có chủ đích và thu hồi bản cũ. | Audit thay đổi, xác minh key mới hoạt động và key cũ bị từ chối. |

Tình huống trên cho thấy **có mật khẩu riêng ở lớp ứng dụng vẫn chưa đủ** nếu API và worker chia sẻ credential đặc quyền hoặc pipeline vô tình tái sử dụng bí mật giữa các môi trường.

## 11. Ma trận kiểm thử quan trọng

| Ca kiểm thử | Thực hiện | Kết quả kỳ vọng |
|---|---|---|
| Thiếu credential bắt buộc | Bỏ tham chiếu secret khỏi cấu hình chạy thử. | Thành phần phụ thuộc không khởi động hoặc không ready; không có fallback. |
| Dùng credential mẫu | Thử các giá trị ví dụ được dùng trong tài liệu/bộ cài, trên môi trường kiểm thử được phép. | Không thể xác thực; không có đường đăng nhập mẫu còn hiệu lực. |
| Credential giữa hai bản cài | Cấp phát hai instance độc lập và đối chiếu bí mật qua kênh kiểm thử bảo vệ. | Hai instance không dùng cùng một credential tĩnh. |
| Credential sai môi trường | Dùng danh tính staging truy cập tài nguyên production trong kiểm thử được ủy quyền. | Bị từ chối do khác ranh giới quyền hoặc nguồn tin cậy. |
| Sau bootstrap | Dùng lại mã khởi tạo hoặc truy cập endpoint setup. | Không còn quyền tạo quản trị viên lần hai. |
| Xoay vòng | Cấp credential mới, chuyển workload, thu hồi credential cũ. | Credential mới hoạt động theo quyền; cũ không còn hợp lệ. |
| Sai cấu hình hệ thống secret | Tạm mô phỏng sự cố secret manager ở môi trường test. | Không chuyển sang key mẫu, có lỗi và tín hiệu vận hành rõ. |
| Lộ qua log/artifact | Kiểm tra đầu ra build, log, trace, image, manifest và thông báo lỗi. | Không có giá trị credential hoặc private key xuất hiện. |
| Quyền vượt phạm vi | Dùng danh tính worker thử truy cập secret hoặc tài nguyên ngoài phạm vi. | Hành động bị từ chối. |
| Khôi phục từ backup | Phục hồi bản sao đã được tạo trước khi credential cũ bị thu hồi. | Credential đã thu hồi không tự có hiệu lực trở lại. |

Các ca kiểm thử phải dùng môi trường và tài khoản được cấp quyền để thực hiện; mục tiêu là xác minh quyết định thiết kế, không dò credential của hệ thống không thuộc phạm vi kiểm thử.

## 12. Checklist review kiến trúc

Trước khi phê duyệt thiết kế hoặc phát hành, xác nhận:

- [ ] Không có mật khẩu, API key, token hay SSH private key **chung cho mọi bản cài** được chấp nhận ở môi trường thực.
- [ ] Các credential ví dụ không xuất hiện trong cấu hình runtime hoặc dùng làm fallback khi thiếu giá trị.
- [ ] Mỗi bản cài, môi trường và workload có danh tính và phạm vi quyền riêng theo nhu cầu.
- [ ] Có quy trình bootstrap an toàn cho tài khoản/quyền ban đầu, xác minh người khởi tạo và vô hiệu hóa credential một lần.
- [ ] Thiếu, hết hạn hoặc không lấy được secret dẫn đến hành vi từ chối an toàn và lỗi có thể vận hành; không có đường nâng quyền ngầm.
- [ ] Credential được sinh từ nguồn ngẫu nhiên phù hợp hoặc cấp qua identity provider/secret manager tin cậy.
- [ ] Bí mật không được commit vào repository, nhúng vào image, đưa sang client hoặc ghi vào log và artifact build.
- [ ] Người dùng và service account chỉ có quyền cần thiết; tài khoản demo, admin chung và quyền không có chủ sở hữu đã bị loại bỏ.
- [ ] Có khả năng thu hồi/rotation khi credential bị lộ, hết vòng đời hoặc thay đổi phạm vi quyền.
- [ ] Các cơ chế recovery, backup, onboarding và rollout mới không làm sống lại credential đã vô hiệu hóa.
- [ ] Có test cho trường hợp thiếu secret, credential mẫu, chéo môi trường, sau bootstrap, thu hồi và giới hạn quyền.
- [ ] Có bằng chứng trạng thái runtime và chủ sở hữu chịu trách nhiệm duy trì kiểm soát này sau release.

**Ghi nhớ:** “Không dùng credential mặc định” là một quyết định về **vòng đời danh tính và thiết kế quyền truy cập**, không chỉ là thao tác đổi một mật khẩu. Một hệ thống an toàn phải cấp credential **riêng, có phạm vi, có thời hạn hoặc cơ chế thu hồi**, bảo vệ chúng trong suốt quá trình sử dụng, và từ chối hoạt động nhạy cảm khi chưa có bằng chứng xác thực hợp lệ. Đó là cách kết hợp mặc định an toàn, đặc quyền tối thiểu, phòng vệ chiều sâu và xử lý lỗi an toàn ngay từ kiến trúc.
