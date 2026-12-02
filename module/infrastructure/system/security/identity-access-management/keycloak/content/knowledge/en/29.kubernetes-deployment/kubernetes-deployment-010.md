# Rolling update theo điều kiện tương thích được xác minh

Rolling update thay thế dần các Pod để hệ thống còn năng lực phục vụ trong lúc cập nhật. Với Keycloak, khoảng chuyển tiếp có thể tồn tại đồng thời các node dùng image, cấu hình hoặc phiên bản khác nhau. Chúng cùng tham gia vào đường đăng nhập, trạng thái phiên, cache và database. Vì vậy, khả năng Kubernetes thay Pod lần lượt chưa đủ để kết luận các node đó được phép cùng hoạt động.

Bài học này xây dựng cách quyết định rolling update dựa trên bằng chứng của đúng thay đổi nguồn và đích. Người vận hành cần xác minh phạm vi hỗ trợ của phiên bản, chạy cơ chế kiểm tra tương thích phù hợp, kiểm chứng hành vi khi node cũ và mới cùng tồn tại, rồi mới chọn chiến lược triển khai. Khi điều kiện không đáp ứng, kế hoạch phải chuyển sang phương án cập nhật có gián đoạn được chuẩn bị rõ ràng.

Các manifest, lệnh và số đo dưới đây phục vụ thiết kế và thực hành. Chúng không đại diện cho một hệ thống đã được kiểm thử. Cần đối chiếu tài liệu của phiên bản Keycloak, Operator, Kubernetes, database và cache thực tế trước khi sử dụng.

## 1. Phân biệt rolling update, rolling restart và mục tiêu liên tục dịch vụ

Ba khái niệm thường bị dùng thay cho nhau:

| Khái niệm | Điều thực sự xảy ra | Điều vẫn phải chứng minh |
| --- | --- | --- |
| Rolling restart | Thay lần lượt tiến trình hoặc Pod với bộ phần mềm dự kiến không đổi | Cấu hình thực tế có bị trôi và quá trình dừng có đúng không |
| Rolling update | Thay lần lượt Pod để áp dụng một thay đổi | Node cũ và mới có tương thích khi cùng tồn tại không |
| Liên tục dịch vụ | Các luồng nghiệp vụ đáp ứng mục tiêu trong khoảng thay đổi | Lỗi, độ trễ, phiên và năng lực có đạt tiêu chí không |

Ví dụ, Kubernetes có thể lần lượt thay hết ba Pod và báo rollout hoàn tất. Tuy nhiên, một theme mới bị thiếu tài nguyên tĩnh có thể làm người dùng không hoàn thành MFA. Một cấu hình proxy mới có thể làm redirect sai chỉ ở node mới. Cả hai trường hợp đều cho thấy tiến độ cập nhật workload và chất lượng nghiệp vụ là các bằng chứng khác nhau.

Khoảng hỗn hợp node cũ và mới là phần cần thiết kế riêng. Một Pod mới phải có khả năng tham gia hệ thống khi vẫn còn Pod cũ; trạng thái do một phía ghi phải được phía cần đọc xử lý đúng trong phạm vi được hỗ trợ. Nếu không chứng minh được điều đó, chia nhỏ thao tác thay Pod không làm thay đổi bản chất không tương thích.

Mục tiêu “không gián đoạn” cũng cần gắn với phạm vi: đăng nhập mới, refresh token, logout, quản trị, SAML, broker hay extension nào. Không nên dùng một lần mở trang đăng nhập thành công để đại diện cho tất cả.

## 2. Cố định danh tính của nguồn và đích trước khi đánh giá

Một kết luận tương thích chỉ có nghĩa đối với bộ đầu vào đã được kiểm tra. Nếu tag image trỏ sang nội dung khác sau khi kiểm tra, kết luận cũ không còn mô tả chính xác thứ sẽ triển khai.

Hồ sơ thay đổi nên ghi ít nhất:

| Thành phần | Bằng chứng nhận diện |
| --- | --- |
| Keycloak nguồn và đích | Phiên bản đầy đủ, image reference và digest thực tế |
| Image tùy biến | Bản build, provider, theme và nội dung liên quan |
| Cấu hình server | Giá trị hiệu lực từ file, biến môi trường và CLI |
| Feature | Tên, phiên bản feature và trạng thái bật/tắt |
| Nội dung mount | Bản cấu hình cache, trust material và các file cần thiết |
| Hạ tầng dữ liệu | Database, schema, cache từ xa và topology đang dùng |
| Cơ chế triển khai | Operator/CRD hoặc workload tự quản lý và phiên bản của chúng |
| Quy trình phục hồi | Artifact cũ, bản sao lưu và bằng chứng thử khôi phục phù hợp |

