# Cô lập namespace, cổng mạng, tài khoản và vùng lưu trữ

Khi nhiều người hoặc nhiều pipeline cùng kiểm thử trên một môi trường, các lần chạy có thể tác động lẫn nhau. Một test tạo dữ liệu rồi xóa nhầm dữ liệu của test khác; hai mock server cùng chiếm một cổng; một tài khoản dùng chung bị thay đổi trạng thái; hoặc một worker đọc được file artifact của worker khác. Những lỗi này làm kết quả khó tái lập và thường tạo ra flaky test khó điều tra.

Trong vận hành kiểm thử, cô lập môi trường nghĩa là mỗi test run hoặc worker có ranh giới tài nguyên rõ ràng: namespace, mạng và cổng, danh tính/tài khoản, dữ liệu và vùng lưu trữ. Ranh giới cần được tạo trước khi chạy, kiểm tra khi sử dụng và thu hồi an toàn sau khi hoàn tất. Mức cô lập phải phù hợp với rủi ro, loại kiểm thử, khả năng của nền tảng và chi phí vận hành.

## 1. Mục tiêu và nguyên tắc cô lập

Một môi trường kiểm thử được cô lập tốt cần đáp ứng bốn mục tiêu:

1. **Không can thiệp chéo:** thao tác của một test run không làm thay đổi trạng thái mà test run khác đang sử dụng.
2. **Không truy cập vượt phạm vi:** test chỉ truy cập tài nguyên, tài khoản, dữ liệu và dịch vụ mà nó được cấp quyền.
3. **Có thể tái lập:** có thể xác định tài nguyên nào thuộc lần chạy nào, được tạo từ cấu hình nào và trạng thái ban đầu ra sao.
4. **Thu hồi có kiểm soát:** tài nguyên tạm được dọn sau khi chạy, không xóa nhầm tài nguyên dùng chung hoặc dữ liệu đang được điều tra.

Không phải lúc nào cũng cần tạo một cụm hạ tầng hoàn toàn riêng cho từng test. Có thể dùng chung nền tảng vật lý nhưng phân vùng bằng namespace, schema, tenant, account pool, prefix lưu trữ và chính sách mạng. Điều quan trọng là ranh giới phải thực thi được bằng nền tảng hoặc cơ chế kiểm soát, không chỉ dựa vào quy ước tên.

### 1.1. Xác định đơn vị cô lập

Chọn đơn vị cô lập trước khi thiết kế tài nguyên:

| Đơn vị | Phạm vi phù hợp | Ví dụ |
|---|---|---|
| Test case | Test có trạng thái thay đổi mạnh hoặc cần kiểm tra tranh chấp. | Một database/schema hoặc tenant riêng cho test tạo và xóa dữ liệu. |
| Worker | Các test chạy song song trên cùng một runner. | Thư mục artifact, cổng local, browser profile và account riêng cho mỗi worker. |
| Test run | Một pipeline hoặc một phiên kiểm thử của một nhánh/release. | Namespace Kubernetes, tenant, bucket/prefix hoặc database riêng theo run ID. |
| Nhóm test hoặc môi trường | Các test có thể chia sẻ dịch vụ nền nhưng cần tách quyền và dữ liệu. | Namespace QA theo team, account pool riêng theo suite. |
| Hệ thống/cluster | Kiểm thử có rủi ro cao hoặc cần xác minh tác động ở mức hạ tầng. | Cluster hoặc network segment riêng cho kiểm thử hiệu năng, bảo mật hay nâng cấp. |

Đơn vị càng nhỏ thì mức cô lập càng cao nhưng chi phí tạo, khởi tạo và dọn dẹp càng lớn. Đơn vị càng lớn thì tài nguyên dùng chung càng nhiều và nguy cơ can thiệp chéo càng cao. Hãy chọn theo loại dữ liệu, mức độ phá hủy của test, yêu cầu song song và tiêu chí của kế hoạch kiểm thử.

### 1.2. Tách định danh tài nguyên khỏi dữ liệu bí mật

Tên namespace, schema, account alias hoặc storage prefix nên được tạo từ định danh không nhạy cảm như project, run ID và worker ID. Không đưa token, email cá nhân, tên khách hàng hay nội dung nghiệp vụ vào tên tài nguyên.

Ví dụ quy ước tên:

```text
<project>-<environment>-<run-id>-<worker-id>
qa-payments-run1842-w03
```

Tên thực tế cần tuân theo giới hạn ký tự của nền tảng. Nếu tên dài, dùng phần rút gọn ổn định và hậu tố hash từ định danh run để tránh trùng. Không cắt chuỗi tùy tiện khiến hai run có cùng tên.

