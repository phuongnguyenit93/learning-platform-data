# Tắt chức năng không cần thiết

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao chức năng, dịch vụ, cổng mạng hoặc quyền không cần dùng vẫn tạo ra rủi ro dù chưa có người dùng hợp lệ nào sử dụng.
- Phân biệt **tắt chức năng**, **hạn chế truy cập**, **ẩn giao diện** và **gỡ bỏ thành phần** khi thiết kế mặc định an toàn (*secure defaults*).
- Xác định những khả năng nên tắt theo mặc định ở ứng dụng, API, container, hệ điều hành, mạng, cơ sở dữ liệu và tài nguyên đám mây.
- Thiết kế cơ chế bật chức năng theo chủ đích, có phạm vi, có người chịu trách nhiệm và có cách xác minh.
- Kiểm tra được cấu hình sau triển khai và phản ứng an toàn khi cấu hình thiếu, sai hoặc bị thay đổi ngoài ý muốn.

## 1. Tại sao một chức năng “không ai dùng” vẫn là rủi ro?

Một hệ thống có thể bị tấn công qua mọi điểm mà nó **tiếp nhận yêu cầu, xử lý dữ liệu hoặc được cấp quyền**, kể cả các điểm không nằm trong quy trình nghiệp vụ chính. Ví dụ:

- API thử nghiệm vẫn được triển khai và có thể gọi trực tiếp dù không xuất hiện trên giao diện.
- Trang chẩn đoán nội bộ trả trạng thái biến môi trường hoặc thông tin kết nối khi một người gửi đúng URL.
- Tài khoản mẫu, plugin mặc định hoặc dịch vụ điều khiển từ xa vẫn hoạt động dù đội vận hành không sử dụng.
- Cơ sở dữ liệu lắng nghe trên giao diện mạng công khai, trong khi ứng dụng chỉ kết nối qua mạng riêng.
- Một worker được cấp khả năng gửi lưu lượng ra mọi địa chỉ Internet dù chỉ cần gọi một dịch vụ nội bộ.

Tất cả những khả năng này góp phần tạo thành **bề mặt tấn công** (*attack surface*): tập hợp các điểm mà kẻ tấn công có thể tương tác, khai thác sai cấu hình hoặc lạm dụng quyền.

Nguyên tắc ở đây là: **không cần thì không bật; chưa có lý do và điều kiện bảo vệ rõ ràng thì không mở**. Khi một chức năng thực sự cần được dùng, nhóm thiết kế mới cho phép nó hoạt động trong phạm vi tối thiểu.

Điều này kết nối trực tiếp với các nguyên tắc thiết kế an toàn:

| Nguyên tắc | Liên hệ với việc tắt chức năng không cần thiết |
|---|---|
| **Mặc định an toàn** | Trạng thái ban đầu là tắt hoặc từ chối cho đến khi có cấu hình được duyệt. |
| **Giảm bề mặt tấn công** | Bỏ bớt endpoint, listener, giao thức, quyền và thành phần có thể bị khai thác. |
| **Đặc quyền tối thiểu** | Thành phần chỉ được thực hiện các thao tác và kết nối cần cho nhiệm vụ của nó. |
| **Phòng vệ chiều sâu** | Chức năng đã tắt vẫn được hỗ trợ bằng kiểm soát mạng, danh tính và phân quyền để hạn chế lỗi cấu hình đơn lẻ. |
| **Xử lý lỗi an toàn** | Thiếu cờ bật, cấu hình không hợp lệ hoặc hệ thống cấu hình lỗi không làm chức năng nhạy cảm tự mở. |

**Giảm bề mặt tấn công không đồng nghĩa với tắt bừa mọi thứ.** Chức năng xác thực, cơ chế ghi nhận sự kiện bảo mật, kiểm tra sức khỏe dịch vụ hay cập nhật bản vá có thể là yêu cầu vận hành quan trọng. Quyết định đúng phải dựa trên nhu cầu thực tế, rủi ro và tác động khi tắt.

## 2. Phân biệt bốn cách xử lý một chức năng

Cùng một chức năng có nhiều cách giới hạn, nhưng mức bảo vệ khác nhau.

