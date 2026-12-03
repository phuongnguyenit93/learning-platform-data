# Tắt endpoint và port không sử dụng

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **endpoint**, **cổng đang lắng nghe (listening port)**, **cổng được công bố** và **đường kết nối được phép**; giải thích vì sao mỗi đối tượng cần kiểm tra riêng.
2. Tìm các điểm vào không có nhu cầu nghiệp vụ trong API, dịch vụ nền, máy chủ, container, Kubernetes và hạ tầng mạng.
3. Thiết kế trạng thái **mặc định đóng** cho endpoint và cổng mạng, chỉ mở những đường đi cần thiết với quyền hạn tối thiểu.
4. Áp dụng các lớp bảo vệ tại ứng dụng, proxy, mạng và danh tính; xác định lúc nào cần gỡ endpoint, tắt listener hoặc chỉ giới hạn truy cập.
5. Thiết kế bài kiểm thử từ nhiều vị trí mạng, xác minh cả **không có chức năng thừa** lẫn **chức năng hợp lệ vẫn hoạt động**.
6. Ghi lại quyết định kiến trúc, chủ sở hữu, rủi ro còn lại và bằng chứng trước khi triển khai.

## 1. Vì sao một endpoint hoặc port bỏ quên lại quan trọng?

Trong nguyên tắc **secure defaults** (mặc định an toàn), thành phần nào chưa có nhu cầu và chưa được cấp phép rõ ràng thì không nên tự xuất hiện khi hệ thống khởi động. Với endpoint và cổng mạng, nguyên tắc này trực tiếp làm giảm **bề mặt tấn công**.

Một API quản lý đơn hàng có thể dùng duy nhất `GET /v1/orders/{id}` và `POST /v1/orders` cho nghiệp vụ. Tuy nhiên, bản triển khai còn có:

- `/debug/config` trả về một phần cấu hình runtime.
- `/internal/reindex` kích hoạt tác vụ ghi dữ liệu.
- `/admin/export-all` vốn chỉ dùng để thử xuất dữ liệu ở môi trường phát triển.
- Cổng `5005` cho debugger và cổng `5432` của cơ sở dữ liệu được ánh xạ tới địa chỉ có thể truy cập từ bên ngoài.
- Một port của giao diện quản trị vẫn mở dù nhóm đã chuyển sang công cụ vận hành khác.

Ngay cả khi không có nút trên giao diện trỏ tới các đường này, người khác có thể gửi yêu cầu HTTP trực tiếp. Nếu một port đang lắng nghe và có đường mạng tới nó, kẻ tấn công có thể tiếp cận **phần mềm thực sự đang xử lý dữ liệu**. Việc endpoint ít được sử dụng không làm nó tự an toàn.

Rủi ro không chỉ đến từ lỗi code. Một chức năng được triển khai nhưng không có người sở hữu thường dễ bị bỏ quên trong kiểm thử phân quyền, nâng cấp phụ thuộc, cấu hình giới hạn tốc độ và ghi nhật ký. Một listener dư thừa có thể làm lộ dịch vụ với lỗ hổng đã biết hoặc tạo đường đi vòng qua gateway.

**Quy tắc thực hành:** nếu không phục vụ chức năng hoặc vận hành đã được xác định thì **không đăng ký endpoint, không khởi chạy listener và không mở đường mạng**. Nếu vẫn cần sử dụng, hãy giới hạn phạm vi, xác thực, phân quyền và kiểm chứng từng ranh giới.

## 2. Phân biệt endpoint, listener và khả năng tiếp cận

Các thuật ngữ liên quan nhưng không đồng nghĩa:

| Thành phần | Ý nghĩa | Ví dụ | Câu hỏi kiểm tra |
|---|---|---|---|
| **Endpoint ứng dụng** | Một điểm xử lý yêu cầu theo đường dẫn, phương thức hoặc giao thức. | `GET /internal/metrics`, RPC `Admin.DeleteUser`. | Ứng dụng còn đăng ký handler này không? |
| **Listening socket** | Tiến trình mở địa chỉ/giao thức/cổng để nhận kết nối. | TCP `127.0.0.1:8080` hoặc `0.0.0.0:8080`. | Tiến trình nào đang lắng nghe, trên giao diện nào? |
| **Cổng được công bố** | Cấu hình hạ tầng chuyển tiếp hoặc cấp địa chỉ truy cập tới một listener. | Docker `-p`, Kubernetes `NodePort`, load balancer. | Từ vị trí nào có thể đến được dịch vụ? |
| **Chính sách kết nối** | Cơ chế cho phép/từ chối lưu lượng giữa những chủ thể hoặc vùng mạng. | Firewall, security group, Kubernetes NetworkPolicy. | Ai thực sự được kết nối, kể cả khi biết IP và port? |
| **Bảo vệ ở ứng dụng** | Xác minh danh tính và quyền trên hành động/tài nguyên. | Kiểm tra quyền trước khi xuất báo cáo. | Nếu đường mạng mở nhầm, dịch vụ có chặn thao tác trái quyền? |