## 2. Cô lập namespace và tài nguyên ứng dụng

Namespace tạo ranh giới quản lý tài nguyên trong một nền tảng. Khái niệm này có thể là Kubernetes namespace, Docker project/network, cloud resource group, tenant, schema database hoặc namespace do ứng dụng cung cấp. Mỗi nền tảng có phạm vi bảo vệ khác nhau; tên namespace giống nhau không có nghĩa mức cô lập giống nhau.

### 2.1. Namespace theo test run hoặc worker

Với kiểm thử tích hợp hoặc hệ thống, tạo namespace theo test run giúp nhóm triển khai service, mock, queue và tài nguyên phụ trợ mà không xung đột với run khác. Nếu các test trong cùng run cần chạy song song và thay đổi cùng loại tài nguyên, có thể tạo namespace hoặc partition riêng theo worker.

Ví dụ cấu trúc:

```text
cluster-qa
  qa-payments-run1842
    api
    worker-01
    worker-02
  qa-orders-run1843
    api
    worker-01
```

Không nhất thiết phải tạo namespace riêng cho mọi test case. Có thể dùng chung namespace ở cấp run và phân tách dữ liệu, account, cổng hoặc storage prefix theo worker. Cần xác định rõ tài nguyên nào được chia sẻ có chủ đích và tài nguyên nào bắt buộc riêng.

### 2.2. Giới hạn quyền và quota trong namespace

Namespace chỉ có ý nghĩa khi quyền truy cập được giới hạn. Thiết lập Role/RoleBinding hoặc cơ chế IAM tương đương để job chỉ đọc/ghi tài nguyên trong namespace được cấp. Tránh cấp quyền quản trị cluster cho test runner nếu test không cần thao tác cấp cluster.

Đặt ResourceQuota và LimitRange phù hợp để một test run không tiêu thụ hết CPU, memory, số pod, volume hoặc service của môi trường dùng chung. Quota cũng giúp lỗi thiếu tài nguyên được phát hiện rõ ràng thay vì làm các run khác chậm hoặc thất bại khó giải thích.

Ví dụ ResourceQuota minh họa cho Kubernetes:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: test-run-quota
  namespace: qa-payments-run1842
spec:
  hard:
    requests.cpu: "4"
    requests.memory: 8Gi
    limits.cpu: "8"
    limits.memory: 16Gi
    pods: "20"
    persistentvolumeclaims: "5"
```

Các giá trị quota phải dựa trên năng lực cluster và kế hoạch tải. Đây là ví dụ cấu trúc, không phải ngưỡng mặc định cho mọi môi trường.

### 2.3. Gắn nhãn chủ sở hữu và thời hạn sống

Mọi tài nguyên tạm nên có metadata để nhận diện chủ sở hữu:

- `project` hoặc `service`.
- `environment`.
- `test-run-id` và `worker-id` nếu có.
- `created-by` hoặc pipeline identity.
- `created-at` và `expires-at`/TTL nếu nền tảng hỗ trợ.
- `purpose` hoặc suite name.

Những metadata này hỗ trợ tìm kiếm, giám sát quota, điều tra và cleanup. Không dùng nhãn để thay thế quyền truy cập; nhãn giúp quản lý, còn RBAC/IAM và policy mới thực thi giới hạn.

### 2.4. Tránh xung đột tài nguyên dùng chung

Namespace riêng không tự động cô lập các tài nguyên bên ngoài namespace. Ví dụ, hai service trong namespace khác nhau vẫn có thể ghi vào cùng database, bucket, queue hoặc hệ thống bên thứ ba. Lập danh sách phụ thuộc bên ngoài và chọn cơ chế phân tách tương ứng: database/schema riêng, queue riêng, tenant riêng hoặc account riêng.

Nếu phải dùng dịch vụ dùng chung, cần xác định dữ liệu được phân vùng bằng khóa nào, ai được quyền truy cập, cách cleanup và giới hạn concurrency. Một quy ước đặt tên trong payload không đủ nếu service không kiểm tra tenant hoặc quyền sở hữu.

## 3. Cô lập mạng và cổng kết nối

Mạng là một phần quan trọng của môi trường kiểm thử. Hai test run có thể dùng namespace khác nhau nhưng vẫn đụng cổng trên cùng host, gọi nhầm mock server hoặc truy cập dịch vụ không thuộc phạm vi.

### 3.1. Phân tách mạng và luồng truy cập

Xác định rõ các luồng cần thiết:

- Runner tới ứng dụng được kiểm thử.
- Ứng dụng tới database, cache, message broker và object storage.
- Ứng dụng tới mock server hoặc sandbox bên ngoài.
- Người vận hành tới dashboard, log và endpoint quản trị.
- Các service trong cùng test run giao tiếp với nhau.

Chỉ mở các luồng cần thiết. Có thể dùng network policy, security group, firewall hoặc service mesh policy để giới hạn ingress/egress. Với Kubernetes, NetworkPolicy cần được CNI hỗ trợ; chính sách chặn egress cũng phải cho phép DNS và các phụ thuộc đã được phê duyệt, nếu không pod có thể mất khả năng phân giải tên.

Ví dụ NetworkPolicy chỉ cho phép ingress từ pod mang nhãn runner trong cùng namespace:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-test-runner
  namespace: qa-payments-run1842
spec:
  podSelector:
    matchLabels:
      app: payment-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: test-runner
      ports:
        - protocol: TCP
          port: 8080
```