| Cách xử lý | Điều gì thay đổi? | Ví dụ | Giới hạn cần nhớ |
|---|---|---|---|
| **Ẩn giao diện** | Bỏ nút hoặc liên kết trên UI. | Không hiển thị nút “Xuất tất cả dữ liệu”. | API phía sau có thể vẫn gọi được; đây không phải cơ chế bảo mật. |
| **Hạn chế truy cập** | Chức năng tồn tại nhưng yêu cầu mạng, định danh hoặc quyền phù hợp. | Endpoint quản trị chỉ nhận người vận hành được ủy quyền. | Vẫn còn mã xử lý và điểm vào cần duy trì, kiểm thử. |
| **Tắt chức năng** | Thành phần không được khởi tạo, endpoint không được đăng ký hoặc dịch vụ không lắng nghe. | Chỉ đăng ký đường chẩn đoán trong môi trường phát triển đã cho phép. | Cần kiểm tra trạng thái thực tế ở runtime, tránh cờ cấu hình không tác dụng. |
| **Gỡ bỏ thành phần** | Không đóng gói hoặc không cài đặt mã, plugin, dịch vụ không còn cần nữa. | Không đưa công cụ demo/debug hoặc daemon thừa vào image production. | Cần xem phụ thuộc và khả năng phục hồi trước khi loại bỏ. |

**Ưu tiên gỡ bỏ** thứ không có lý do tồn tại trong hệ thống. Nếu khả năng đó cần cho một số môi trường, hãy tắt theo mặc định và bật rõ ràng tại đúng môi trường. Nếu cần chạy trong production, phải giới hạn truy cập, quyền và phạm vi hoạt động của nó.

Ví dụ, bỏ nút “Admin” khỏi giao diện không ngăn được yêu cầu HTTP trực tiếp đến đường quản trị. Muốn thật sự vô hiệu hóa, server phải không đăng ký đường đó hoặc từ chối nhất quán; đồng thời các tuyến được phép chạy vẫn phải thực thi xác thực và phân quyền.

## 3. Lập danh mục chức năng trước khi quyết định tắt

Không thể tắt có hệ thống những thứ chưa được nhận diện. Khi review kiến trúc, hãy liệt kê cả chức năng nghiệp vụ lẫn năng lực đi kèm nền tảng.

| Lớp | Những điểm cần kiểm kê | Ví dụ thường có thể tắt hoặc giới hạn |
|---|---|---|
| **Giao diện và API** | Route, HTTP method, endpoint thử nghiệm, tài liệu API, upload, export, webhook. | API demo; đường debug; chức năng export chưa phát hành; method không phục vụ nghiệp vụ. |
| **Tiến trình ứng dụng** | Plugin, module tùy chọn, tác vụ nền, bộ lập lịch, profiler, chế độ phát triển. | Debugger, profiler, console tương tác, job bảo trì không dùng. |
| **Container và máy chủ** | Gói cài sẵn, daemon, shell hoặc công cụ quản trị thừa, listener, tài khoản. | Daemon mẫu, cổng phụ, tài khoản mặc định, dịch vụ truy cập từ xa không cần. |
| **Mạng** | Public ingress, cổng nghe, egress, kết nối giữa các workload. | Không mở CSDL ra Internet; chặn đường ra mạng không phục vụ nghiệp vụ. |
| **Cơ sở dữ liệu** | Tài khoản, extension, chức năng quản trị, quyền đặc biệt, kết nối trực tiếp. | Xóa tài khoản demo; không cấp quyền tạo extension cho tài khoản ứng dụng. |
| **Dịch vụ đám mây** | Truy cập công khai, API quản trị, service account, khả năng chia sẻ, tích hợp. | Bucket không public; tắt tính năng chia sẻ ngoài tổ chức nếu không có nhu cầu. |
| **Chuỗi cung ứng** | Thư viện, image base, build tool, plugin, công cụ thử nghiệm. | Không đưa dependency và tool chỉ dùng trong phát triển vào artifact production. |

Đối với từng mục, ghi tối thiểu:

1. **Mục đích và chủ sở hữu:** ai cần khả năng này, cho tác vụ gì?
2. **Môi trường áp dụng:** local, test, staging hay production?
3. **Điểm tiếp cận:** từ Internet, mạng nội bộ, trình duyệt, hàng đợi hay tài khoản hệ thống?
4. **Quyền và dữ liệu:** nó có thể đọc, sửa hoặc gửi gì?
5. **Mặc định đề xuất:** gỡ bỏ, tắt, bật có điều kiện, hay bắt buộc bật?
6. **Điều kiện kiểm chứng:** quan sát nào chứng minh trạng thái đã chọn?

Danh mục phải bao gồm cả **đường phụ** như tác vụ chạy theo lịch, endpoint sức khỏe, webhook, phiên quản trị, kho tệp, tính năng xuất dữ liệu và chức năng chỉ bật theo cờ (*feature flag*).

## 4. Thiết kế trạng thái mặc định bằng chính sách cho phép rõ ràng

Hãy xét một dịch vụ đơn hàng có các chức năng sau:

- `GET /orders/{id}`: cần thiết trong production, yêu cầu xác thực và phân quyền.
- `POST /orders`: cần thiết trong production, yêu cầu xác thực và phân quyền.
- `/dev/diagnostics`: chỉ phục vụ chẩn đoán trong môi trường phát triển được bảo vệ.
- `/admin/export-all`: chức năng quản trị chưa được phê duyệt đưa vào production.
- Giao diện profiler và cổng debug: chỉ cần trong phiên phát triển có kiểm soát.

Trạng thái kỳ vọng:

```mermaid
flowchart TD
    D["Khởi động dịch vụ"] --> C["Đọc cấu hình từ nguồn tin cậy"]
    C --> B["Năng lực nghiệp vụ bắt buộc"]
    C --> F{"Tính năng tùy chọn được cho phép rõ ràng?"}
    B --> P["Khởi tạo theo quyền và cấu hình tối thiểu"]
    F -->|"Không / thiếu / không hợp lệ"| X["Không đăng ký chức năng"]
    F -->|"Có"| E{"Đúng môi trường và đã có kiểm soát?"}
    E -->|"Không"| X
    E -->|"Có"| R["Chỉ bật trong phạm vi đã duyệt"]
    P --> V["Xác minh trạng thái runtime"]
    R --> V
    X --> V
```

Mặc định an toàn cần thể hiện ở **mã ứng dụng, cấu hình triển khai và quyền hạ tầng**, không chỉ nằm trong tài liệu hướng dẫn. Trạng thái “không khai báo” phải có ý nghĩa rõ ràng; với tính năng nhạy cảm, mặc định nên là **không bật**.

### Tách điều kiện bật khỏi điều kiện được truy cập

Hai câu hỏi độc lập:

1. **Chức năng có được khởi tạo trong môi trường này không?** Đây là quyết định *enablement*.
2. **Người hoặc dịch vụ đang gọi có quyền thực hiện hành động cụ thể không?** Đây là quyết định *authorization*.

Ngay cả khi tính năng export được bật, không có nghĩa mọi người dùng đều được export. Cờ tính năng không thay thế xác thực, phân quyền hoặc kiểm soát phạm vi dữ liệu.

## 5. Ví dụ triển khai: endpoint chẩn đoán chỉ bật có chủ đích

Ví dụ với FastAPI sử dụng cấu hình truyền vào lúc tạo ứng dụng. Mục tiêu là để endpoint chẩn đoán và giao diện tài liệu API chỉ xuất hiện trong môi trường phát triển khi điều kiện cụ thể thỏa mãn.

```python
from typing import Mapping
from fastapi import FastAPI


def flag_enabled(config: Mapping[str, str], name: str) -> bool:
    # Thiếu giá trị hoặc giá trị lạ đều được hiểu là tắt.
    return config.get(name, "").strip().lower() == "true"


def create_app(config: Mapping[str, str]) -> FastAPI:
    # Chỉ chuỗi "development" mới được hưởng chế độ phát triển.
    is_dev = config.get("APP_ENV", "").strip().lower() == "development"

    app = FastAPI(
        debug=False,
        docs_url="/docs" if is_dev else None,
        redoc_url="/redoc" if is_dev else None,
        openapi_url="/openapi.json" if is_dev else None,
    )

    @app.get("/health/live")
    def live():
        return {"status": "ok"}

    if is_dev and flag_enabled(config, "ENABLE_DEV_DIAGNOSTICS"):
        @app.get("/dev/diagnostics")
        def diagnostics():
            # Chỉ trả thông tin vô hại; không trả secret hay dữ liệu người dùng.
            return {"diagnostics": "enabled"}

    return app
```

Những điểm cần chú ý:

- **Không có cờ** `ENABLE_DEV_DIAGNOSTICS` thì route không được đăng ký; gõ URL vẫn không gọi được nó.
- **Có cờ** nhưng `APP_ENV=production` hoặc `APP_ENV` không hợp lệ thì route vẫn không xuất hiện.
- Chỉ giá trị `true` được chấp nhận là bật. Giá trị như `yes`, `1` hoặc lỗi chính tả không vô tình biến thành trạng thái bật.
- `debug=False` là cấu hình riêng: tắt endpoint tùy chọn **không tự tắt** chế độ debug của framework.
- Ví dụ chỉ minh họa cách quản lý trạng thái bật/tắt. Nếu endpoint chẩn đoán trong môi trường phát triển có thể truy cập qua mạng, nó vẫn cần giới hạn mạng, xác thực/phân quyền phù hợp và tuyệt đối không xuất dữ liệu nhạy cảm.