Một port TCP có thể phục vụ nhiều endpoint HTTP. Tắt `/debug/config` không có nghĩa cần đóng cổng `443`, bởi những API hợp lệ vẫn dùng cổng đó. Ngược lại, chặn cổng `443` từ Internet có thể không làm biến mất `/debug/config` đối với các workload nội bộ còn kết nối tới dịch vụ.

**Ẩn menu, không công bố URL hoặc dùng tên đường dẫn khó đoán không phải là vô hiệu hóa endpoint.** Một phản hồi `403` chứng minh yêu cầu hiện tại bị từ chối, nhưng không chứng minh route đã được gỡ. Một phản hồi `404` có thể đến từ gateway, trong khi backend vẫn giữ route nội bộ.

### Địa chỉ bind cũng là quyết định kiến trúc

- `127.0.0.1` chỉ là loopback IPv4 của host/network namespace tương ứng, không nhận kết nối trực tiếp từ máy khác qua địa chỉ mạng thông thường.
- `0.0.0.0` biểu thị listener trên mọi địa chỉ IPv4 của môi trường mạng đó; mức độ tiếp cận thực tế còn do firewall, NAT và lớp hạ tầng quyết định.
- `::1` là loopback IPv6; listener `::` có thể chấp nhận kết nối IPv6 và tùy nền tảng có thể có hành vi dual-stack khác nhau.
- Trong container, `127.0.0.1` là loopback **trong network namespace của container**; không nên giả định nó giống loopback host.

Không đánh giá phơi lộ chỉ dựa trên con số port. Phải xem đồng thời **tiến trình, địa chỉ bind, đường mạng tới listener và chính sách truy cập**.

## 3. Những điểm vào thường bị bỏ sót

### 3.1. Trong ứng dụng

Các endpoint thử nghiệm, admin, debug, tài liệu API, upload, export hàng loạt, callback/webhook, actuator, health check và metrics cần được kiểm kê. Không phải mọi endpoint nội bộ đều phải xóa; một số phục vụ điều phối hoặc giám sát. Nhưng chúng phải có lý do tồn tại, đối tượng được phép gọi và lượng thông tin trả ra phù hợp.

Ví dụ, `/health/live` chỉ báo tiến trình còn sống có nhu cầu khác `/debug/environment` trả biến môi trường. Endpoint phục vụ quản trị có thể cần quyền cao, kết nối từ kênh riêng và audit; endpoint đơn giản cho load balancer có thể không cần cùng hình thức xác thực nhưng vẫn phải giới hạn nội dung và đường truy cập.

### 3.2. Ngoài ứng dụng

Ngay cả khi code API đã gỡ đường debug, hạ tầng có thể còn mở:

- Cổng SSH/RDP, remote debugger, giao diện quản trị CSDL hoặc cache.
- Dashboard của message broker, profiler, trình quản lý job hoặc máy chủ quản trị.
- Web console của máy chủ ứng dụng, plugin mẫu và service đi kèm image.
- Cổng NodePort/LoadBalancer tồn tại sau khi bỏ một tính năng.
- Đường ingress hoặc DNS cũ vẫn trỏ vào một backend khác.
- HTTP method, giao thức hoặc dịch vụ cũ hoạt động trên cùng cổng.

**Endpoint không dùng và port không dùng cần hai danh mục khác nhau.** Một cổng nghiệp vụ có thể phải giữ mở trong khi nhiều route trên cổng đó phải gỡ. Một route hợp lệ vẫn có thể bị phơi bày sai phạm vi do cách publish cổng.

## 4. Bắt đầu từ sơ đồ và ranh giới tin cậy

Giả sử hệ thống bán hàng chạy trên Kubernetes với gateway, Order API, worker và CSDL:

```mermaid
flowchart LR
    X["Client Internet"] -->|"HTTPS 443"| G["Ingress / Gateway"]
    G -->|"HTTP nội bộ 8080"| A["Order API"]
    A -->|"DB 5432"| D[("PostgreSQL private")]
    A --> Q[("Queue nội bộ")]
    Q --> W["Worker"]
    M["Kênh vận hành được cấp quyền"] -->|"Truy cập có kiểm soát"| O["Monitoring / Admin"]
    B["Endpoint debug / port quản trị dư thừa"] -. "Không triển khai / không mở" .-> A
```

Các **ranh giới tin cậy** cần kiểm tra:

1. **Internet → Ingress:** chỉ những route công khai được duyệt mới có đường vào; xác thực và rate limit ở biên là lớp hỗ trợ.
2. **Ingress → Order API:** chỉ những workload nguồn được phép mới kết nối; Order API vẫn kiểm tra quyền trên từng tài nguyên, kể cả khi gateway đã xác thực.
3. **API → PostgreSQL:** CSDL không cần listener Internet; chỉ workload đúng danh tính và quyền được truy cập.
4. **Queue → Worker:** worker thường chỉ cần nhận job qua broker và gọi các phụ thuộc được duyệt; không mặc nhiên cần một cổng quản trị inbound.
5. **Vận hành → hệ thống:** nếu cần dashboard hoặc console thì dùng đường quản trị được xác thực, giới hạn mạng, ghi audit, có chủ sở hữu.