Chính sách minh họa này chỉ mô tả ingress. Cần bổ sung egress, DNS, service dependency và đường truy cập quản trị theo kiến trúc thực tế. Không áp dụng trực tiếp mà chưa kiểm tra tác động tới các luồng cần thiết.

### 3.2. Không cố định cổng local cho nhiều tiến trình

Khi mỗi worker khởi chạy mock server hoặc ứng dụng cục bộ, việc dùng cùng một cổng như `8080` hoặc `5000` dễ gây xung đột. Có ba cách phổ biến:

1. Yêu cầu hệ điều hành cấp cổng trống bằng cách bind cổng `0`, sau đó lấy cổng thực tế từ socket.
2. Dùng port range riêng cho từng worker và kiểm tra cổng trước khi khởi chạy.
3. Chạy service trong container/network riêng và dùng service discovery thay vì publish cùng cổng ra host.

Ví dụ Python lấy cổng trống:

```python
import socket


def reserve_ephemeral_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


port = reserve_ephemeral_port()
print(f"Use this port for the local test service: {port}")
```

Đoạn mã chỉ minh họa cách lấy một cổng đang trống tại thời điểm bind. Nếu đóng socket rồi mới khởi chạy server, có thể xảy ra race khi tiến trình khác chiếm cổng trước. Tốt nhất là để chính server bind cổng `0` và trả lại cổng đã bind, hoặc giữ socket mở và chuyển socket cho server nếu framework hỗ trợ.

### 3.3. Quản lý port mapping và service discovery

Trong container hoặc cluster, cổng bên trong container có thể giống nhau giữa các service nếu mỗi service có network namespace riêng. Xung đột thường xuất hiện khi nhiều tiến trình cùng publish một host port hoặc cùng bind trên host network.

Ưu tiên địa chỉ service nội bộ và DNS theo namespace. Nếu cần publish host port, hãy để runtime cấp cổng động và lưu mapping thực tế vào test run. Không suy ra port từ worker ID nếu chưa có cơ chế cấp phát và khóa chống trùng.

### 3.4. Tránh kết nối nhầm môi trường

Kiểm tra base URL, DNS, proxy và TLS certificate trước khi chạy. Có thể thêm bước preflight xác nhận endpoint thuộc profile đã chọn và nhận diện môi trường qua health/version endpoint. Với test phá hủy dữ liệu, cần có kiểm tra bảo vệ để từ chối endpoint production hoặc endpoint không nằm trong allowlist.

Không dựa vào tên host do người dùng nhập tự do. Hãy dùng profile môi trường được quản lý, danh sách endpoint được phép và quyền mạng tương ứng.

## 4. Cô lập tài khoản, danh tính và tenant

Tài khoản dùng chung là nguồn gây xung đột phổ biến. Một test đổi mật khẩu, khóa tài khoản, thay vai trò hoặc tạo session có thể làm test khác thất bại. Việc nhiều worker dùng cùng một tài khoản cũng có thể làm sai kết quả khi ứng dụng chỉ cho phép một session hoặc một giao dịch đang hoạt động.

### 4.1. Chọn mô hình tài khoản

Có thể sử dụng một trong các mô hình sau:

| Mô hình | Khi phù hợp | Điểm cần kiểm soát |
|---|---|---|
| Tài khoản riêng theo test run | Các test trong một run có thể chia sẻ trạng thái nhưng không được ảnh hưởng run khác. | Reset trạng thái sau run; giới hạn quyền theo môi trường. |
| Tài khoản riêng theo worker | Test chạy song song và có thao tác thay đổi trạng thái tài khoản. | Cấp phát pool, khóa/lease, cleanup và tránh cấp cùng tài khoản cho hai worker. |
| Tài khoản riêng theo test case | Test kiểm tra quyền, khóa tài khoản, đổi mật khẩu hoặc session độc lập. | Tạo nhanh, giới hạn số lượng và xóa/khôi phục sau test. |
| Tài khoản pool có lease | Tài khoản khởi tạo sẵn để giảm thời gian chuẩn bị. | Cấp phát nguyên tử, thời hạn lease, reset trạng thái và thu hồi khi worker lỗi. |
| Tenant riêng | Ứng dụng hỗ trợ phân tách dữ liệu và quyền theo tenant. | Xác minh mọi API/query đều kiểm tra tenant; không chỉ lọc ở giao diện. |

Tài khoản dùng chung chỉ phù hợp với test chỉ đọc hoặc các test có thể chứng minh không thay đổi trạng thái dùng chung. Không cho phép test phá hủy sử dụng một tài khoản dùng chung chỉ vì tiện chuẩn bị.

### 4.2. Cấp phát tài khoản bằng lease

Nếu có account pool, cần một cơ chế cấp phát nguyên tử. Worker yêu cầu một tài khoản, hệ thống đánh dấu tài khoản đang được giữ bởi run/worker cụ thể và trả thời điểm hết hạn lease. Khi test kết thúc, worker trả lại tài khoản; một job cleanup có thể thu hồi lease hết hạn nếu worker bị mất kết nối.

Thông tin lease nên gồm:

- Account ID hoặc alias không chứa credential.
- Run ID và worker ID đang sở hữu lease.
- Thời điểm bắt đầu và hết hạn.
- Vai trò/nhóm quyền được cấp.
- Trạng thái reset trước khi cấp và sau khi trả.
- Lịch sử cấp phát để điều tra xung đột.

Không lưu password hoặc token trong lease record. Credential nên được cấp qua secret manager theo account alias và quyền của job.

### 4.3. Kiểm tra quyền theo nguyên tắc tối thiểu

Tạo role phù hợp với mục tiêu test: người mua hàng, quản trị viên, nhân viên hỗ trợ hoặc service account. Mỗi test chỉ nên nhận quyền cần để xác minh hành vi. Tránh dùng một tài khoản admin cho toàn bộ test vì có thể che giấu lỗi phân quyền.

Với test authorization, cần xác minh cả trường hợp được phép và bị từ chối. Dữ liệu thuộc tenant A không được đọc hoặc sửa bởi tài khoản tenant B. Cần kiểm tra ở API hoặc lớp dữ liệu, không chỉ dựa trên việc giao diện không hiển thị dữ liệu.

### 4.4. Session, token và trạng thái xác thực

Cookie, refresh token, session ID và browser profile cũng là tài nguyên cần cô lập. Mỗi worker nên có context/profile riêng; không chia sẻ thư mục browser profile nếu framework không hỗ trợ đồng bộ an toàn. Khi trả tài khoản về pool, thu hồi session hoặc làm sạch token theo chính sách.

Không ghi credential vào test report. Log chỉ nên ghi account alias, role và trạng thái xác thực, ví dụ `account_alias=qa-buyer-03`, `role=buyer`, `authentication=success`.

## 5. Cô lập database, dữ liệu và vùng lưu trữ

Namespace và tài khoản riêng vẫn chưa đủ nếu nhiều test cùng đọc/ghi một database hoặc bucket. Cần phân vùng dữ liệu và quyền truy cập theo đơn vị cô lập.

### 5.1. Chọn cấp độ cô lập database

Các phương án thường gặp:

- **Database riêng:** mức cô lập cao, phù hợp với test migration, test phá hủy hoặc kiểm thử nhiều phiên bản schema; chi phí tạo và quản lý cao hơn.
- **Schema riêng:** phù hợp khi database engine hỗ trợ schema và quyền truy cập có thể giới hạn theo schema.
- **Tenant riêng:** phù hợp với ứng dụng multi-tenant khi mọi truy vấn và ràng buộc dữ liệu đều thực thi tenant boundary.
- **Bộ dữ liệu riêng theo run/worker:** phù hợp với test sử dụng chung database nhưng có thể gắn mọi record với run ID/worker ID.
- **Transaction rollback:** hữu ích cho test đồng bộ có thể chạy trong một transaction; không thay thế được khi test gọi dịch vụ ngoài, chạy async hoặc cần xác minh commit.