Việc tắt tài liệu OpenAPI trên production trong ví dụ là **lựa chọn vận hành cho một hệ thống cụ thể**, không phải quy tắc bắt buộc cho mọi API. Tài liệu API có thể được công bố có chủ đích khi phục vụ sản phẩm; khi đó cần rà soát dữ liệu công bố và quyền truy cập.

### Ma trận hành vi cần kiểm thử

| `APP_ENV` | `ENABLE_DEV_DIAGNOSTICS` | Kỳ vọng với `/dev/diagnostics` |
|---|---|---|
| Không khai báo | Không khai báo | Không tồn tại (404) |
| `production` | `true` | Không tồn tại (404) |
| `prod` (sai giá trị chuẩn) | `true` | Không tồn tại (404) |
| `development` | Không khai báo | Không tồn tại (404) |
| `development` | `TRUE` | Có đăng ký, nhưng chỉ dùng trong môi trường được bảo vệ |
| `development` | `invalid` | Không tồn tại (404) |

Trong sản phẩm thực tế, nên đưa các trường hợp này vào kiểm thử tự động tại bước build hoặc trước triển khai. Cần xác minh thêm rằng *artifact* production không chứa các công cụ phát triển không cần thiết.

## 6. Tắt chức năng ở lớp hạ tầng và hệ thống

Ứng dụng không đăng ký endpoint chỉ là một lớp. Một kiến trúc an toàn còn yêu cầu những cổng, quyền và khả năng vận hành ngoài ứng dụng được tối giản.

### 6.1. Cổng và listener

Một dịch vụ chỉ dùng HTTP trên cổng nội bộ sau reverse proxy không cần mở thêm console quản trị, cổng debug hoặc cổng CSDL ra Internet.

Một chiến lược hợp lý gồm:

1. Khai báo danh sách **cổng được phép lắng nghe** theo từng môi trường và dịch vụ.
2. Chỉ đưa vào load balancer hoặc ingress những endpoint thực sự cần xuất hiện.
3. Chặn kết nối không có lý do bằng firewall, security group hoặc network policy.
4. Kiểm tra cổng thực sự đang lắng nghe và thử kết nối từ các vị trí mạng có mức tin cậy khác nhau.

**Không mở cổng công khai** không có nghĩa tiến trình đã ngừng lắng nghe ở localhost hoặc mạng nội bộ. Nếu không cần tiến trình, nên tắt luôn dịch vụ; nếu cần, phải quy định rõ phạm vi mạng có thể truy cập.

### 6.2. Ví dụ mặc định chặn lưu lượng cho workload Kubernetes

Mẫu NetworkPolicy dưới đây chọn mọi Pod trong namespace chứa policy và yêu cầu mặc định chặn cả ingress lẫn egress:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: production
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

Đây là **điểm xuất phát**, không phải cấu hình triển khai đủ dùng. Cần khai báo các policy cho phép riêng đối với kết nối nghiệp vụ bắt buộc, chẳng hạn luồng từ ingress đến API, API đến CSDL, DNS hoặc dịch vụ giám sát. NetworkPolicy chỉ thực thi đúng khi giải pháp mạng (CNI) của cụm hỗ trợ tính năng này; phải kiểm tra thực tế sau triển khai.

NetworkPolicy không tắt mã xử lý và không thay thế phân quyền trong ứng dụng. Nó giảm những đường kết nối có thể được khai thác khi một thành phần bị chiếm quyền.

### 6.3. Container, hệ điều hành và thư viện

- Chọn image nền tối thiểu đáp ứng nhu cầu chạy; loại bỏ công cụ build, trình gỡ lỗi và gói chỉ phục vụ phát triển khỏi image production nếu không cần.
- Tắt daemon và service không phục vụ vai trò của máy/container. Với hệ thống cần SSH quản trị, giới hạn đường truy cập, danh tính và nhật ký; đừng mặc định mở từ Internet.
- Gỡ bỏ tài khoản demo, mật khẩu mẫu và plugin mặc định không dùng; không để tính năng quản trị thử nghiệm khởi chạy chỉ vì nằm trong bộ cài.
- Không kích hoạt extension CSDL, cơ chế chạy lệnh hệ thống, khả năng xuất tệp hoặc quyền đặc biệt khi ứng dụng không cần.
- Xóa phụ thuộc không sử dụng để giảm khối lượng bảo trì và nguồn lỗi. Việc loại bỏ thư viện phải đi cùng kiểm thử chức năng và phụ thuộc.

**Lưu ý:** bản vá, đồng bộ thời gian, xác thực, sao lưu, kiểm toán và quan sát hệ thống có thể là năng lực an toàn thiết yếu. Tắt nhầm chúng có thể tăng rủi ro; cần phân biệt “chức năng không dùng” với “kiểm soát an toàn dùng ở hậu trường”.