Một đường đi vòng có thể tồn tại nếu API chỉ được bảo vệ tại gateway nhưng nội bộ có thể gọi thẳng tới service và bỏ qua kiểm tra quyền. Vì vậy, **network policy và authorization trong dịch vụ có mục tiêu khác nhau**: network policy giới hạn kết nối, còn authorization kiểm soát hành động và tài nguyên.

## 5. Quy trình quyết định: xóa, tắt hay giới hạn?

Không phải mọi endpoint và port đều có cùng cách xử lý. Hãy phân loại:

| Tình huống | Quyết định ưu tiên | Lý do |
|---|---|---|
| Endpoint thử nghiệm không còn được sử dụng | Gỡ handler và dependency liên quan khỏi artifact production. | Loại bỏ hoàn toàn khả năng bị gọi và gánh nặng bảo trì. |
| Chức năng debug chỉ cần ở môi trường phát triển | Không đăng ký route/không bật listener ở production; cấu hình mặc định tắt. | Tránh rủi ro từ việc quên bật/tắt hoặc sai khác cấu hình. |
| API nghiệp vụ cần công khai | Giữ route được duyệt, có xác thực/phân quyền, giới hạn đầu vào và lưu lượng. | Bảo đảm tính năng hợp lệ mà không mở dư điểm vào. |
| Endpoint metrics chỉ phục vụ collector | Giữ nếu cần, giới hạn mạng/danh tính tới collector và dữ liệu được công bố. | Hỗ trợ quan sát mà không phơi bày thông tin nội bộ. |
| CSDL chỉ phục vụ workload nội bộ | Không public cổng CSDL; hạn chế listener và kết nối, dùng tài khoản quyền tối thiểu. | Thu hẹp đối tượng có thể thử tấn công dịch vụ dữ liệu. |
| Công cụ quản trị cần dùng trong sự cố | Đường vận hành riêng, quyền giới hạn, bật có thời hạn nếu phù hợp, có audit. | Vẫn bảo trì được nhưng không để cửa quản trị mở vô hạn. |
| Port cũ không có tiến trình cần dùng | Dừng dịch vụ, gỡ cấu hình công bố/forward và cập nhật policy. | Loại bỏ cả listener lẫn đường mạng thừa. |

Khi chức năng được phép tồn tại, không được chỉ dựa vào “nằm trong mạng riêng”. Một workload nội bộ có thể bị chiếm quyền hoặc một quy tắc ingress có thể bị cấu hình sai.

### Bốn câu hỏi cho mỗi điểm vào

1. **Ai cần nó?** Nêu chủ sở hữu và quy trình nghiệp vụ/vận hành cụ thể.
2. **Từ đâu phải tới được?** Internet, load balancer, Pod, VM, máy quản trị hay localhost?
3. **Có thể làm gì khi gọi?** Chỉ đọc tình trạng, thay cấu hình, tạo job, truy cập dữ liệu hay nâng quyền?
4. **Khi không dùng hoặc sai cấu hình thì sao?** Không đăng ký route, không chạy listener, từ chối kết nối hay chặn thao tác?

Nếu không trả lời được, đừng mặc định mở điểm vào đó trong môi trường mới.

## 6. Kiểm kê endpoint và port trước khi thay đổi

Một bản kiểm kê có thể bắt đầu từ tài liệu API, router trong mã nguồn, cấu hình framework, danh sách tiến trình và listener, khai báo Docker/Kubernetes, load balancer, ingress, DNS, firewall, security group và đường quản trị.

| ID | Tài sản | Môi trường | Đối tượng cần truy cập | Quyết định | Bằng chứng |
|---|---|---|---|---|---|
| E01 | `GET /v1/orders/{id}` | Production | Người dùng được xác thực và phân quyền | Giữ qua gateway | Test quyền theo đơn hàng; danh sách route. |
| E02 | `GET /debug/config` | Production | Không có nhu cầu | Không đăng ký | Kiểm tra route runtime và gọi thử từ nội bộ. |
| E03 | `GET /metrics` | Production | Monitoring collector | Chỉ cho collector truy cập | Test kết nối từ collector và Pod không được phép. |
| P01 | TCP `443` của ingress | Production | Internet | Mở có kiểm soát | Cấu hình LB và thử kết nối bên ngoài. |
| P02 | TCP `8080` của API | Production | Ingress được duyệt | Chỉ nội bộ | NetworkPolicy và test từ namespace khác. |
| P03 | TCP `5432` của CSDL | Production | Order API và tác vụ được cấp quyền | Private | Kiểm tra listener, security group, quyền DB. |
| P04 | TCP `5005` debugger | Production | Không có nhu cầu | Không chạy/không công bố | Kiểm tra tiến trình, socket và kết nối thử. |