Không ghi giá trị bí mật vào hồ sơ chia sẻ. Với Secret hoặc tài liệu nhạy cảm, lưu định danh phiên bản trong hệ thống quản lý được bảo vệ và bằng chứng rằng hai môi trường dùng đúng phiên bản. Không băm mật khẩu yếu rồi công khai hash như một cách thay thế bảo vệ bí mật.

“Chỉ đổi image” có thể bao gồm thay đổi provider, hệ điều hành nền, feature đã build hoặc file cache. “Chỉ đổi ConfigMap” có thể thay đổi một nội dung không xuất hiện trong tên file. Vì vậy, cần xem sự khác biệt về nội dung và cấu hình hiệu lực, thay vì chỉ so sánh vài trường YAML.

Trong một lần triển khai, nên giới hạn thay đổi độc lập. Nếu đồng thời nâng Keycloak, thay cache transport, đổi proxy và xoay thông tin truy cập database, việc tìm nguyên nhân khi lỗi sẽ khó hơn nhiều và kết quả kiểm chứng từng thay đổi không tự cộng lại thành bảo đảm cho tổ hợp đó.

## 3. Xác định phạm vi phiên bản được hỗ trợ

Tài liệu nâng cấp hiện hành nêu hỗ trợ rolling update bản vá từ Keycloak `26.6.0`. Cần phân biệt cập nhật sang bản vá mới hơn trong cùng nhánh `major.minor` với nâng minor hoặc major; các nâng cấp không hỗ trợ rolling yêu cầu dừng node cũ theo hướng dẫn nâng cấp. Xem [Upgrading Guide](https://www.keycloak.org/docs/latest/upgrading/index.html).

Không biến quy tắc này thành giả định “mọi thay đổi trong cùng minor đều an toàn”. Feature, cấu hình và image còn là đầu vào của quyết định. Một bản vá không tạo quyền bỏ qua migration notes, known issues hoặc điều kiện vận hành của hệ thống.

Có thể lập bảng quyết định sơ bộ như sau:

| Thay đổi dự kiến | Bước tiếp theo |
| --- | --- |
| Cùng phiên bản Keycloak, đổi artifact hoặc cấu hình | Kiểm tra tương thích và kiểm chứng tác động thực tế |
| Lên bản vá mới hơn cùng `major.minor`, trong phạm vi hỗ trợ | Kiểm tra đúng cặp nguồn/đích và các điều kiện còn lại |
| Nâng minor hoặc major không được hỗ trợ rolling | Chuẩn bị cập nhật có dừng theo tài liệu tương ứng |
| Hạ phiên bản hoặc quay về image cũ | Đánh giá riêng đường quay lui và trạng thái dữ liệu |
| Không xác định được phiên bản hoặc nội dung | Dừng quyết định triển khai cho đến khi xác định được |

Các tài liệu cũ có thể mô tả feature rolling update ở trạng thái hoặc phiên bản khác. Không thêm cờ preview từ một hướng dẫn lịch sử vào image mới mà chưa đối chiếu. Danh sách feature và mặc định phải tra theo bản đang dùng; xem [Enabling and disabling features](https://www.keycloak.org/server/features).

Phạm vi chức năng được hỗ trợ cũng cần đọc chính xác. Không suy từ một cam kết cho OIDC sang mọi giao thức và extension tùy biến. Với SAML, federation, broker, MFA và các tích hợp đang sử dụng, cần hồ sơ hỗ trợ và bằng chứng thử tương ứng trước khi đưa chúng vào cam kết liên tục dịch vụ.

## 4. Xem tương thích như một tập điều kiện của cả hệ thống

Để lập kế hoạch kiểm chứng, có thể chia câu hỏi thành các nhóm:

| Nhóm | Câu hỏi cần có câu trả lời |
| --- | --- |
| Database | Node cũ và mới có được phép dùng cùng trạng thái dữ liệu trong giai đoạn chuyển tiếp không? |
| Cluster và cache | Hai phía có khám phá nhau, trao đổi và xử lý trạng thái theo topology được hỗ trợ không? |
| Feature | Có thay đổi cách lưu hoặc diễn giải trạng thái mà hai phía cần dùng chung không? |
| Provider và theme | Hành vi đăng nhập và tài nguyên phía trình duyệt có làm việc khi yêu cầu đổi node không? |
| Proxy và giao thức | Issuer, hostname, cookie, redirect và TLS có nhất quán với ứng dụng không? |
| Năng lực | Phần hệ thống còn phục vụ có đủ tải khi một Pod dừng hoặc đang làm nóng không? |

Keycloak sử dụng cache cho nhiều loại dữ liệu, trong đó trạng thái của quá trình xác thực và thông tin phiên có vai trò khác nhau. Do đó, việc phiên người dùng được lưu bền không tự chứng minh mọi luồng đang đăng nhập sẽ không bị ảnh hưởng khi đổi node. Mô hình cache được trình bày trong [Configuring distributed caches](https://www.keycloak.org/server/caching).

Một thay đổi tên database, schema hoặc hệ thống cache có thể tạo ra các nhóm node không cùng nhìn vào trạng thái dự kiến. Điều cần kiểm chứng là quan hệ đọc/ghi thực tế, không chỉ việc từng Pod mở được cổng HTTP.

Tương tự, cùng tên file cấu hình không có nghĩa cùng nội dung. Nếu `/opt/keycloak/conf/cache-custom.xml` được thay nội dung tại cùng đường dẫn, hồ sơ thay đổi phải nhìn thấy sự khác biệt đó. Bằng chứng từ công cụ tự động cần được bổ sung bằng kiểm tra những nội dung mà công cụ không đánh giá đầy đủ.

Các câu hỏi trong bảng là khung phân tích vận hành. Chúng không tự định nghĩa thêm một cấu hình được Keycloak hỗ trợ; phạm vi hỗ trợ vẫn phải lấy từ tài liệu và kiểm tra của đúng phiên bản.

## 5. Dùng công cụ kiểm tra tương thích đúng đầu vào

Keycloak cung cấp lệnh `update-compatibility`: tạo metadata bằng bản nguồn với cấu hình nguồn đầy đủ, rồi dùng bản đích với cấu hình đích để kiểm tra. Khi dùng image tối ưu phù hợp, các lệnh minh họa là:

```bash
# Chạy trong môi trường tái hiện đúng image và cấu hình nguồn.
/opt/keycloak/bin/kc.sh update-compatibility metadata \
  --optimized --file=/work/compatibility/source.json

# Chạy trong môi trường tái hiện đúng image và cấu hình đích.
/opt/keycloak/bin/kc.sh update-compatibility check \
  --optimized --file=/work/compatibility/source.json
```

Mã thoát hiện hành: `0` cho phép rolling; `1` lỗi bất ngờ; `2` CLI không hợp lệ; `3` cần recreate; `4` feature rolling update bị tắt. Tự động hóa phải dùng mã thoát, không phân tích cấu trúc JSON nội bộ. Công cụ không kiểm tra đầy đủ nội dung file cache; phải xem xét và thử riêng. Xem [Checking if rolling updates are possible](https://www.keycloak.org/server/update-compatibility).

Hai lệnh phải chạy trong hai ngữ cảnh đúng. Tạo metadata bằng image đích rồi so với chính image đích sẽ không trả lời câu hỏi nguồn sang đích. Chạy bằng image đúng nhưng bỏ các biến môi trường hoặc file mount đang có hiệu lực cũng không mô tả đúng hệ thống.

Nên chạy trong môi trường hoặc Job kiểm tra được tách khỏi thư mục cài đặt đang phục vụ. Với chế độ không tối ưu, lệnh có thể kéo theo bước build; không dùng một lần thử kiểm tra để vô tình sửa nội dung cho lần khởi động tiếp theo của server đang vận hành. Trước khi dùng `--optimized`, phải bảo đảm image thật sự đã được build với bộ tùy chọn tương ứng.

Metadata và đầu ra lệnh cần có quyền truy cập, thời gian lưu và chính sách log phù hợp. Không mặc định rằng chúng được phép công khai; tránh để pipeline in cấu hình và dữ liệu nhạy cảm vào log mà nhiều người có thể đọc.

## 6. Thiết kế cổng kiểm tra của pipeline

Pipeline cần tách ba loại kết quả: đủ cơ sở đi tiếp, đã xác định cần chiến lược khác và chưa đánh giá được. Hai loại sau có hành động khác nhau.

Ví dụ xử lý mã thoát trong một shell kiểm tra độc lập:

```bash
if /opt/keycloak/bin/kc.sh update-compatibility check \
     --optimized --file=/work/compatibility/source.json; then
  compatibility_result=0
else
  compatibility_result=$?
fi

case "$compatibility_result" in
  0)
    echo "Compatibility gate passed; continue required validation."
    ;;
  3|4)
    echo "Rolling update gate did not pass; use the reviewed alternative plan."
    exit "$compatibility_result"
    ;;
  *)
    echo "Compatibility assessment failed; investigate before deployment."
    exit "$compatibility_result"
    ;;
esac
```

Đoạn này chỉ quyết định kết quả bước kiểm tra, không triển khai. Cấu hình đích cần được cung cấp bằng cơ chế đã chuẩn bị; không thêm mật khẩu trực tiếp vào câu lệnh. Chính sách bảo vệ log vẫn áp dụng vì công cụ có thể phát sinh đầu ra ngoài các dòng thông báo của script.

Lỗi metadata bị thiếu không chứng minh rằng recreate là cần thiết hoặc rolling là an toàn. CLI sai cũng không phải lý do bật một tùy chọn bất kỳ để ép kết quả. Cần sửa việc đánh giá rồi chạy lại với đúng đầu vào.

Một mô hình cổng triển khai có thể là:

```text
Cho phép kế hoạch rolling tiếp tục khi:
  phạm vi phiên bản được hỗ trợ
  AND metadata phản ánh đúng baseline đang triển khai
  AND kiểm tra nguồn/đích thành công
  AND thử nghiệm phù hợp đã đạt
  AND năng lực và đường dừng đã xác nhận
  AND phương án xử lý thất bại đã được chuẩn bị
```

Đây là chính sách thiết kế pipeline, không phải một cờ cấu hình có sẵn của Keycloak. Metadata baseline chỉ nên được thay bằng trạng thái đích sau khi triển khai hoàn tất và được xác nhận. Nếu ghi đè baseline ngay khi build xong, lần cập nhật sau có thể so với một trạng thái chưa từng chạy thành công.

## 7. Chọn chiến lược Operator với hiểu biết về gián đoạn

Keycloak Operator có ba lựa chọn cập nhật:

| Giá trị | Ý nghĩa chính |
| --- | --- |
| `RecreateOnImageChange` | Mặc định; đổi tên hoặc tag image dẫn tới recreate |
| `Auto` | Đánh giá và chọn rolling hoặc recreate theo tương thích |
| `Explicit` | Giữ `revision` thì rolling; thay `revision` thì recreate |

`Auto` sử dụng Job kiểm tra; nó có thể quyết định recreate và gây gián đoạn. `Explicit` chuyển trách nhiệm quyết định sang người vận hành, không chứng minh tính tương thích. Điều kiện `RecreateUpdateUsed` phản ánh chiến lược đã dùng. Xem [Avoiding downtime with rolling updates](https://www.keycloak.org/operator/rolling-updates).

Đoạn CR minh họa cho một kế hoạch đã chọn `Auto`:

```yaml
apiVersion: k8s.keycloak.org/v2beta1
kind: Keycloak
metadata:
  name: identity
spec:
  instances: 3
  image: registry.example.invalid/identity/keycloak:approved-release
  update:
    strategy: Auto
```

CR chưa đầy đủ để triển khai. Database, hostname, TLS và các phần khác phải được cấu hình theo môi trường. Chuẩn bị CR và các phụ thuộc được mô tả trong [Basic Keycloak deployment](https://www.keycloak.org/operator/basic-deployment).

Trước khi thay CR sản xuất, đội vận hành phải biết nếu `Auto` chọn recreate thì thời điểm đó có chấp nhận được không. Kết quả kiểm tra từ môi trường thử phải dùng đúng nguồn/đích và những đầu vào quan trọng của sản xuất. Không để một chiến lược có khả năng gây dừng trở thành thay đổi bất ngờ giữa giờ cao điểm.

Nếu có `unsupported.podTemplate`, Secret, ConfigMap hoặc Volume được đưa vào bằng cách tùy biến, phải kiểm tra Job đánh giá có tái hiện đủ môi trường hay không. Không coi trạng thái tự động là bằng chứng bao quát các phần không được mô hình hóa đầy đủ.

Khi dùng `Explicit`, `revision` nên là định danh của một nhóm thay đổi mà đội vận hành đã đánh giá, không phải số tăng tự động không có ý nghĩa. Cũng cần xét việc Operator được nâng tự động: cùng CR nhưng controller khác có thể tạo hành vi triển khai khác. Không sửa trực tiếp StatefulSet do Operator sở hữu để lách quyết định của controller.

## 8. Với workload tự quản lý, chọn cơ chế Kubernetes phù hợp

Đối với Deployment tự quản lý, có thể đặt giới hạn thay Pod như sau:

```yaml
spec:
  replicas: 3
  minReadySeconds: 30
  progressDeadlineSeconds: 900
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
```

`maxUnavailable` giới hạn phần không sẵn sàng trong cập nhật; `maxSurge` cho phép thêm Pod ngoài số mong muốn. `minReadySeconds` tạo khoảng Ready trước khi tính available. Hết `progressDeadlineSeconds` chỉ báo tiến độ bị kẹt, không tự phục hồi dữ liệu hay tự rollback. Xem [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).

Các con số trên là minh họa. Chúng chỉ có ích nếu cụm đặt thêm được Pod, quota cho phép, database chịu được kết nối tăng và health phản ánh đúng khả năng phục vụ. `maxUnavailable: 0` không cam kết rằng không có lỗi yêu cầu hoặc không có lỗi node trong suốt triển khai.

StatefulSet có cơ chế khác. Với rolling update thông thường, các Pod được cập nhật theo ordinal giảm dần và chờ Pod cập nhật Running/Ready trước khi tiến tiếp. Trường partition có thể giữ lại một phần ordinal ở bản cũ để chia giai đoạn. Xem [StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/).

Ví dụ với ba Pod ordinal `0`, `1`, `2`, partition `2` có thể dùng cho giai đoạn cập nhật Pod `2` trước trong một StatefulSet tự quản lý đã được đánh giá. Partition không làm cho hai cấu hình không tương thích trở thành tương thích. Những trường nâng cao còn phụ thuộc phiên bản Kubernetes; không sao chép tùy chọn của Deployment sang StatefulSet theo tên tương tự.

Với workload do Operator tạo, phải dùng điểm mở rộng được hỗ trợ và xác nhận hành vi reconcile. Một kế hoạch chia giai đoạn bằng sửa trực tiếp workload có thể bị Operator hoàn nguyên hoặc điều chỉnh ngoài dự kiến.

## 9. Xác minh readiness, graceful shutdown và năng lực dự phòng

Readiness quyết định khả năng nhận lưu lượng, còn startup không đại diện cho mọi mốc sẵn sàng nghiệp vụ. Keycloak có thể mở health trong lúc tiếp tục khởi tạo, vì vậy cần dùng `/health/ready` đúng mục đích. Bật health và kiểm tra đường quản lý theo [Tracking instance status with health checks](https://www.keycloak.org/observability/health).

Trước rollout, cần chứng minh load balancer thực sự ngừng gửi yêu cầu mới đến Pod bị rút, thay vì chỉ chứng minh kubelet đọc được endpoint. Đồng thời phải quan sát yêu cầu đang chạy, kết nối keepalive và thời gian cập nhật danh sách đích ở tầng proxy.

Nếu có script entrypoint tùy biến, Keycloak cần nhận được tín hiệu dừng. Tài liệu container yêu cầu sử dụng `exec` để tiến trình nhận tín hiệu và có thể shutdown đúng cách; xem [Running Keycloak in a container](https://www.keycloak.org/server/containers).

Về năng lực, giả sử mỗi Pod đã được thử ở mức 90 yêu cầu đại diện mỗi giây, trong khi tải cao điểm dự kiến là 150. Khi còn hai Pod, tổng năng lực đo được là 180 với điều kiện workload và phụ thuộc tương đương. Khoảng dư 30 không bảo đảm đủ cho mọi biến động; còn phải xét lỗi một Pod khác, tải lệch, thời gian làm nóng và chi phí đồng bộ trạng thái.

Nếu mỗi Pod có thể mở tối đa 40 kết nối database, ba Pod tương ứng tới 120; một Pod surge có thể đưa dự trù lên 160, chưa kể client khác và công việc kiểm tra. Đây là phép tính dung lượng minh họa. Thực tế phải tính các pool và thành phần thật sự tồn tại, cùng khoảng Pod đang kết thúc còn giữ tài nguyên.

PDB không thay thế cấu hình rollout của workload controller và không ngăn lỗi hạ tầng. Giới hạn này được nêu trong [Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/). Cần phối hợp để tránh đồng thời rollout ứng dụng và drain node ngoài dự kiến.

## 10. Thử nghiệm giai đoạn có cả node cũ và mới

Chạy bản đích một mình thành công chưa đủ. Môi trường thử cần tái hiện đúng khoảng chuyển tiếp dự kiến, với tải và tập chức năng đại diện. Không dùng cơ sở dữ liệu sản xuất để làm một thử nghiệm không được lập kế hoạch.

Ma trận kiểm chứng có thể gồm:

| Luồng | Cách tạo bằng chứng |
| --- | --- |
| Đăng nhập OIDC mới | Tạo yêu cầu trước và trong khi thay Pod; xác nhận callback, issuer và token |
| Refresh token | Dùng phiên bắt đầu trước rollout và refresh trong khoảng hỗn hợp |
| Logout | Xác nhận kết quả ở các client dùng chức năng liên quan |
| MFA hoặc required action | Thử chuyển tiếp giữa các bước xác thực khi node thay đổi |
| Identity brokering | Bắt đầu trước rollout, callback trong khoảng hỗn hợp và sau rollout |
| SAML nếu dùng | Kiểm tra các luồng thực tế và phạm vi hỗ trợ riêng |
| Federation hoặc extension | Thử đường đọc, ghi và lỗi phụ thuộc có liên quan |
| Theme, Account Console và Admin UI | Mở trước cập nhật rồi tiếp tục điều hướng trong và sau cập nhật |
| Thay đổi cấu hình realm thử nghiệm | Xác nhận các node nhìn thấy trạng thái theo thiết kế |

Trong môi trường thử, cần có cách biết yêu cầu đã đi qua node nào mà không ghi token hoặc cookie nhạy cảm vào log. Có thể dùng trace và metadata hạ tầng được kiểm soát. Không tạo một header công khai làm lộ chi tiết nội bộ chỉ để tiện quan sát.

Sticky session có thể giảm việc trình duyệt đổi node, nhưng không loại bỏ nhu cầu thử failover. Khi node cũ bị dừng, yêu cầu cuối cùng vẫn phải sang phần hệ thống còn lại. Cũng không dùng affinity để che một lỗi tương thích mà cấu hình thực tế cần hỗ trợ khi node biến mất.

Tiêu chí thành công cần kiểm tra cả quyền truy cập. Token vẫn được cấp không đủ nếu role, group hoặc claim bị xử lý sai. Một lỗi làm người dùng bị từ chối sai và một lỗi làm cấp quyền quá mức có tác động khác nhau; cả hai đều cần được phát hiện trong luồng thử phù hợp.

## 11. Thực hiện rollout theo các mốc có thể dừng

Một runbook có thể tổ chức thành chuỗi sau:

1. Xác nhận baseline đang chạy khớp hồ sơ và không có sự cố nền làm sai số đo.
2. Hoàn thành đánh giá tương thích, thử nghiệm và phương án phục hồi cho đúng artifact đích.
3. Kiểm tra năng lực, backup cần thiết, quyền thao tác và cơ chế triển khai sở hữu workload.
4. Áp dụng thay đổi tại nguồn quản lý đã chọn, theo phạm vi và cửa sổ vận hành được chuẩn bị.
5. Quan sát Pod hoặc nhóm đầu tiên, đường định tuyến và các luồng nghiệp vụ đại diện.
6. Chỉ tiến tiếp khi các tiêu chí đã đặt đạt trong khoảng quan sát phù hợp.
7. Xác nhận toàn cụm ở trạng thái đích, rồi quan sát thêm các luồng có chu kỳ dài hơn.

Không phải controller nào cũng dừng sau Pod đầu để chờ phê duyệt thủ công. Nếu cần giai đoạn canary hoặc khoảng quan sát dài, cơ chế điều phối phải được thiết kế trước và phù hợp với quyền sở hữu workload. Chỉ viết “kiểm tra Pod đầu” trong runbook không ngăn controller tiếp tục chạy.

Các điều kiện dừng nên được định nghĩa trước, chẳng hạn lỗi đăng nhập vượt ngưỡng so với baseline, refresh lỗi bất thường, node mới không tham gia cụm, database quá tải, Ready dao động hoặc phát hiện bất thường phân quyền. Ngưỡng số phải gắn với SLO và độ nhiễu đã đo; không chọn một tỷ lệ tùy ý cho mọi hệ thống.

Ví dụ, nếu bình thường có lỗi nhập sai mật khẩu, tỷ lệ lỗi đăng nhập tổng hợp có thể không phản ánh lỗi phát hành. Cần tách lỗi nghiệp vụ dự kiến, lỗi client và lỗi hệ thống. Ngược lại, không loại bỏ toàn bộ lỗi xác thực khỏi chỉ số vì có thể bỏ qua một regression thật.

Khi gặp điều kiện dừng, ưu tiên ngăn thay đổi lan rộng theo cơ chế đã chuẩn bị, giữ bằng chứng và đánh giá trạng thái hiện tại. Không tự động khởi động lại toàn bộ Pod còn tốt chỉ để làm các node đồng nhất nhanh hơn.

## 12. Quan sát cả controller và trải nghiệm người dùng

Các lệnh dưới đây là ví dụ đọc trạng thái; thay tên tài nguyên và namespace theo hệ thống. Không phải mọi loại workload đều tồn tại cùng lúc.

```bash
kubectl get keycloaks.k8s.keycloak.org identity -n identity -o yaml
kubectl get pods -n identity -l app=keycloak -o wide
kubectl get statefulset -n identity keycloak -o yaml
kubectl get deployment -n identity keycloak -o yaml
kubectl get events -n identity --sort-by=.metadata.creationTimestamp
kubectl get endpointslice -n identity \
  -l kubernetes.io/service-name=keycloak -o yaml
kubectl logs -n identity keycloak-0 -c keycloak --timestamps
```

Với Deployment tự quản lý, `kubectl rollout status deployment/keycloak -n identity` theo dõi tiến độ Kubernetes. Với StatefulSet, dùng đúng loại tài nguyên tương ứng. Trạng thái hoàn tất không thay thế kết quả kiểm tra nghiệp vụ và không phải xác nhận khả năng quay lui.

Một bảng quan sát nên có các lớp sau:

| Lớp | Tín hiệu cần theo dõi |
| --- | --- |
| Controller | Chiến lược đã chọn, revision, tiến độ và lý do bị chặn |
| Pod | Image thực tế, Ready, restart, thời gian khởi tạo và kết thúc |
| Cluster | Thành viên dự kiến và lỗi liên quan đến trao đổi trạng thái |
| Database | Độ trễ, số kết nối, chờ và lỗi trong khoảng chuyển tiếp |
| Proxy | Endpoint đang dùng, yêu cầu đến node bị rút và lỗi upstream |
| Nghiệp vụ | Đăng nhập, refresh, logout, MFA và tích hợp trọng yếu |

Theo dõi các phiên bắt đầu trước rollout là cần thiết. Nếu chỉ tạo phiên mới sau khi Pod mới Ready, có thể bỏ qua lỗi với trạng thái cũ. Cũng nên quan sát theo nhóm client hoặc realm quan trọng để một tổng số đẹp không che một nhóm nhỏ bị lỗi nặng.

Giữ lại thời điểm bắt đầu, mỗi lần thay Pod và thay đổi cấu hình liên quan. Khi lưu output YAML, log hoặc trace để điều tra, áp dụng cơ chế kiểm soát truy cập và biên tập dữ liệu nhạy cảm trước khi chia sẻ.

## 13. Thiết kế đường quay lui theo trạng thái dữ liệu

Thay Pod về image cũ và khôi phục một hệ thống là hai thao tác có phạm vi khác nhau. Một thao tác như `kubectl rollout undo` chỉ tác động đến revision workload phù hợp; nó không tự khôi phục database, Secret, ConfigMap hoặc hệ thống bên ngoài.

Hướng dẫn nâng cấp Keycloak cảnh báo về tính tương thích schema và yêu cầu khôi phục cài đặt cũ cùng database backup khi cần quay lui sau thay đổi database không hỗ trợ rollback. Không coi một lệnh hạ image là kế hoạch phục hồi dữ liệu. Xem phần chuẩn bị trong [Upgrading Guide](https://www.keycloak.org/docs/latest/upgrading/index.html).

Cần phân loại trước các tình huống:

| Trạng thái khi phát hiện lỗi | Câu hỏi trước hành động |
| --- | --- |
| Chưa có Pod mới chạy | Có thể hủy thay đổi ở nguồn quản lý và giữ baseline không? |
| Một phần Pod mới đã tham gia | Hướng quay lại có được hỗ trợ với trạng thái hiện tại không? |
| Tất cả Pod đã lên bản đích | Quay lui có yêu cầu dừng hoặc phục hồi dữ liệu không? |
| Có migration hoặc thay đổi trạng thái không đảo ngược | Cần khôi phục những thành phần nào và mất dữ liệu trong khoảng nào? |
| Không xác định được việc gì đã xảy ra | Cần giữ bằng chứng và làm rõ trước khi khởi động các bản khác nhau |

Tương thích của chiều tiến không tự chứng minh chiều lùi. Kết quả kiểm tra nguồn A sang đích B không nên được diễn giải là giấy phép chạy B về A. Nếu kế hoạch cần chiều lùi, phải đánh giá chính đường đó theo tài liệu và trạng thái dữ liệu liên quan.

Hai bộ Pod blue/green dùng chung database hoặc cache cũng vẫn chia sẻ các ràng buộc tương thích. Chuyển traffic không tách schema. Nếu dùng hai hệ dữ liệu riêng, lại xuất hiện bài toán đồng bộ, dữ liệu phát sinh và hỗ trợ topology; không tự thiết kế việc sao chép trạng thái IAM chỉ để gọi đó là rollback tức thì.

Phương án phục hồi cần nêu tác động tới người dùng, dữ liệu phát sinh sau backup và các hệ thống liên quan. Bản sao lưu chưa từng thử khôi phục chỉ là một giả định về khả năng phục hồi.

## 14. Xử lý các kết quả dễ bị hiểu sai

| Quan sát | Diễn giải cần tránh | Hành động hợp lý |
| --- | --- | --- |
| Kiểm tra tương thích trả `0` | Mọi luồng nghiệp vụ chắc chắn không lỗi | Hoàn thành kiểm chứng và điều kiện vận hành còn lại |
| Kiểm tra lỗi vì thiếu file metadata | Tự động xem như cho phép rolling hoặc phải recreate | Sửa đầu vào và đánh giá lại |
| `Auto` chọn recreate | Tự động hóa bị hỏng nên cần ép rolling | Đọc lý do, xác nhận kế hoạch gián đoạn |
| Pod Ready nhưng đăng nhập lỗi | Probe đủ để chứng minh dịch vụ bình thường | Điều tra luồng, proxy, client và extension |
| Rollout dừng ở một Pod | Xóa hàng loạt Pod để thúc đẩy tiến độ | Giữ bằng chứng, xác định nguyên nhân và giới hạn lan rộng |
| PDB có `minAvailable` | Mọi kiểu rollout đều bị PDB giới hạn | Kiểm tra chiến lược của controller và lịch bảo trì |
| Đổi nội dung cache file cùng đường dẫn | Không đổi CLI nên không có thay đổi tương thích | Đánh giá nội dung và thử cluster hỗn hợp |
| Chỉ có một replica | Rolling strategy tự tạo tính sẵn sàng cao | Đánh giá replica, topology và khoảng mất năng lực thực tế |

Một lỗi phổ biến là sửa dữ liệu baseline để công cụ không thấy khác biệt. Điều đó chỉ làm mất bằng chứng, không sửa hệ thống. Tương tự, đổi `revision` hoặc chiến lược mà chưa hiểu ngữ nghĩa có thể tạo loại cập nhật khác hẳn dự kiến.

Nếu rollout bị kẹt, cần xác định controller nào đang điều khiển và thay đổi nào còn đang tiếp diễn. Deployment, StatefulSet và Operator không có cùng cơ chế tạm dừng hay khôi phục. Không áp dụng một lệnh xử lý của tài nguyên này cho tài nguyên khác theo thói quen.

Kết luận điều tra nên trả lời được: công cụ đã đánh giá đầu vào nào, loại cập nhật nào thực sự được sử dụng, node nào cùng tồn tại và lỗi đầu tiên xuất hiện ở đâu. Một câu “rollout lỗi” không đủ làm cơ sở chỉnh quy trình.

## 15. Thực hành lập một hồ sơ triển khai có thể xem xét

Bài thực hành là thiết kế kế hoạch cho một hệ thống Keycloak ba replica có image tùy biến, MFA và một IdP bên ngoài. Chọn một thay đổi dự kiến, xác định rõ đây là đổi cùng phiên bản, nâng bản vá hay nâng minor. Không cần thực hiện thay đổi trên một cụm đang phục vụ để hoàn thành phần lập kế hoạch.

Hồ sơ tối thiểu cần trình bày:

1. Danh tính chính xác của nguồn/đích và danh sách thay đổi có nội dung kiểm chứng được.
2. Tài liệu hỗ trợ của đúng phiên bản và các giới hạn liên quan.
3. Cách tạo metadata nguồn, chạy kiểm tra bằng đích và xử lý từng loại kết quả.
4. Ma trận thử khi cũ/mới cùng tồn tại, gồm phiên có trước cập nhật và luồng đang diễn ra.
5. Chiến lược Operator hoặc workload tự quản lý, kèm hành vi nếu không đủ điều kiện rolling.
6. Ngân sách năng lực, đường readiness, thời gian dừng và cách quan sát thực tế.
7. Điều kiện dừng, phương án quay lui/phục hồi và bằng chứng đã thử phù hợp.

Có thể dùng một bản ghi quyết định do đội vận hành tự định nghĩa:

```yaml
changeId: identity-change-example
source:
  releaseRecord: source-release-record
  configRecord: source-config-record
target:
  releaseRecord: target-release-record
  configRecord: target-config-record
assessment:
  supportedScopeReviewed: false
  compatibilityCheckExitCode: null
  mixedDeploymentTestsPassed: false
  capacityAndShutdownVerified: false
  recoveryPlanVerified: false
decision: pending
```

Đây là tài liệu minh họa, không phải schema của Keycloak hay Operator. Các trường `false`, `null` và `pending` thể hiện chưa có bằng chứng; không đổi chúng thành đạt chỉ vì đã chuẩn bị xong YAML. Bản ghi không chứa mật khẩu, token hoặc nội dung Secret.

Sau đó phân tích ba biến thể: kiểm tra trả `3`; kiểm tra trả `0` nhưng MFA lỗi khi đổi node; và mọi kiểm tra đạt nhưng cluster không đủ chỗ đặt Pod surge. Mỗi biến thể cần một quyết định có lý do, không chỉ một câu lệnh thay thế.

Một kế hoạch đạt yêu cầu phải cho người khác xem xét được vì sao hai trạng thái được phép cùng tồn tại, điều gì sẽ ngăn triển khai khi bằng chứng không đủ, và hệ thống sẽ được đưa về trạng thái có kiểm soát nếu lỗi xảy ra. Quyết định rolling update phải luôn gắn với đúng nguồn, đích và điều kiện đã xác minh.