### 6.4. Tài nguyên cloud và quyền

Ví dụ với object storage dùng để lưu báo cáo nội bộ: mặc định tắt quyền truy cập công khai, chỉ cấp quyền đọc/ghi cho workload được chỉ định, không kích hoạt chia sẻ công khai nếu nghiệp vụ không yêu cầu. Với tài khoản dịch vụ, chỉ cấp API và hành động thực sự cần; nếu job không có nhu cầu tạo tài nguyên hay quản lý khóa thì không cấp các quyền đó.

Không thể bảo vệ một bucket bằng cách đơn giản là “không đưa URL cho người dùng” nếu chính tài nguyên đã cho phép truy cập công khai. Cần kiểm tra chính sách quyền thực tế từ bên ngoài.

## 7. Bật tạm thời phải có ranh giới và thời hạn

Một lỗi vận hành phổ biến là bật tính năng nhạy cảm “chỉ trong lúc xử lý sự cố” rồi quên tắt. Vì vậy, việc bật phải được xem như **quyết định kiến trúc và vận hành có kiểm soát**.

Ví dụ, nhóm cần bật endpoint chẩn đoán trong môi trường staging để điều tra lỗi. Kế hoạch nên xác định:

| Nội dung | Ví dụ quyết định |
|---|---|
| **Mục đích** | Kiểm tra một lỗi đồng bộ đơn hàng đã xác định. |
| **Phạm vi** | Chỉ staging, chỉ dịch vụ Order API, không áp dụng production. |
| **Người có quyền bật** | Người vận hành được ủy quyền theo quy trình thay đổi cấu hình. |
| **Điều kiện truy cập** | Chỉ từ mạng quản trị hoặc danh tính được cấp quyền; không trả dữ liệu nhạy cảm. |
| **Thời hạn và thu hồi** | Có thời điểm tắt hoặc điều kiện kết thúc sự cố; hệ thống hỗ trợ tự tắt nếu phù hợp. |
| **Bằng chứng** | Lịch sử thay đổi, người yêu cầu, thời điểm bật/tắt, kết quả kiểm tra endpoint. |

Nên đặt cấu hình nhạy cảm trong hệ thống quản lý cấu hình có kiểm soát và kiểm toán. Tránh thay đổi thủ công tại một máy rồi để các instance khác ở trạng thái không đồng nhất. Khi triển khai nhiều replica, cần xác nhận tất cả phiên bản đang chạy có cùng chính sách.

**Feature flag là công cụ điều khiển phát hành, không tự động là ranh giới bảo mật.** Nếu cờ dùng để quyết định cho phép tính năng nhạy cảm hoạt động, cần bảo vệ quyền đổi cờ, kiểm tra hành vi khi không lấy được cấu hình và duy trì phân quyền ở endpoint.

## 8. Tình huống xuyên suốt: dịch vụ xuất báo cáo

Một nhóm vận hành một dịch vụ bán hàng cho nhiều tenant. Bản phát triển có các khả năng sau:

- API đơn hàng công khai qua gateway.
- Endpoint `/admin/export-all` xuất mọi đơn hàng để hỗ trợ dữ liệu thử nghiệm.
- Endpoint `/debug/config` trả cấu hình để lập trình viên xử lý lỗi.
- PostgreSQL và công cụ quản trị CSDL lắng nghe trên mạng dùng chung.
- Worker xuất báo cáo có quyền ghi vào mọi bucket, dù chỉ dùng một vùng lưu báo cáo.

Khi chuẩn bị đưa lên production, nhóm quyết định:

```mermaid
flowchart LR
    U["Người dùng Internet"] --> G["Gateway: chỉ route cần thiết"]
    G --> A["Order API: nghiệp vụ được cấp quyền"]
    A --> D[("CSDL: kết nối riêng")]
    A --> Q[("Hàng đợi job đã duyệt")]
    Q --> W["Worker: quyền giới hạn"]
    W --> S[("Kho báo cáo private")]
    X["Debug / export-all thử nghiệm"] -. "Không đăng ký trong production" .-> A
    N["Cổng DB / console quản trị công khai"] -. "Không mở" .-> D
```

Các quyết định cần đưa vào bản thiết kế:

1. **Gỡ bỏ hoặc không đăng ký** `/debug/config` và `/admin/export-all` thử nghiệm trong production. Nếu có yêu cầu xuất dữ liệu hợp lệ, thiết kế API riêng với quyền truy cập theo tenant và phạm vi tài nguyên.
2. **Không đưa công cụ debug vào artifact** production nếu không cần. Giữ phương pháp quan sát an toàn như log có lọc dữ liệu nhạy cảm, metrics hoặc tracing có phân quyền.
3. **Giới hạn listener và network path:** CSDL chỉ nhận kết nối từ workload được phép; console quản trị chỉ ở kênh vận hành thích hợp nếu vẫn cần.
4. **Giảm quyền của worker:** chỉ đọc phạm vi dữ liệu được ủy quyền và chỉ ghi vào kho báo cáo được chỉ định; không dùng quyền quản trị cloud.
5. **Cấu hình mặc định tắt:** mọi cờ cho công cụ thử nghiệm là false khi không khai báo hoặc không hợp lệ.
6. **Kiểm thử đường vòng:** thử gọi URL trực tiếp, qua gateway, từ Pod cùng cụm, và thử kết nối tới các cổng không cần dùng.

### Vì sao chỉ chặn ở gateway vẫn chưa đủ?

Gateway có thể không cho Internet gọi `/debug/config`, nhưng một dịch vụ nội bộ bị chiếm quyền có thể gọi trực tiếp vào IP của Order API nếu route vẫn tồn tại. Nếu endpoint đã được loại bỏ từ lúc đăng ký, đường gọi nội bộ đó cũng mất đi. Chặn ở gateway, không đăng ký route và kiểm soát mạng là những lớp hỗ trợ nhau.

### Tiêu chí chấp nhận trước phát hành

| Thử nghiệm | Kỳ vọng |
|---|---|
| Gọi `/debug/config` từ Internet qua gateway | Không truy cập được; không rò rỉ cấu hình. |
| Gọi trực tiếp route đó từ mạng ứng dụng | Không tồn tại trong runtime production. |
| Truy cập công cụ quản trị CSDL từ mạng không được phép | Kết nối bị từ chối hoặc không định tuyến được. |
| Dùng danh tính worker ghi sang bucket khác | Hành động bị từ chối. |
| Bỏ toàn bộ biến môi trường bật debug | Chức năng debug vẫn tắt. |
| Cấu hình có giá trị sai kiểu/sai chính tả | Không tự bật chức năng tùy chọn. |
| Chạy tác vụ nghiệp vụ hợp lệ | Vẫn thành công; observability và audit thiết yếu vẫn hoạt động. |

Điểm cuối cùng rất quan trọng: một thay đổi bảo mật chỉ chấp nhận được khi chức năng cần thiết vẫn hoạt động đúng trong những đường được phép.

## 9. Quy trình đưa nguyên tắc vào vòng đời triển khai

### Bước 1 — Định nghĩa tập chức năng được phép

Từ tài liệu nghiệp vụ và sơ đồ kiến trúc, lập danh mục endpoint, cổng, dịch vụ, quyền, plugin và tác vụ. Với mỗi mục, ghi chủ sở hữu và nơi bắt buộc phải hoạt động. Xem chức năng không có chủ sở hữu hoặc lý do sử dụng rõ ràng là ứng viên cần tắt và xác minh, thay vì mặc định giữ lại.

### Bước 2 — Chọn điểm thực thi lệnh tắt

Một số kiểm soát có hiệu lực ở **build time** (không đóng gói công cụ debug), một số ở **startup** (không đăng ký endpoint), số khác ở **deploy/runtime** (không mở listener, không cho phép kết nối, giới hạn IAM). Ghi rõ nơi thực thi để tránh tình huống “cờ đã tắt nhưng cổng vẫn mở”.

### Bước 3 — Thiết lập cấu hình an toàn khi thiếu hoặc sai

Đối với tính năng nhạy cảm:

- Thiếu khóa cấu hình → tắt.
- Giá trị không nằm trong danh sách chấp nhận → tắt hoặc không khởi động và cảnh báo, theo mức độ quan trọng.
- Không kết nối được với hệ thống phân phối cờ → dùng giá trị fallback đã được xác định an toàn, không tự chuyển sang bật.
- Không lấy được quyền truy cập → từ chối thao tác nhạy cảm.
- Không xác định được môi trường → chọn cấu hình hạn chế nhất; chỉ bật tính năng phát triển khi môi trường được khai báo đúng chuẩn.

Đối với khả năng **bắt buộc để hệ thống vận hành an toàn** như xác thực hoặc kiểm toán quan trọng, “không cấu hình” có thể phải khiến khởi động thất bại thay vì tắt kiểm soát. Cần phân biệt cờ chức năng tùy chọn với điều kiện an toàn bắt buộc.

### Bước 4 — Kiểm chứng ở nhiều lớp

Kết hợp kiểm tra mã, cấu hình hạ tầng và trạng thái runtime. Ví dụ:

| Lớp kiểm tra | Bằng chứng cần tìm |
|---|---|
| **Mã và build** | Không đăng ký route tùy chọn; không đóng gói plugin hoặc công cụ không được duyệt. |
| **Cấu hình IaC / triển khai** | Chỉ tạo ingress, service, policy và IAM role cần thiết; bucket không public. |
| **Runtime** | Danh sách route/cổng/tiến trình đang chạy khớp danh mục cho phép. |
| **Kiểm thử bên ngoài** | Yêu cầu đến chức năng đã tắt thất bại theo dự kiến; không có dữ liệu nhạy cảm trả về. |
| **Kiểm thử nội bộ** | Không thể đi vòng gateway qua kết nối trực tiếp hoặc tài khoản dịch vụ không có quyền. |
| **Kiểm thử hồi quy** | Chức năng nghiệp vụ, giám sát và cơ chế khôi phục cần thiết vẫn chạy. |

Không nên dựa chỉ vào kết quả scan cổng: một endpoint có thể nằm chung cổng 443 với các API hợp lệ. Ngược lại, rà soát route không phát hiện được cổng quản trị của tiến trình khác. Cần nhìn cả **điểm vào, khả năng thực thi và quyền**.

### Bước 5 — Theo dõi sai lệch cấu hình

Sau phát hành, một thay đổi cấu hình, bản nâng cấp image, plugin mới hoặc người vận hành bật tạm có thể mở lại chức năng đã tắt. Cần phát hiện sai lệch bằng chính sách IaC, kiểm tra cấu hình định kỳ hoặc giám sát biến động tài nguyên. Khi phát hiện tính năng bất thường, phải biết ai chịu trách nhiệm đánh giá và đưa về trạng thái được duyệt.

## 10. Đánh đổi thường gặp khi tắt chức năng

| Tình huống | Đánh đổi | Cách xử lý |
|---|---|---|
| Tắt tài liệu API ở production | Khách hàng/đối tác khó tra cứu API. | Nếu tài liệu là sản phẩm cần thiết, công bố có chủ đích, loại nội dung nhạy cảm và bảo vệ phần cần giới hạn. |
| Tắt debug/profiler | Điều tra lỗi khó hơn. | Duy trì logs/metrics/traces an toàn; dùng quy trình bật chẩn đoán giới hạn trong môi trường phù hợp. |
| Chặn egress mặc định | Có thể làm hỏng DNS, gọi API ngoài, cập nhật hoặc telemetries cần thiết. | Lập danh mục phụ thuộc và bổ sung allowlist tối thiểu rồi kiểm thử ở runtime. |
| Gỡ công cụ khỏi container | Khó debug trực tiếp trên production. | Chuẩn bị phương thức xử lý sự cố được kiểm soát và công cụ tạm thời theo chính sách. |
| Tắt endpoint quản trị cũ | Công việc vận hành quen thuộc bị gián đoạn. | Chuyển sang kênh quản trị được xác thực, có phân quyền và kiểm toán. |
| Chặn tính năng khi thiếu cờ | Rollout cấu hình lỗi có thể làm tính năng không mở đúng lúc. | Kiểm thử cấu hình trước deploy và giám sát tỷ lệ tính năng được bật theo kế hoạch. |

Không nên lấy “khó vận hành” làm lý do giữ mọi cửa mở sẵn. Thay vào đó, thiết kế một **đường vận hành hợp lệ**, có quyền tối thiểu và thời hạn truy cập rõ ràng.

## 11. Lỗi thiết kế phổ biến và cách tự phát hiện

**Lỗi 1 — Chỉ ẩn chức năng trong UI.** Một nút biến mất nhưng API còn được đăng ký. Kiểm tra bằng cách gọi API trực tiếp từ client độc lập và kiểm tra bảng route của server.

**Lỗi 2 — Cấu hình mặc định là bật.** Chẳng hạn sử dụng cách diễn giải “mọi giá trị khác false đều là true”. Kiểm tra trường hợp thiếu biến, sai chữ hoa/thường, sai kiểu và giá trị lạ.

**Lỗi 3 — Cho phép bật debug trên production chỉ bằng một cờ.** Một lỗi cấu hình có thể làm lộ khả năng chẩn đoán. Dùng điều kiện môi trường được phép, loại bỏ công cụ khỏi image nếu không cần, và kiểm soát đường truy cập riêng.

**Lỗi 4 — Tắt tại gateway nhưng quên đường nội bộ.** Kiểm thử từ bên trong mạng hoặc cụm, cùng lúc kiểm tra cấu hình trực tiếp trên ứng dụng.