Chọn phương án theo hành vi đang kiểm thử. Test migration không thể được cô lập đầy đủ chỉ bằng một tenant nếu migration thay đổi schema chung. Test concurrency cũng không nên chạy trong transaction riêng nếu mục tiêu là quan sát tương tác commit giữa các session.

### 5.2. Đặt tên và sở hữu dữ liệu

Record, schema và fixture nên có liên kết với test run hoặc test case. Ví dụ, mã đơn hàng có thể chứa prefix kiểm thử và một ID duy nhất; bảng dữ liệu có thể có cột owner/run ID nếu mô hình cho phép.

Không chỉ dựa vào prefix để bảo vệ dữ liệu. Cleanup phải xác minh owner/run ID, môi trường và trạng thái tài nguyên trước khi xóa. Với dữ liệu dùng chung hoặc không xác định được chủ sở hữu, cần chuyển sang xử lý thủ công hoặc quy trình được phê duyệt.

### 5.3. Cô lập object storage và file artifact

Với object storage, có thể dùng bucket riêng theo run hoặc prefix riêng theo run/worker. Prefix riêng có chi phí thấp và dễ triển khai, nhưng chỉ hiệu quả khi IAM policy giới hạn quyền theo prefix và test không thể truy cập dữ liệu ngoài phạm vi.

Ví dụ cấu trúc:

```text
test-artifacts/
  qa/
    payments/
      run-1842/
        worker-01/
        worker-02/
      run-1843/
        worker-01/
```

Các file screenshot, trace, report và fixture cần được gắn run ID, worker ID, test ID và thời điểm. Nếu lưu dữ liệu nhạy cảm, cần mã hóa, giới hạn quyền đọc và đặt thời hạn lưu phù hợp. Không đưa file `.env`, secret dump hoặc dữ liệu production vào artifact.

### 5.4. Kiểm soát quyền đọc/ghi và cleanup

Tạo bucket/prefix hoặc file share với quyền tối thiểu. Worker chỉ được ghi vào vùng của mình; job tổng hợp báo cáo có thể được cấp quyền đọc các vùng thuộc run. Không cấp quyền xóa toàn bucket cho một worker chỉ để dọn file của chính nó.

Cleanup cần kiểm tra run ID, owner label và prefix chính xác. Trước khi xóa, xác nhận run đã kết thúc hoặc được đánh dấu hết hạn. Có thể giữ artifact của run thất bại trong thời gian điều tra rồi mới xóa theo TTL.

## 6. Vòng đời tạo, xác minh và thu hồi môi trường

Quản lý môi trường nên được xem là một vòng đời có trạng thái. Một test run chỉ bắt đầu khi tài nguyên đã được cấp và kiểm tra; cleanup chỉ bắt đầu khi biết run đã kết thúc hoặc có quyết định thu hồi.

### 6.1. Chuẩn bị môi trường

Trước khi chạy:

1. Nhận run ID, worker ID, environment profile và danh sách test cần thực thi.
2. Tạo namespace hoặc partition và gắn owner/TTL metadata.
3. Cấp network policy, service endpoint và cổng cần thiết.
4. Cấp account/tenant lease và secret reference theo quyền tối thiểu.
5. Tạo database/schema/dataset hoặc storage prefix.
6. Deploy service, mock và dependency cần thiết.
7. Chờ health check, kiểm tra version, quyền truy cập và kết nối.
8. Ghi snapshot tài nguyên đã cấp vào test run.

Các bước nên có tính idempotent: chạy lại không tạo nhiều tài nguyên trùng hoặc xóa nhầm tài nguyên đã tồn tại. Khi một bước thất bại, hệ thống phải biết tài nguyên nào đã tạo để cleanup đúng phạm vi.

### 6.2. Kiểm tra sẵn sàng và ranh giới

Health check chỉ xác nhận service có phản hồi; cần thêm kiểm tra cô lập:

- Runner chỉ truy cập namespace/service được cấp.
- Test run A không đọc hoặc ghi tài nguyên của run B.
- Hai worker không nhận cùng account lease hoặc storage prefix.
- Cổng được cấp đúng và không trùng với tiến trình khác.
- Network policy cho phép luồng cần thiết và chặn luồng ngoài phạm vi.
- Database, tenant và object storage áp dụng quyền đúng.
- Cleanup dry-run nhận diện đúng tài nguyên thuộc run.

Với kiểm thử bảo mật hoặc phân quyền, cần có test âm tính chứng minh truy cập ngoài phạm vi bị từ chối. Chỉ kiểm tra đường truy cập hợp lệ chưa chứng minh được ranh giới đã được thực thi.