**Mỗi hàng phải có chủ sở hữu và người duyệt**, đặc biệt với trường hợp ngoại lệ. Tài liệu là điểm xuất phát; trạng thái runtime mới cho biết chính xác hệ thống đang phơi bày những gì.

### Những nguồn quan sát bổ sung

Trên host Linux, có thể kiểm tra listener thuộc phạm vi quản trị của mình bằng:

```bash
ss -lntup
```

Trong Docker hoặc Kubernetes, có thể kiểm tra tài nguyên triển khai được phép:

```bash
docker ps --format 'table {{.Names}}\t{{.Ports}}'
kubectl get svc,ingress -n production
kubectl get networkpolicy -n production
```

Các lệnh này giúp xem listener hoặc khai báo công bố mạng; **không phải bằng chứng đầy đủ** về khả năng tiếp cận từ mọi vùng. Cần đối chiếu với LB, firewall, route, NetworkPolicy và kiểm tra kết nối từ vị trí phù hợp. Chỉ kiểm tra hệ thống, namespace và môi trường mình được giao quyền.

## 7. Tắt endpoint ở tầng ứng dụng

### 7.1. Không đăng ký route khi không được phép

Ví dụ FastAPI dùng điều kiện rõ ràng để không đăng ký endpoint chẩn đoán tại production. Chức năng `/internal/diagnostics` chỉ được bật ở môi trường phi production được cho phép và có bảo vệ riêng.

```python
from collections.abc import Callable, Mapping
from fastapi import Depends, FastAPI


def create_app(
    config: Mapping[str, str],
    require_operator: Callable[..., None],
) -> FastAPI:
    # Tắt giao diện tài liệu mặc định nếu không có nhu cầu công bố.
    app = FastAPI(
        debug=False,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )

    @app.get("/health/live")
    def live() -> dict[str, str]:
        return {"status": "ok"}

    # Giá trị thiếu/lạ đều không được tự mở chức năng.
    environment = config.get("APP_ENV", "").strip().lower()
    permitted_environment = environment in {"development", "staging"}
    explicitly_enabled = (
        config.get("ENABLE_INTERNAL_DIAGNOSTICS", "").strip().lower()
        == "true"
    )

    if permitted_environment and explicitly_enabled:
        @app.get(
            "/internal/diagnostics",
            dependencies=[Depends(require_operator)],
        )
        def diagnostics() -> dict[str, str]:
            return {"status": "diagnostics-enabled"}

    return app
```

`require_operator` là **phụ thuộc xác thực/phân quyền do hệ thống thực tế cung cấp**; ví dụ không định nghĩa cách kiểm tra danh tính để tránh giả định một cơ chế bảo vệ không tồn tại. Dù route được bật trong staging, vẫn cần giới hạn mạng và thông tin trả ra.

Cần phân biệt:

- **Không đăng ký route:** ứng dụng không có handler cho đường đó; đây là việc tắt chức năng tại nguồn.
- **Route tồn tại nhưng trả `403`:** người gọi hiện tại không được phép, route vẫn tồn tại và cần kiểm soát đầy đủ.
- **Ẩn khỏi OpenAPI hoặc UI:** không làm mất handler hay ngăn gọi URL trực tiếp.
- **Chặn tại gateway:** ngăn một đường truy cập, nhưng có thể còn đường gọi trực tiếp tới backend từ mạng nội bộ.

Trong thực tế, ứng dụng vẫn cần **bảo vệ các API hợp lệ**: xác thực, kiểm tra quyền trên tài nguyên, kiểm tra đầu vào và không rò rỉ thông tin lỗi. Tắt endpoint thừa là một lớp giảm bề mặt tấn công, không thay thế các lớp khác.

### 7.2. Kiểm thử route không được đăng ký

Có thể kiểm tra danh sách route runtime và phản hồi HTTP trong bộ test:

```python
from fastapi.testclient import TestClient


def test_production_does_not_register_diagnostics():
    app = create_app(
        {"APP_ENV": "production", "ENABLE_INTERNAL_DIAGNOSTICS": "true"},
        require_operator=lambda: None,
    )
    assert "/internal/diagnostics" not in {
        route.path for route in app.routes
    }
    assert TestClient(app).get("/internal/diagnostics").status_code == 404


def test_missing_configuration_keeps_diagnostics_off():
    app = create_app({}, require_operator=lambda: None)
    assert "/internal/diagnostics" not in {
        route.path for route in app.routes
    }
```

`require_operator=lambda: None` trong test chỉ giúp tạo app và kiểm tra **điều kiện đăng ký route**; **không phải** ví dụ triển khai xác thực. Kiểm thử production thực tế cần dùng bộ xác thực thật và xác minh quyền cả khi kết nối trực tiếp backend. Test không phải bằng chứng rằng mạng đã chặn đúng cổng.

### 7.3. Tránh các mẫu cấu hình dễ gây lỗi

```python
# KHÔNG AN TOÀN: thiếu biến cấu hình làm debug được bật.
debug_enabled = config.get("DEBUG", "true") == "true"

# AN TOÀN HƠN: chỉ bật nếu giá trị khớp chính xác và môi trường cho phép.
debug_enabled = (
    config.get("APP_ENV") == "development"
    and config.get("ENABLE_DEBUG") == "true"
)
```