**Lỗi 5 — Giữ các tài khoản và quyền thừa vì “có thể cần sau này”.** Danh tính quyền cao có thể bị lạm dụng ngay cả khi không có endpoint public. Rà soát quyền thực tế và gỡ những danh tính hoặc vai trò không có chủ sở hữu.

**Lỗi 6 — Tắt nhầm kiểm soát bảo mật thiết yếu.** Vô hiệu hóa kiểm toán hoặc cơ chế cập nhật để tối ưu chi phí có thể làm tăng mức độ thiệt hại. Phân loại rõ chức năng nghiệp vụ tùy chọn và kiểm soát cần để đảm bảo hệ thống an toàn.

## 12. Bài tập thực hành và checklist review

### Bài tập

Một nền tảng triển khai ba môi trường: local, staging và production. Trong bản image hiện tại có các thành phần:

1. API mua hàng và kiểm tra đơn hàng.
2. Trang dashboard kỹ thuật hiển thị thống kê và tình trạng hàng đợi.
3. Endpoint đổi cấu hình runtime có thể gọi qua HTTP.
4. Trình debugger có thể kết nối từ xa.
5. Job cập nhật bảng tỷ giá mỗi giờ.
6. Công cụ tạo dữ liệu khách hàng mẫu.
7. Tài khoản cloud có toàn quyền quản lý mọi bucket.

Hãy lập bảng gồm các cột: *chức năng*, *môi trường cần dùng*, *quyết định (giữ/tắt/gỡ/giới hạn)*, *điều kiện bật*, *cách kiểm chứng*. Đối chiếu với hướng giải quyết:

| Thành phần | Gợi ý thiết kế |
|---|---|
| API mua hàng | Giữ trong production; xác thực, phân quyền và giới hạn dữ liệu theo nghiệp vụ. |
| Dashboard kỹ thuật | Giữ nếu có nhu cầu giám sát; giới hạn truy cập theo vai trò/mạng, không tiết lộ dữ liệu bí mật. |
| API đổi cấu hình runtime | Ưu tiên loại bỏ nếu không cần; nếu bắt buộc, dùng luồng quản trị được xác thực, phân quyền và kiểm toán chặt chẽ. |
| Debugger từ xa | Không đóng gói/không lắng nghe ở production; sử dụng phương thức điều tra khác được kiểm soát. |
| Job cập nhật tỷ giá | Giữ nếu nghiệp vụ phụ thuộc; chỉ cho phép gọi nguồn dữ liệu và thao tác ghi cần thiết. |
| Công cụ tạo dữ liệu mẫu | Không đưa vào artifact production; chỉ chạy ở môi trường thử nghiệm có kiểm soát. |
| Tài khoản cloud toàn quyền | Thay bằng workload identity với quyền tối thiểu cho từng chức năng. |

### Checklist áp dụng trước khi release

- [ ] Có danh mục tính năng, endpoint, listener, job, tài khoản, quyền và tích hợp theo môi trường.
- [ ] Chức năng không cần dùng đã được loại bỏ hoặc tắt tại **đúng điểm thực thi**, thay vì chỉ ẩn khỏi UI.
- [ ] Các cờ nhạy cảm mặc định tắt khi thiếu, sai hoặc không nhận được cấu hình.
- [ ] Chế độ debug, profiler, tài khoản mẫu và console thử nghiệm không tự hoạt động ở production.
- [ ] Chỉ những cổng, route, kết nối mạng và quyền dịch vụ được duyệt mới tồn tại.
- [ ] Tính năng vẫn cần dùng có phân quyền, xác thực và kiểm soát phạm vi dữ liệu.
- [ ] Có bằng chứng kiểm thử từ cả mạng ngoài và nội bộ đối với đường truy cập đáng lo ngại.
- [ ] Có cách bật tạm an toàn, ghi nhận thay đổi, giới hạn thời gian và đưa về trạng thái mặc định.
- [ ] Những chức năng và kiểm soát **thực sự cần thiết** vẫn hoạt động sau khi hardening.
- [ ] Có chủ sở hữu và cơ chế phát hiện cấu hình bị mở lại ngoài ý muốn.

**Kết luận:** Tắt chức năng không cần thiết là quyết định thiết kế giúp một hệ thống an toàn ngay từ trạng thái khởi tạo. Việc này cần được áp dụng nhất quán từ mã ứng dụng đến cấu hình hạ tầng, với danh mục được phép rõ ràng, cách bật có kiểm soát và kiểm chứng hành vi thực tế. Khi có ít năng lực không cần thiết được phơi bày, kẻ tấn công cũng có ít điểm để thăm dò và lợi dụng hơn.