### 6.3. Theo dõi trong khi chạy

Trong quá trình thực thi, ghi nhận tài nguyên và sự kiện quan trọng:

- Namespace, pod/service, runner và worker identity.
- Cổng và endpoint thực tế đã cấp.
- Account alias/lease ID và tenant ID không nhạy cảm.
- Database/schema hoặc dataset ID.
- Storage bucket/prefix và artifact ID.
- Thời điểm tạo, gia hạn lease, thay đổi trạng thái và cleanup.
- Lỗi quota, network denial, port conflict hoặc truy cập vượt phạm vi.

Không ghi credential, token, nội dung bí mật hoặc dữ liệu cá nhân vào sự kiện vận hành. Gắn các định danh tài nguyên với test run để điều tra được nguồn gây xung đột.

### 6.4. Thu hồi và dọn dẹp an toàn

Sau khi test hoàn tất:

1. Dừng tiến trình, job và service do run tạo.
2. Thu hồi account lease, session và credential tạm theo chính sách.
3. Xóa dữ liệu tạm hoặc khôi phục fixture về trạng thái sạch.
4. Xóa schema/database hoặc tenant tạm nếu đã được xác minh thuộc run.
5. Xóa namespace, network rule, volume và storage prefix do run sở hữu.
6. Giữ lại log/bằng chứng cần thiết theo thời hạn lưu.
7. Ghi trạng thái cleanup, tài nguyên còn sót và nguyên nhân nếu thất bại.

Không xóa tài nguyên chỉ vì tên của nó có chứa `test` hoặc `qa`. Cleanup phải kiểm tra owner/run ID, môi trường, trạng thái và quyền sở hữu. Với run đang được điều tra, có thể gia hạn TTL hoặc chuyển tài nguyên sang trạng thái `retained-for-investigation`.

## 7. Ví dụ triển khai cô lập cho một test run

Giả sử pipeline kiểm thử luồng thanh toán tạo hai worker song song. Mỗi run cần một namespace, hai account lease, hai vùng lưu artifact và endpoint sandbox dùng chung đã được phê duyệt.

### 7.1. Bản ghi kế hoạch tài nguyên

```yaml
test_run:
  id: "run-1842"
  environment: "qa"
  service: "payments"
  ttl_hours: 6

isolation:
  namespace: "qa-payments-run1842"
  network_profile: "qa-payments-test"
  workers:
    - id: "worker-01"
      account_lease: "lease-run1842-w01"
      storage_prefix: "qa/payments/run-1842/worker-01/"
    - id: "worker-02"
      account_lease: "lease-run1842-w02"
      storage_prefix: "qa/payments/run-1842/worker-02/"
  database:
    isolation: "schema-per-run"
    schema: "test_run_1842"
  external_services:
    payment_provider: "sandbox-profile-qa"

cleanup:
  retain_on_failure: true
  owner_label: "run-1842"
```

Đây là bản ghi mô tả kế hoạch, không chứa password hoặc token. Account lease và profile dịch vụ ngoài chỉ là định danh để hệ thống cấp credential theo quyền.

### 7.2. Thực thi hai worker

Worker 01 và worker 02 được cấp account khác nhau, schema dùng chung theo run nếu test không tranh chấp dữ liệu hoặc schema riêng theo worker nếu cần kiểm thử song song độc lập. Storage prefix luôn riêng theo worker. Mock server trên mỗi runner bind cổng động và đăng ký endpoint thực tế vào metadata worker.

Trước khi chạy, pipeline kiểm tra cả hai account lease khác nhau, prefix không trùng, schema tồn tại, namespace đúng và sandbox endpoint thuộc allowlist. Nếu một kiểm tra thất bại, run không chuyển sang trạng thái sẵn sàng.

### 7.3. Kết thúc run

Nếu cả hai worker thành công, pipeline thu thập artifact, thu hồi account lease, dọn schema và namespace theo chính sách. Nếu worker 02 thất bại và cần điều tra, có thể giữ prefix và log của worker 02 trong thời hạn đã định; tài nguyên không liên quan vẫn được dọn. Bản ghi cleanup phải cho biết phần nào đã xóa, phần nào được giữ và ai chịu trách nhiệm theo dõi.

## 8. Xử lý xung đột và sự cố cô lập

Khi phát hiện hai lần chạy tác động lẫn nhau, hãy xác định loại tài nguyên, chủ sở hữu và thời điểm xảy ra trước khi sửa test.