Với các chức năng nhạy cảm, cần xem **giá trị thiếu, sai kiểu, giá trị lạ, sai môi trường hoặc nguồn cấu hình không khả dụng** là điều kiện không bật; nếu cấu hình kiểm soát truy cập thiết yếu bị thiếu, dịch vụ có thể cần từ chối khởi động thay vì chạy không được bảo vệ.

## 8. Đóng port và đường đi mạng ở các lớp hạ tầng

### 8.1. Máy chủ và tiến trình

Khi port không còn dùng:

1. Tìm tiến trình, service hoặc container sở hữu socket; xác minh nó có thực sự không cần cho nghiệp vụ hay vận hành.
2. **Dừng hoặc gỡ dịch vụ** không còn cần, thay vì chỉ thêm một quy tắc firewall rồi để listener tiếp tục chạy.
3. Nếu dịch vụ vẫn cần, cấu hình chỉ bind trên interface được phép, tắt các cổng debug/admin không dùng và giới hạn kết nối.
4. Xóa quy tắc forward, NAT, listener của load balancer và chính sách firewall thừa.
5. Kiểm tra từ bên ngoài và bên trong; xác minh các chức năng cần thiết vẫn hoạt động.

Ví dụ, một PostgreSQL chỉ phục vụ Order API thường không cần mở Internet. Ngay cả khi chỉ lắng nghe mạng riêng, vẫn cần xác thực và quyền database phù hợp. Không coi “port không public” là bằng chứng mọi tài khoản đều an toàn.

### 8.2. Container: image, listener và port publishing

Một container có thể có listener tại `8080` nhưng không cần publish trực tiếp tới host nếu nó chỉ được gọi qua mạng nội bộ. Tương tự, chỉ xóa chỉ thị `EXPOSE` trong Dockerfile không bảo đảm tiến trình bên trong ngừng lắng nghe hay port đã được bảo vệ. `EXPOSE` chủ yếu là metadata; cơ chế publish như `-p` mới thiết lập mapping cụ thể.

Ví dụ cấu hình không phù hợp với CSDL chỉ dùng nội bộ:

```text
# Minh họa cấu hình có rủi ro nếu host có thể truy cập từ mạng ngoài.
docker run -p 0.0.0.0:5432:5432 postgres
```

Khi kiến trúc yêu cầu CSDL chỉ phục vụ container ứng dụng, cần chọn mạng riêng phù hợp, không publish cổng CSDL ra giao diện công khai, giới hạn danh tính/credential DB và kiểm chứng từ các vùng mạng liên quan. Không nên áp một mẫu lệnh cứng nhắc cho mọi cách triển khai.

### 8.3. Kubernetes: Service khác với quyền kết nối

Mẫu dưới đây minh họa một API được công bố **trong cụm** thông qua `ClusterIP`, cùng NetworkPolicy chỉ cho phép ingress tới Pod `orders-api` từ các Pod ingress-controller đã được gắn nhãn trong namespace định trước.

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: production
spec:
  type: ClusterIP
  selector:
    app: orders-api
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: 8080
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-api-ingress
  namespace: production
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: ingress-system
          podSelector:
            matchLabels:
              app.kubernetes.io/name: ingress-nginx
      ports:
        - protocol: TCP
          port: 8080