| Dấu hiệu | Nguyên nhân có thể có | Cách xử lý |
|---|---|---|
| Test thấy record do run khác tạo | Database/schema/tenant hoặc query không phân vùng. | Xác minh tenant boundary, thêm namespace dữ liệu và kiểm tra quyền ở API/data layer. |
| Một worker xóa file của worker khác | Storage path dùng chung hoặc cleanup quá rộng. | Phân prefix theo run/worker, giới hạn quyền xóa và xác minh owner trước cleanup. |
| Mock server không khởi động | Host port bị chiếm hoặc port mapping trùng. | Dùng dynamic port/service discovery; lưu mapping thực tế và dọn tiến trình cũ đúng chủ sở hữu. |
| Tài khoản bị đăng xuất hoặc đổi trạng thái | Nhiều test dùng chung account/session. | Dùng account lease riêng, profile browser riêng và reset session khi trả pool. |
| Run truy cập được dịch vụ ngoài phạm vi | Network policy hoặc IAM quá rộng. | Thu hẹp ingress/egress và quyền IAM; thêm negative test xác nhận truy cập bị từ chối. |
| Cleanup xóa nhầm tài nguyên | Không kiểm tra owner/run ID hoặc selector quá rộng. | Dừng cleanup tự động, khôi phục theo quy trình, bổ sung ownership validation và dry-run. |
| Tài nguyên tạm còn sót sau pipeline | Job bị hủy hoặc cleanup không chạy. | Dùng TTL/lease expiry và sweeper có kiểm tra owner, trạng thái và thời gian hết hạn. |
| Test flaky khi chạy song song | Tranh chấp dữ liệu, account, cổng hoặc storage. | So sánh resource ID theo worker, chạy kiểm tra xung đột và tăng mức cô lập phù hợp. |

Nếu phát hiện truy cập ngoài phạm vi hoặc cleanup có nguy cơ ảnh hưởng dữ liệu dùng chung, dừng các thao tác liên quan và báo người phụ trách môi trường. Không tiếp tục thử xóa hoặc sửa tài nguyên bằng lệnh diện rộng.

## 9. Tích hợp cô lập vào CI/CD

CI/CD nên tự động hóa việc cấp phát và thu hồi để mọi pipeline áp dụng cùng một quy tắc. Một pipeline mẫu có thể gồm:

```text
Resolve test plan and run ID
          |
          v
Provision namespace and network policy
          |
          v
Allocate account leases and storage prefixes
          |
          v
Provision database/schema and test data
          |
          v
Deploy services and wait for readiness
          |
          v
Verify isolation boundaries
          |
          v
Execute tests on workers
          |
          v
Collect logs and evidence
          |
          v
Release leases and clean owned resources
          |
          v
Record cleanup result and run status
```

### 9.1. Tạo tài nguyên theo định danh duy nhất

Pipeline cần tạo run ID không trùng và truyền ID đó qua mọi bước. Tài nguyên phải gắn label/metadata tương ứng. Nếu job retry, bước provision nên nhận diện tài nguyên đã tạo cho cùng run và tiếp tục an toàn thay vì tạo thêm hoặc xóa tài nguyên khác.

### 9.2. Dùng TTL và sweeper có kiểm soát

TTL giúp thu hồi tài nguyên khi pipeline bị hủy hoặc agent mất kết nối. Một sweeper định kỳ có thể tìm tài nguyên quá hạn, nhưng trước khi xóa cần xác minh:

- Tài nguyên thuộc đúng project và môi trường.
- Owner/run ID khớp với metadata.
- Run đã kết thúc hoặc lease thực sự hết hạn.
- Tài nguyên không ở trạng thái được giữ để điều tra.
- Không có phụ thuộc đang sử dụng tài nguyên đó.

Sweeper nên hỗ trợ chế độ dry-run, ghi danh sách tài nguyên dự kiến xóa và lưu audit record. Không dùng một câu lệnh xóa toàn bộ namespace có tiền tố `qa-` làm cleanup chung.

### 9.3. Bảo vệ cleanup khi pipeline lỗi

Đặt cleanup trong cơ chế luôn chạy sau job hoặc trong teardown handler, nhưng không giả định teardown luôn được thực thi. Cần có TTL, lease expiry và công cụ kiểm tra tài nguyên tồn đọng. Nếu cleanup thất bại, ghi rõ tài nguyên còn lại, owner và hành động tiếp theo; không báo run sạch hoàn toàn.

## 10. Bằng chứng và chỉ số theo dõi mức cô lập

Để chứng minh môi trường được cô lập, lưu metadata đủ để tái dựng ranh giới:

- Run ID, worker ID, environment profile và thời điểm.
- Namespace, network policy, service/port mapping và runner identity.
- Account lease ID, role/tenant alias và trạng thái reset.
- Database/schema/dataset ID và storage bucket/prefix.
- Owner labels, TTL/expiry và resource quota.
- Kết quả negative test về truy cập ngoài phạm vi.
- Cleanup status, tài nguyên còn sót và lý do giữ lại.
- Liên kết tới test run, log, evidence và defect liên quan.

Không lưu credential hoặc dữ liệu cá nhân để chứng minh cô lập. Dùng alias, ID nội bộ đã được phê duyệt và kết quả kiểm tra quyền.

Các chỉ số hữu ích:

- Tỷ lệ run provision thành công và thời gian chuẩn bị môi trường.
- Số xung đột cổng, account lease, namespace và storage prefix.
- Số lần test phát hiện dữ liệu thuộc run khác.
- Số lần truy cập ngoài phạm vi bị chặn hoặc được cho phép ngoài dự kiến.
- Tỷ lệ cleanup thành công và số tài nguyên tồn đọng quá TTL.
- Thời gian trung bình để thu hồi tài nguyên sau run.
- Tỷ lệ flaky test thay đổi theo mức concurrency hoặc mô hình cô lập.

Chỉ số cần được phân tích theo loại test và loại runner. Tỷ lệ cleanup thấp có thể đến từ job bị hủy, quyền không đủ hoặc TTL quá ngắn; không nên chỉ tăng TTL mà không tìm nguyên nhân.

## 11. Checklist trước khi cho phép chạy song song

- [ ] Đã xác định đơn vị cô lập: test case, worker, test run hay môi trường.
- [ ] Namespace/partition có tên duy nhất, owner, run ID và TTL.
- [ ] RBAC/IAM giới hạn quyền trong phạm vi được cấp.
- [ ] Resource quota và giới hạn concurrency phù hợp với năng lực nền tảng.
- [ ] Network policy chỉ mở luồng cần thiết; DNS và dependency được khai báo.
- [ ] Port được cấp động hoặc có cơ chế phân bổ và chống trùng.
- [ ] Endpoint được chọn từ profile được phê duyệt; có kiểm tra chống gọi nhầm môi trường.
- [ ] Account/session/tenant được cấp riêng hoặc có lease an toàn.
- [ ] Database/schema/dataset có phân vùng và quyền đọc/ghi rõ ràng.
- [ ] Storage prefix/workspace riêng theo run/worker; quyền xóa bị giới hạn.
- [ ] Test âm tính xác nhận không truy cập được tài nguyên ngoài phạm vi.
- [ ] Cleanup xác minh owner/run ID và có cơ chế TTL/sweeper dự phòng.
- [ ] Artifact cần giữ để điều tra có thời hạn và quyền truy cập phù hợp.
- [ ] Metadata tài nguyên được liên kết với test run và kết quả thực thi.

Nếu một điều kiện thiết yếu chưa đạt, không đưa phần test bị ảnh hưởng vào chạy song song. Có thể chạy tuần tự trong một môi trường đã được kiểm soát nếu kế hoạch cho phép và rủi ro được ghi nhận.

## 12. Duy trì ranh giới cô lập theo thời gian

Ranh giới cô lập có thể bị suy yếu khi ứng dụng thêm service, pipeline thêm worker, quyền IAM thay đổi hoặc một nhóm tái sử dụng tài khoản và bucket cũ. Vì vậy, cần rà soát định kỳ danh mục tài nguyên, network policy, quyền tài khoản, database grant, storage policy và cleanup job.

Khi thêm test mới, người viết cần khai báo tài nguyên mà test tạo hoặc thay đổi, mức cô lập cần thiết, dữ liệu đầu vào, hậu điều kiện và cách cleanup. Khi một test trở nên flaky chỉ dưới tải song song, hãy kiểm tra xung đột tài nguyên trước khi tăng retry. Với thay đổi kiến trúc, cập nhật sơ đồ phụ thuộc và kiểm tra lại các ranh giới liên quan.

Một môi trường kiểm thử đáng tin cậy không chỉ có service khỏe và dữ liệu sẵn sàng. Nó còn phải bảo đảm mỗi lần chạy có vùng hoạt động, danh tính, kết nối và lưu trữ thuộc quyền kiểm soát của mình; mọi tương tác ngoài phạm vi đều được giới hạn, ghi nhận và có thể điều tra. Đó là nền tảng để chạy song song, tái lập kết quả và bảo trì test suite ổn định trong CI/CD.