```

Ý nghĩa của ví dụ:

- `ClusterIP` không tự cấp địa chỉ public kiểu `LoadBalancer`, nhưng các Pod trong cụm **có thể kết nối nội bộ** nếu không có kiểm soát mạng thích hợp.
- NetworkPolicy trên chọn các Pod của `orders-api`; về ingress, chỉ các nguồn phù hợp các selector trong rule được phép trên cổng Pod `8080`. Các chính sách có hiệu lực được **hợp nhất theo phép cho phép**; một policy khác có thể mở thêm lưu lượng.
- Selector namespace/pod chỉ đúng nếu nhãn thực tế khớp. Ingress controller đôi khi chạy qua cấu hình mạng, hostNetwork hoặc cơ chế proxy đặc thù; phải xác minh đường kết nối thực tế.
- Cụm phải dùng giải pháp mạng hỗ trợ NetworkPolicy. Nếu không hỗ trợ, khai báo YAML này **không tự tạo ra giới hạn kết nối**.
- Chặn ingress tới Pod không tự xóa route `/debug`, không chặn mọi đường ở host/network namespace, và không thay thế xác thực/phân quyền ứng dụng.

Các trường hợp cần truy cập trực tiếp từ monitoring, health probe hoặc dịch vụ khác phải được định nghĩa và thử riêng. Không nên lấy ví dụ minh họa để áp thẳng vào production mà chưa kiểm tra nhãn, CNI và nhu cầu giao tiếp.

### 8.4. Firewall, security group và load balancer

Một ingress rule rộng `0.0.0.0/0` cho cổng quản trị có thể mở dịch vụ ra nhiều nguồn IPv4. Nếu triển khai dual-stack, phải rà soát **quy tắc IPv6** tương ứng; chỉ sửa luật IPv4 không nhất thiết đóng đường truy cập IPv6.

Với các port thật sự cần thiết, dùng danh sách nguồn và đích được phép tối thiểu. Đừng mở nhóm port lớn “để tiện kiểm tra sau này”, đặc biệt trên DB, broker, dashboard vận hành, debugger và control plane. Cần đồng bộ định nghĩa ở security group, NACL/firewall, LB listener, DNS và cấu hình hệ thống.

## 9. Thiết kế kiểm thử có thể quan sát

Một bài kiểm thử đầy đủ cần kiểm tra cả **đường gọi HTTP** và **đường kết nối mạng**, với các vị trí khác nhau:

| Vị trí kiểm thử | Điều có thể phát hiện |
|---|---|
| Client bên ngoài qua tên miền public | Endpoint có lộ ra Internet hoặc đi qua gateway sai cấu hình không? |
| Pod/VM trong cùng vùng ứng dụng | Có thể gọi trực tiếp backend để vượt qua gateway hay không? |
| Workload nội bộ không được ủy quyền | Network policy và xác thực dịch vụ đích có chặn đúng không? |
| Kênh quản trị đã được duyệt | Chức năng vận hành cần thiết vẫn truy cập được theo quyền? |
| Runtime của chính dịch vụ | Route hoặc listener không cần dùng đã thật sự bị loại bỏ? |

Đối với mỗi mục trong bảng kiểm kê, nên có tối thiểu:

1. **Baseline:** phiên bản, môi trường, tài khoản thử, sơ đồ đường đi và policy đang áp dụng.
2. **Điều kiện thử:** nguồn gọi, IP/interface, protocol/port, HTTP method/path, danh tính và loại quyền.
3. **Kỳ vọng:** không đăng ký route, kết nối thất bại, trả `401/403`, hoặc thao tác hợp lệ thành công tùy quyết định kiến trúc.
4. **Bằng chứng:** bảng route/listener runtime, cấu hình policy, phản hồi HTTP, trạng thái DB/queue và log đã lọc bí mật.
5. **Khôi phục:** nếu thử bằng cách thay tạm policy, phải trả lại cấu hình và chạy lại baseline.

### Ma trận test gợi ý

| ID | Điều kiện | Kết quả chấp nhận |
|---|---|---|
| T01 | Gọi `/debug/config` qua gateway production | Không có endpoint khả dụng; không lộ cấu hình. |
| T02 | Gọi trực tiếp `/debug/config` từ mạng ứng dụng | Route không được đăng ký trên artifact production. |
| T03 | Gọi `GET /v1/orders/{id}` hợp lệ | Vẫn hoạt động với xác thực và phân quyền đúng. |
| T04 | Dùng token tenant A đọc đơn hàng tenant B | Bị từ chối; không trả dữ liệu B và không có side effect. |
| T05 | Từ Internet thử kết nối port DB `5432` được cho là private | Không thiết lập được đường truy cập ngoài phạm vi được phép. |
| T06 | Từ workload không được phép thử gọi API nội bộ `8080` | Bị chặn tại mạng hoặc dịch vụ; không thực hiện thao tác trái quyền. |
| T07 | Kiểm tra runtime có listener debugger `5005` | Không có listener/không chạy công cụ debug ở production. |
| T08 | Thiếu cờ hoặc cấu hình debug có giá trị lạ | Endpoint debug không tự bật. |
| T09 | Từ collector được phép gọi endpoint metrics | Vẫn hoạt động và không trả bí mật ngoài mục đích quan sát. |
| T10 | Sau khi bỏ một rule/ngừng service cũ | Không còn endpoint/port dư nhưng tính năng được phép vẫn hoạt động. |

### Phản hồi HTTP chưa phải toàn bộ bằng chứng

Hãy xem các kết quả sau:

- `404` từ gateway có thể chỉ nghĩa là gateway không có route; backend trực tiếp vẫn có thể giữ endpoint.
- `403` cho biết cơ chế phân quyền đã từ chối một người gọi; route vẫn có thể tồn tại và cần được bảo vệ.
- `Connection refused` thường cho biết không có listener nhận tại đường thử; `timeout` có thể do firewall hoặc sự cố mạng. Cả hai chỉ phản ánh **đường kết nối và thời điểm được thử**.
- Port không xuất hiện trong phép kiểm tra bên ngoài vẫn có thể đang lắng nghe trong container, namespace khác hoặc giao diện nội bộ.

Vì vậy cần kết hợp **cấu hình dự kiến, trạng thái đang chạy và kiểm thử kết nối thực tế**. Không tự kết luận “đã đóng hoàn toàn” từ một câu lệnh hoặc một mã HTTP.

### Không thực hiện kiểm thử gây ảnh hưởng ngoài phạm vi

Chỉ sử dụng môi trường, tài khoản và nguồn mạng được ủy quyền. Nếu dùng kỹ thuật kiểm tra port hoặc endpoint, giới hạn số lần thử và tốc độ để tránh ảnh hưởng dịch vụ. Với thay đổi firewall, ingress và network policy, chuẩn bị đường khôi phục nhằm tránh vô tình chặn cả người vận hành.

## 10. Tình huống thực hành: bản phát hành dịch vụ thanh toán

Nhóm phát triển một ứng dụng thanh toán có kiến trúc:

- `POST /payments` và `GET /payments/{id}` là API nghiệp vụ qua gateway.
- `POST /internal/replay-payments` dùng trong môi trường thử để phát lại giao dịch.
- `GET /debug/headers` ghi và trả các header request.
- `GET /metrics` được collector nội bộ dùng.
- Payment API lắng nghe ở TCP `8080`; CSDL ở `5432`; debugger ở `5005`.
- Hạ tầng hiện công bố cả `8080` và `5005` ra host, còn firewall chỉ giới hạn CSDL.

### Bài toán

Hãy xác định chức năng và port nào cần tắt, cần giữ, và cần giới hạn trong production. Đồng thời đánh giá rủi ro khi ứng dụng chỉ kiểm tra quyền ở gateway.

### Hướng giải quyết

| Thành phần | Quyết định | Cách kiểm chứng |
|---|---|---|
| `POST /payments`, `GET /payments/{id}` | Giữ qua HTTPS gateway; yêu cầu xác thực, phân quyền, giới hạn dữ liệu và cơ chế chống lặp thao tác cần thiết. | Test nghiệp vụ và test trái quyền, kể cả đường gọi trực tiếp backend. |
| `/internal/replay-payments` | Không đăng ký trong production nếu chỉ dành cho test. Nếu nghiệp vụ thật cần phát lại, thiết kế lại thao tác quản trị được cấp quyền, audit và giới hạn phạm vi. | Danh sách route và test từ nội bộ/Internet. |
| `/debug/headers` | Gỡ khỏi artifact production; tránh ghi/trả `Authorization` hoặc token. | Route không tồn tại; log không chứa header nhạy cảm. |
| `/metrics` | Giữ nếu collector cần; chỉ cho nguồn được duyệt và giới hạn dữ liệu. | Collector gọi được, workload không được cấp quyền không đọc được. |
| `8080` của API | Chỉ nhận kết nối qua luồng ingress hoặc dịch vụ được cấp phép; không publish trực tiếp ra host/Internet. | Kiểm tra manifest, policy, listener và thử kết nối từ nhiều vùng. |
| `5005` debugger | Không khởi chạy listener hoặc công cụ debugger trong production. | Kiểm tra tiến trình và listening sockets. |
| `5432` PostgreSQL | Chỉ kết nối nội bộ từ những workload cần thiết với quyền CSDL tối thiểu. | Kiểm thử từ mạng không được phép và kiểm tra quyền DB. |

Nếu API mặc định tin mọi request đến trực tiếp `8080`, network policy sai hoặc một workload bị chiếm quyền có thể dẫn tới vượt kiểm tra gateway. **Chặn direct access và kiểm tra quyền ở API là hai biện pháp bổ trợ**. Với thao tác thanh toán, API cần ràng buộc danh tính, hành động, tài nguyên và chống phát lại phù hợp; chỉ đóng cổng debug không đủ.

### Mẫu quyết định kiến trúc ngắn

> **ADR — Giới hạn điểm vào của Payment API**
>
> **Bối cảnh:** Bộ cài hiện công bố cả cổng nghiệp vụ và debugger, còn các route thử nghiệm vẫn tồn tại trong production.
>
> **Yêu cầu:** Internet chỉ truy cập các API thanh toán được duyệt qua HTTPS gateway; endpoint thử nghiệm/debug và listener debugger không hiện diện trên môi trường thực; DB chỉ phục vụ workload được phép.
>
> **Quyết định:** Loại route thử nghiệm khỏi artifact production; chỉ giữ listener API cần thiết; chuyển tiếp qua ingress được duyệt; áp dụng network policy và quyền workload tối thiểu; kiểm tra quyền tài nguyên tại Payment API.
>
> **Đánh đổi:** Khó chẩn đoán trực tiếp bằng debugger. Dùng log/metrics/tracing có phân quyền và quy trình hỗ trợ sự cố thích hợp.
>
> **Bằng chứng:** Bảng route và listener runtime, cấu hình ingress/network, kiểm thử từ client bên ngoài và workload nội bộ, test phân quyền, biên bản xác minh đường quản trị còn hoạt động.
>
> **Rủi ro còn lại:** Sai cấu hình network policy hoặc lỗi phân quyền tại API vẫn có thể xảy ra; cần kiểm soát thay đổi, giám sát sai lệch và chạy test hồi quy.

## 11. Duy trì trạng thái đóng sau khi triển khai

Đường vào dư thừa có thể xuất hiện trở lại khi nâng cấp framework, bật plugin, chuyển chart Helm, thêm port mapping hoặc khôi phục cấu hình cũ. Do đó cần biến chính sách “chỉ mở những gì cần” thành kiểm soát lặp lại:

1. **Danh sách cho phép:** lưu route, method, protocol, port, nguồn, đích và lý do sử dụng theo môi trường; đánh dấu rõ ngoại lệ có thời hạn.
2. **Kiểm tra cấu hình trước deploy:** review thay đổi ingress, LB listener, Service type, container port publishing, firewall/security group và debug flags.
3. **Kiểm tra runtime sau deploy:** so sánh route/listener/policy đang chạy với danh mục được duyệt; phát hiện port hoặc endpoint mới ngoài kế hoạch.
4. **Test hồi quy:** gọi các endpoint phải tắt từ bên ngoài lẫn mạng nội bộ; xác minh API cần thiết vẫn truy cập được với đúng quyền.
5. **Theo dõi sai lệch:** cảnh báo khi một port mới được mở ra Internet, endpoint admin được thêm hoặc network policy bị xóa/sửa ngoài quy trình.
6. **Chuẩn bị phục hồi:** lưu lại cấu hình dự kiến, có người chịu trách nhiệm và cách đưa hệ thống về trạng thái an toàn khi phát hiện thay đổi trái phép.

### Những lỗi đánh giá thường gặp

| Nhận định sai | Vấn đề thực tế | Cách sửa |
|---|---|---|
| “Không có nút trên UI nên endpoint đã tắt.” | Handler có thể gọi trực tiếp qua URL. | Gỡ/không đăng ký route, kiểm tra bảng route runtime. |
| “Dockerfile không `EXPOSE` port này nên không mở.” | Tiến trình vẫn có thể lắng nghe; port có thể được publish từ cấu hình chạy. | Kiểm tra listener và mapping thực tế. |
| “Dùng ClusterIP nghĩa là không Pod nào khác gọi được.” | ClusterIP thường vẫn truy cập được trong cụm nếu không có network policy phù hợp. | Dùng policy và kiểm thử theo nguồn thật. |
| “Gateway trả 404 nên backend không còn endpoint.” | Backend có thể tồn tại đường gọi trực tiếp khác. | Kiểm tra cấu hình router và gọi thử từ mạng nội bộ được ủy quyền. |
| “Chặn IP là đủ để bảo vệ admin API.” | IP hoặc workload nội bộ được phép có thể bị lợi dụng. | Bảo vệ bằng danh tính, phân quyền và audit. |
| “Đóng mọi port quản trị luôn tốt.” | Có thể mất health check, recovery hoặc đường vận hành bắt buộc. | Giữ phần cần thiết trong phạm vi tối thiểu, có owner và test. |
| “Đã tắt IPv4 là xong.” | Listener hoặc firewall IPv6 có thể vẫn mở. | Kiểm tra cả IPv4/IPv6 và mọi đường LB/NAT liên quan. |

## 12. Checklist review trước khi phát hành

- [ ] Có danh mục endpoint theo path/method hoặc RPC, cùng listener theo protocol/port/interface.
- [ ] Mỗi endpoint/port có mục đích, môi trường, chủ sở hữu và người/nguồn được phép truy cập.
- [ ] Endpoint thử nghiệm, debug, demo và quản trị không còn cần thiết đã được gỡ hoặc không đăng ký trong production.
- [ ] Không nhầm **ẩn UI/OpenAPI** với vô hiệu hóa route thực tế.
- [ ] Tiến trình, container và dịch vụ không cần thiết đã dừng; không còn listener debug/admin thừa.
- [ ] Cấu hình publish container, Kubernetes Service/Ingress, LB, firewall và security group chỉ mở kết nối cần thiết.
- [ ] Đã xem xét cả IPv4, IPv6, đường nội bộ, đường public và kênh quản trị.
- [ ] NetworkPolicy/kiểm soát mạng được hỗ trợ và thực sự có hiệu lực tại runtime.
- [ ] Những endpoint còn cần dùng có xác thực, phân quyền trên tài nguyên và kiểm tra đầu vào phù hợp.
- [ ] Test bên ngoài **và** nội bộ chứng minh không có đường gọi vòng qua gateway hay quyền ngoài phạm vi.
- [ ] Các endpoint cần thiết như API nghiệp vụ, health/metrics và đường vận hành vẫn hoạt động theo chính sách.
- [ ] Giá trị cấu hình thiếu hoặc sai không làm các tính năng nhạy cảm tự bật.
- [ ] Kết quả gồm bằng chứng route/listener/policy/kiểm thử, rủi ro còn lại, chủ sở hữu và phương án phục hồi.

**Ghi nhớ:** Tắt endpoint và port không sử dụng không chỉ là đóng vài cổng firewall. Đó là việc **loại bỏ khả năng không cần thiết tại nguồn**, rồi kiểm soát rõ ràng những đường vào hợp lệ qua ứng dụng, kết nối mạng và quyền truy cập. Một thiết kế mặc định an toàn cho biết **điểm vào nào tồn tại, ai có thể đến được, ai được thực hiện hành động nào và cách chứng minh trạng thái đó trước khi triển khai**.
