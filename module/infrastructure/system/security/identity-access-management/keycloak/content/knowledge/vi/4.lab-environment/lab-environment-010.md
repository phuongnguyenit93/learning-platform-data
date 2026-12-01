# Dọn môi trường và xử lý dữ liệu thử nghiệm

Một bài thực hành Keycloak có thể để lại nhiều thứ hơn một container: user thử nghiệm, client secret, phiên SSO, tài khoản tại IdP ngoài, bản export realm, email chứa link hành động và log có dữ liệu cá nhân. Dừng tiến trình chỉ kết thúc việc chạy server; nó không tự xử lý toàn bộ các dấu vết này.

Bài học thuộc chương **Môi trường thực hành**, hướng dẫn một quy trình dọn có phạm vi rõ ràng, giữ lại phần cần học hoặc tái tạo và loại bỏ dữ liệu không còn cần thiết. Các nguyên tắc áp dụng cho nền tảng danh tính dùng chung, độc lập với ngôn ngữ hay framework của ứng dụng tích hợp.

## 1. Kết quả cần đạt

Khi hoàn thành, người học có thể:

- Lập danh mục tài nguyên và dữ liệu sinh ra trong một lần thực hành.
- Chọn giữa giữ môi trường, dọn chọn lọc, reset realm hoặc tháo toàn bộ lab riêng.
- Phân biệt ngừng sử dụng, thu hồi truy cập và xóa dữ liệu.
- Xác nhận đúng server, realm, container, volume hoặc namespace trước thao tác xóa.
- Dọn dữ liệu thử nghiệm bằng giao diện và API được hỗ trợ, không sửa trực tiếp bảng DB tùy tiện.
- Xử lý secret, phiên, log, export và backup theo vòng đời riêng.
- Kiểm chứng tài nguyên ngoài phạm vi vẫn hoạt động và dữ liệu thử không tự xuất hiện trở lại.

Mục tiêu không phải xóa nhiều nhất hoặc nhanh nhất. Mục tiêu là đạt trạng thái kết thúc đã chọn với phạm vi tác động được biết trước.

## 2. Xác định trạng thái kết thúc

Trước khi thao tác, chọn một mục tiêu cụ thể:

| Mục tiêu | Giữ lại | Dọn hoặc thu hồi |
|---|---|---|
| Tạm dừng để học tiếp | Realm, dữ liệu và cấu hình cần dùng | Phiên không cần thiết, secret tạm và dữ liệu rác |
| Dọn chọn lọc một lần chạy | Hạ tầng và cấu hình chung | User/client/tài nguyên riêng của lần chạy đã xác định |
| Reset realm lab | Hạ tầng và mẫu cấu hình sạch | Trạng thái của realm lab theo kế hoạch reset |
| Kết thúc lab riêng | Bằng chứng tối thiểu không chứa secret | Workload, dữ liệu và tài nguyên riêng không còn dùng |

Một quyết định như “xóa volume” có thể đúng khi kết thúc lab riêng nhưng sai khi chỉ tạm dừng. Tương tự, xóa cả realm không phù hợp nếu nhiều người đang dùng chung một realm thực hành.

Đặt tên rõ cho phạm vi:

```text
Môi trường: lab cục bộ của cá nhân
Keycloak URL: http://localhost:8080
Realm: acme-lab
Lần thực hành: run-2026-11-30-a
Container: keycloak-cleanup-lab
Volume: keycloak-cleanup-lab-data
Tài nguyên chia sẻ: DB hoặc IdP chung nếu có
```

Tên ví dụ không tự chứng minh quyền sở hữu. Cần đối chiếu với cấu hình đã tạo và những người đang sử dụng.

## 3. Dữ liệu nào có thể còn tồn tại?

### 3.1. Bên trong Keycloak

- User thử nghiệm, hồ sơ và thuộc tính tùy biến.
- Credential như password hash, OTP hoặc WebAuthn đã đăng ký.
- Liên kết tới danh tính ở provider bên ngoài.
- Client, client secret, service account và role mapping.
- Group, role, client scope và các mapper được tạo cho lab.
- Phiên thường, offline session hoặc các trạng thái liên quan theo cấu hình.
- Sự kiện đăng nhập, sự kiện quản trị và cấu hình thu thập sự kiện.

Không phải mọi tài nguyên có tên “test” đều được phép xóa. Một client tên `test-runner` có thể là hạ tầng dùng chung của cả nhóm.

### 3.2. Ngoài Keycloak

| Nơi lưu | Ví dụ còn lại |
|---|---|
| Ứng dụng nghiệp vụ | Hồ sơ học viên, tiến độ học và phiên cục bộ |
| Trình duyệt | Cookie, local storage hoặc dữ liệu profile thử nghiệm |
| CLI/công cụ HTTP | Token đã lưu, lịch sử request, file cấu hình xác thực |
| Container runtime | Container dừng, volume, metadata môi trường và image |
| Kubernetes/cloud | Secret, PVC/PV, snapshot, DB hoặc tài nguyên ngoài namespace |
| IdP ngoài | Client đăng ký riêng cho broker, consent và phiên provider |
| SMTP hoặc hộp thư lab | Email xác minh, reset password hoặc link hành động |
| Log và giám sát | Username, email, IP và thông tin request |
| File cục bộ | Export realm, response mẫu, ảnh màn hình và HAR |
| Backup | Bản sao trước đó còn chứa dữ liệu đã xóa ở hệ thống đang chạy |

Một thao tác trong Admin Console không tự xóa dữ liệu tại ứng dụng học tập hoặc tài khoản thật tại IdP ngoài. Ngược lại, xóa user ở ứng dụng không tự thu hồi phiên và credential ở Keycloak.

## 4. Thiết kế dữ liệu lab để dễ dọn từ đầu

Việc dọn sẽ chính xác hơn khi tài nguyên có dấu nhận diện ngay từ lúc tạo:

```text
Tên realm riêng: acme-lab
Prefix user riêng: lab-run-a-user-...
Client riêng: learning-web-run-a
Thuộc tính marker nếu cấu hình hỗ trợ: labRunId=run-2026-11-30-a
Label hạ tầng: purpose=keycloak-lab
Nhãn người sở hữu hoặc nhóm chịu trách nhiệm
Ngày dự kiến kết thúc sử dụng
```

Marker giúp tìm ứng viên để rà soát, không tự tạo quyền xóa. Một người dùng có thể bị gắn nhầm marker; một tên prefix cũng có thể trùng với tài nguyên khác.

Ưu tiên dữ liệu tổng hợp thay cho việc chép danh sách nhân viên thật vào lab. Nếu cần địa chỉ email để thử giao diện, dùng dữ liệu theo thiết kế sandbox và không gửi thư ra hộp thư thật ngoài dự kiến.

Không dùng lại secret production cho tiện. Một lab có thể bị chụp màn hình, export hoặc tái tạo thường xuyên; việc dùng credential thật làm tăng số nơi phải xử lý sau đó.

## 5. Quy trình dọn có thể kiểm chứng

```mermaid
flowchart TD
    A[Chọn trạng thái kết thúc] --> I[Lập danh mục và nhận diện phạm vi]
    I --> R[Đánh giá phụ thuộc và dữ liệu cần giữ]
    R --> Q[Ngừng nguồn sinh dữ liệu mới]
    Q --> T[Thu hồi phiên và credential tạm]
    T --> D[Dọn tài nguyên theo danh sách cụ thể]
    D --> O[Xử lý file, log, backup và hệ thống ngoài]
    O --> V[Kiểm chứng sau dọn]
    V --> C[Ghi kết quả không chứa secret]
```

Nếu đang làm trong môi trường chia sẻ, cần có thống nhất của chủ sở hữu cho phạm vi tác động trước khi xóa tài nguyên. Việc đã được cấp quyền quản trị không có nghĩa mọi tài nguyên nhìn thấy đều thuộc bài thực hành của bạn.

Một bước dọn nên có ba dữ kiện: đối tượng chính xác, lý do thuộc phạm vi và kết quả mong đợi. Nếu chưa xác định được ba dữ kiện đó, tiếp tục kiểm kê thay vì chạy lệnh xóa rộng.

## 6. Bước 1 — Ngừng nguồn tạo lại dữ liệu

Trước khi xóa user hoặc client, xem có nguồn nào sẽ tạo lại chúng:

- Script seed hoặc pipeline CI đang chạy theo lịch.
- File import realm được nạp khi khởi động theo cấu hình.
- Operator, GitOps hoặc công cụ cấu hình đang duy trì trạng thái mong muốn.
- User federation hoặc identity broker có quy tắc cấp phát tài khoản khi đăng nhập.
- Bài kiểm thử tự động liên tục tạo user hoặc phiên mới.

Ví dụ, user bị xóa rồi lại xuất hiện sau lần đăng nhập qua IdP có thể là kết quả đúng của chính sách cấp phát, không phải lệnh xóa thất bại.

Dừng hoặc điều chỉnh đúng nguồn của lần thực hành theo thẩm quyền. Không tắt đồng bộ dùng chung cho toàn doanh nghiệp chỉ để dọn một nhóm user lab.

Nếu tài nguyên do controller quản lý, chỉnh nguồn khai báo hoặc tài nguyên cấp cao mà controller sở hữu theo quy trình. Chỉ xóa tài nguyên con có thể khiến controller tạo lại ngay.

## 7. Bước 2 — Kiểm kê và chốt danh sách tác động

### 7.1. Kiểm tra đúng server và realm

Trong Admin Console, xác nhận hostname, môi trường và realm. Với một công cụ API, kiểm tra cấu hình server, realm và chủ thể xác thực trước mỗi đợt dọn.

Bảng rà soát có thể gồm:

| Loại | Định danh chính xác | Dấu hiệu thuộc lab | Phụ thuộc cần giữ | Hành động |
|---|---|---|---|---|
| User | ID nội bộ và username | Thuộc lần chạy đã ghi nhận | Dữ liệu ứng dụng liên quan | Xóa hoặc giữ |
| Client | UUID và `client_id` | Đăng ký riêng cho bài | Client scope/group dùng chung | Xóa hoặc thu hồi secret |
| Group/role | ID và tên | Do lab tạo riêng | User hoặc composite khác đang dùng | Rà soát trước khi xóa |
| Realm | Tên realm | Realm riêng của lab | Người dùng khác và tích hợp ngoài | Giữ hoặc reset có kế hoạch |

Không nhầm `client_id` với UUID client trong Admin REST API. Không nhầm username với user ID. Khi cùng tên xuất hiện ở nhiều realm, phải giữ realm trong khóa nhận diện.

### 7.2. Tìm kiếm để kiểm kê, không nối thẳng vào xóa

Có thể dùng bộ lọc tên hoặc marker để tìm ứng viên. Sau đó đọc từng bản ghi hoặc tạo danh sách ID đã rà soát. Nếu kết quả có phân trang, phải xử lý toàn bộ trang theo API; trang đầu không đại diện cho toàn bộ dữ liệu.

Tránh quy trình kiểu:

```text
Tìm tất cả user có chuỗi "lab" → xóa ngay mọi kết quả
```

Một quy trình có thể kiểm chứng là:

```text
Tìm ứng viên → đối chiếu realm/ID/marker/chủ sở hữu → chốt danh sách → xóa từng ID → đọc lại
```

Không biến email domain thành điều kiện xóa duy nhất, nhất là domain có người dùng thật.

## 8. Bước 3 — Thu hồi truy cập trước khi kết thúc dữ liệu

Ngừng một container, khóa user, logout và xóa user là những thao tác khác nhau.

| Thao tác | Mục tiêu | Điều không nên suy ra |
|---|---|---|
| Ngừng workload | Dừng tiến trình xử lý request | Mọi dữ liệu đã bị xóa |
| Vô hiệu hóa user/client | Ngăn một số hoạt động mới theo chính sách | Mọi token và phiên ở mọi hệ thống đều mất ngay |
| Kết thúc phiên | Đóng trạng thái phiên được quản lý | Phiên ứng dụng ngoài Keycloak luôn được xóa đồng thời |
| Thu hồi credential | Ngăn tiếp tục dùng credential đó | Mọi bản token đã phát hành đều tự biến mất |
| Xóa tài nguyên | Loại đối tượng khỏi hệ thống đích | Bản sao log/backup/hệ thống ngoài đã được dọn |

### 8.1. User và phiên thử nghiệm

Khi dọn chọn lọc, xem và kết thúc phiên của đúng user thử nghiệm theo chức năng được hỗ trợ. Nếu lab dùng offline token, phải đánh giá offline session riêng theo cấu hình và quy trình.

Client có thể giữ phiên cục bộ; IdP ngoài cũng có thể giữ phiên của nó. Kiểm tra từng chủ thể thay vì chỉ xóa cookie ở một tab trình duyệt. Keycloak có thể thông báo logout đến client theo cơ chế đã được cấu hình, nhưng hiệu quả cuối cùng còn phụ thuộc tích hợp của client. [Quản lý phiên và logout trong Keycloak](https://www.keycloak.org/docs/latest/server_admin/).

Một API xác minh JWT cục bộ có thể tiếp tục chấp nhận access token còn hợp lệ theo chính sách. Không dùng một lần logout để tuyên bố mọi token đã phát hành không thể sử dụng nữa ở mọi nơi.

### 8.2. Credential dùng cho lab

Rà soát các credential tạm:

- User bootstrap hoặc user phục hồi.
- Client secret của ứng dụng thử nghiệm.
- Service account dùng bởi script.
- Credential đăng ký broker tại IdP ngoài.
- SMTP hoặc API credential nếu đã cấp riêng cho lab.

Nếu credential từng bị đưa vào log, ảnh hoặc repository, xóa file lộ thông tin chưa đủ. Cần thu hồi hoặc xoay credential ở nơi có thẩm quyền rồi xử lý các bản sao theo phạm vi phù hợp.

Không đổi một secret dùng chung mà chưa đánh giá các ứng dụng khác. Nếu ngay từ đầu lab dùng chung credential, việc dọn đòi hỏi phối hợp với các bên phụ thuộc.

## 9. Bước 4 — Dọn dữ liệu trong Keycloak

### 9.1. Dọn chọn lọc user thử nghiệm

Với số lượng ít, Admin Console giúp người vận hành xác nhận từng user trước khi xóa. Với tự động hóa, dùng Admin REST API được hỗ trợ và danh sách ID đã rà soát.

Ví dụ thông điệp để hiểu đối tượng bị xóa, không phải lệnh chạy hàng loạt:

```http
DELETE /admin/realms/acme-lab/users/<user-id-da-xac-nhan> HTTP/1.1
Host: sso-lab.example.com
Authorization: Bearer <token-quan-tri-du-quyen>
```

API dùng tên realm ở `{realm}` và ID user ở `{user-id}`. Phản hồi `204` thể hiện thành công theo hợp đồng endpoint, nhưng vẫn cần đọc lại trạng thái và kiểm tra các hệ thống liên quan. [API xóa người dùng Keycloak](https://www.keycloak.org/docs-api/latest/rest-api/index.html).

Không đưa token thật vào tài liệu. Không sửa trực tiếp bảng user hoặc credential bằng SQL để bỏ qua các quan hệ mà server quản lý.

Nếu user bắt nguồn từ một nguồn liên kết, cần hiểu nơi sở hữu vòng đời tài khoản và khả năng ghi của cấu hình trước khi xóa. Dữ liệu có thể được nhập lại hoặc thao tác có thể tác động đến nguồn ngoài tùy thiết kế; không suy đoán chỉ từ một dòng user trên console.

### 9.2. Client, role, group và mapper

Sau user, rà soát những đối tượng riêng của lab. Một thứ tự hợp lý là xác định client và cấu hình phụ thuộc, gỡ các liên kết riêng rồi xóa tài nguyên không còn cần thiết.

Không xóa role hoặc group dùng chung chỉ vì lần thực hành đã gán chúng cho user thử. Cũng không xóa các client hoặc cấu hình tích hợp do hệ thống tạo sẵn khi chưa hiểu chức năng của chúng.

Với một client được giữ lại để học tiếp, có thể chỉ cần thu hồi credential cũ và khôi phục cấu hình về mẫu đã xác định. Nếu client bị xóa và tạo lại, UUID hoặc các quan hệ khác có thể thay đổi; công cụ phía ngoài phải được cập nhật tương ứng.

### 9.3. Realm riêng của lab

Xóa realm là thao tác có phạm vi lớn: tài khoản, client và cấu hình trong realm đó không còn là một tập tài nguyên nhỏ có thể giữ nguyên tùy ý.

Chỉ chọn cách này khi realm hoàn toàn thuộc lab đã kết thúc, các phụ thuộc đã được kiểm tra và dữ liệu cần giữ đã được xử lý. Không xóa `master` hoặc một realm chia sẻ chỉ để “làm sạch nhanh”.

Nếu cần reset để học lại, chuẩn bị mẫu cấu hình sạch và xác định cách tạo dữ liệu tổng hợp mới. Tạo lại realm cùng tên có thể giữ hình thức URL issuer nhưng không bảo đảm khóa ký, user ID và trạng thái trước đó còn giống. Ứng dụng và cache khóa phải được xét trong kế hoạch reset.

## 10. Bước 5 — Dọn container và volume theo phạm vi

### 10.1. Dừng container khác với xóa dữ liệu

Container có thể đã dừng nhưng vẫn còn filesystem và cấu hình môi trường. Volume có thể tồn tại sau khi container bị xóa. Nếu DB ở bên ngoài, xóa container Keycloak không xóa DB đó.

Kiểm kê đúng tài nguyên lab, tránh xuất toàn bộ cấu hình có thể chứa secret:

```powershell
docker ps --all --filter name=keycloak-cleanup-lab

docker inspect --format '{{.Name}} {{json .Mounts}}' keycloak-cleanup-lab

docker volume inspect --format '{{.Name}} {{json .Labels}}' keycloak-cleanup-lab-data
```

Bộ lọc tên có thể trả nhiều kết quả. Đối chiếu tên chính xác, ID, mount và label với danh mục lab trước khi thực hiện bước thay đổi.

### 10.2. Chỉ xóa container khi đã chọn kết thúc workload

Sau khi xác nhận container chính xác thuộc lab, không còn sử dụng và dữ liệu cần giữ đã được xử lý:

```powershell
docker stop keycloak-cleanup-lab
docker rm keycloak-cleanup-lab
```

Không dùng danh sách tất cả container trên máy làm đầu vào cho lệnh xóa. Nếu runtime báo lỗi, dừng để xem lỗi thay vì thêm tùy chọn cưỡng chế ngay.

### 10.3. Volume cần quyết định riêng

Trước khi xóa volume, kiểm tra còn container nào tham chiếu:

```powershell
docker ps --all --filter volume=keycloak-cleanup-lab-data
```

Sau khi đã xác nhận đúng volume, không còn phụ thuộc và mục tiêu là bỏ dữ liệu lab này:

```powershell
docker volume rm keycloak-cleanup-lab-data
```

Docker không cho xóa volume đang được container sử dụng. Một thông báo “in use” là lý do kiểm tra phụ thuộc, không phải lý do tự xóa các container lạ. [Tham chiếu `docker volume rm`](https://docs.docker.com/reference/cli/docker/volume/rm/).

Không dùng `docker system prune --volumes` cho việc dọn riêng bài học trên máy có nhiều dự án. Một hành động dọn toàn máy có phạm vi khác hoàn toàn danh sách tài nguyên lab.

Nếu dùng bind mount, dữ liệu là thư mục trên host. Không coi nó như Docker named volume hoặc xóa đường dẫn host chưa được xác minh. Khi phải dọn file host, xác nhận đường dẫn tuyệt đối nằm đúng thư mục lab; tránh ghép chuỗi đường dẫn từ dữ liệu không tin cậy rồi xóa đệ quy.

## 11. Kubernetes: workload, namespace và lưu trữ khác vòng đời

Kiểm tra đúng context trước khi xem hoặc thay đổi tài nguyên:

```powershell
kubectl config current-context
kubectl --context=<LAB_CONTEXT> --namespace=iam-lab get deploy,pod,svc,ingress,pvc
kubectl --context=<LAB_CONTEXT> get namespace iam-lab --show-labels
```

Thay `<LAB_CONTEXT>` bằng context đã xác nhận. Không dựa vào namespace mặc định của terminal khi máy có cả cluster lab và production.

Những điểm cần quyết định riêng:

- Workload do Operator/GitOps quản lý phải được dọn qua nguồn quản lý tương ứng.
- Xóa Pod có thể làm controller tạo Pod mới; đây không phải cách kết thúc toàn bộ lab.
- Namespace có thể chứa tài nguyên của nhiều người; không xóa namespace chia sẻ.
- DB bên ngoài cluster hoặc ngoài namespace không tự bị xóa cùng workload.
- Secret, PVC, snapshot và tài nguyên cloud cần có danh mục xử lý rõ.

Reclaim policy của PersistentVolume quyết định một phần hành vi khi PVC bị xóa. Với `Delete`, tài nguyên lưu trữ có thể bị xóa theo cơ chế hỗ trợ; với `Retain`, dữ liệu và tài nguyên có thể còn cần xử lý thủ công. Đối chiếu StorageClass, PV và nhà cung cấp thay vì đoán rằng xóa namespace luôn giữ hoặc luôn xóa dữ liệu. [Vòng đời persistent volume Kubernetes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/).

Không gỡ finalizer hoặc xóa cưỡng chế để làm trạng thái “Terminating” biến mất khi chưa hiểu tiến trình dọn đang chờ điều gì. Việc bỏ cơ chế bảo vệ có thể để lại tài nguyên ngoài cluster hoặc làm mất dữ liệu ngoài dự kiến.

## 12. Bước 6 — Xử lý file, log, export và backup

### 12.1. Phân loại trước khi giữ lại

| Loại dữ liệu | Hướng xử lý cần xác định |
|---|---|
| Mẫu cấu hình đã làm sạch | Có thể giữ để tái tạo lab |
| Dữ liệu user tổng hợp | Giữ nếu còn mục đích học tập rõ, nếu không thì dọn |
| Export có credential hoặc thông tin cá nhân | Kiểm tra nội dung, hạn chế truy cập và xử lý theo chính sách |
| HAR hoặc request trace | Làm sạch cookie, token và dữ liệu nhận diện trước khi lưu/chia sẻ |
| Log vận hành | Giữ theo mục đích và thời hạn được quy định |
| Backup DB | Có chủ sở hữu, thời hạn và phạm vi truy cập riêng |
| Seed OTP, password hoặc secret tạm | Thu hồi/xoay tại nguồn nếu cần và dọn các bản lưu không còn hợp lệ |

Không mặc định export realm là file vô hại chỉ vì có đuôi JSON. Nội dung có thể khác theo công cụ, phương thức export và tùy chọn; phải kiểm tra trước khi đưa vào repository.

Dọn môi trường không có nghĩa xóa toàn bộ log sự kiện để che dấu vết thao tác. Nếu log cần cho kiểm tra hoặc điều tra, giữ theo quy trình có thẩm quyền và giới hạn dữ liệu. Không tự đặt một thời hạn lưu tùy ý cho mọi loại dữ liệu.

### 12.2. File đã xóa chưa chắc mọi bản sao đã mất

Một response mẫu có thể đã được đồng bộ lên cloud drive, commit vào Git, gửi qua chat hoặc nằm trong snapshot. Xóa file cục bộ chỉ xử lý một bản sao.

Nếu secret đã bị lộ, ưu tiên vô hiệu hóa giá trị còn hiệu lực. Việc xóa file hoặc sửa lịch sử chia sẻ không biến một secret đã bị sao chép thành an toàn trở lại.

Không hứa “xóa an toàn tuyệt đối” chỉ bằng một lệnh xóa file thông thường. Khả năng còn bản sao phụ thuộc hệ thống lưu trữ, đồng bộ, snapshot và backup.

### 12.3. Backup có dữ liệu thử nghiệm

Nếu dữ liệu thử đã đi vào backup, ghi nhận bản sao và thời hạn xử lý theo chính sách. Khi restore, có nguy cơ user thử hoặc secret cũ quay trở lại.

Một quy trình phục hồi có thể cần bước đối chiếu lại danh sách đã thu hồi để không vô tình kích hoạt lại tài khoản hoặc credential không còn được phép sử dụng. Không chỉ kiểm tra restore thành công về kỹ thuật rồi đưa toàn bộ dữ liệu cũ vào hoạt động.

## 13. Bước 7 — Dọn các hệ thống tích hợp

### 13.1. Ứng dụng nghiệp vụ

Xóa hoặc xử lý dữ liệu học tập thử theo hệ thống sở hữu chúng. User Keycloak bị xóa không tự làm biến mất bài nộp, tiến độ học hoặc bản ghi liên kết trong DB ứng dụng.

Nếu ứng dụng liên kết theo `(issuer, subject)`, tài khoản được tạo lại có thể có subject mới. Không tái gán dữ liệu cũ cho một user mới chỉ dựa vào email giống nhau mà bỏ qua quy tắc sở hữu dữ liệu.

### 13.2. IdP ngoài và broker

Nếu lab có đăng ký client riêng tại IdP ngoài, thu hồi hoặc xóa đúng đăng ký đó khi kết thúc. Nếu chỉ dùng một đăng ký chung, phối hợp để xử lý phần lab mà không làm hỏng người dùng khác.

Xem xét consent, phiên ở provider và token ngoài được lưu theo cấu hình. Xóa liên kết broker trong Keycloak không đồng nghĩa đã xóa tài khoản thật của người dùng tại provider; cũng không nên yêu cầu xóa tài khoản thật để dọn một bài học.

### 13.3. Hộp thư và công cụ thực hành

Dọn email lab có link hành động theo phạm vi hộp thư sandbox. Làm sạch profile trình duyệt riêng, bộ sưu tập request và token cache của công cụ quản trị nếu không còn dùng.

Không xóa toàn bộ hồ sơ trình duyệt hoặc mọi credential CLI trên máy khi chỉ cần dọn một môi trường. Kiểm tra đúng profile hoặc file cấu hình chuyên dùng cho lab.

## 14. Kiểm chứng sau dọn

Dọn xong cần kiểm tra cả điều đã biến mất và điều cần còn lại.

| Kiểm chứng | Kết quả mong đợi |
|---|---|
| Danh sách user/client thuộc lần chạy | Không còn các ID đã chọn hoặc ở trạng thái giữ theo kế hoạch |
| Đăng nhập mới bằng tài khoản đã thu hồi | Không tạo được truy cập trái với mục tiêu dọn |
| Phiên ở ứng dụng và provider | Được xử lý theo phạm vi đã cam kết |
| Credential tạm | Không còn được phép sử dụng ở nguồn có thẩm quyền |
| Container/workload riêng | Đã dừng hoặc đã xóa đúng đối tượng |
| Volume/DB | Được giữ hoặc xóa đúng quyết định, không chỉ suy từ container |
| Tài nguyên dùng chung | Vẫn hoạt động bình thường |
| Sau restart hoặc lần seed tiếp theo | Dữ liệu đã dọn không tự quay lại ngoài kế hoạch |
| File và bản sao liên quan | Có trạng thái xử lý và chủ sở hữu rõ |

Nếu có sự cố, báo đúng trạng thái một phần. Ví dụ: “workload đã dừng, volume còn giữ chờ xác nhận dữ liệu” chính xác hơn “đã dọn xong” khi dữ liệu vẫn chưa được phân loại.

Không dùng số lượng user giảm làm bằng chứng duy nhất. Có thể đã xóa nhầm người dùng và bỏ sót đúng user thử; việc đối chiếu theo ID và phạm vi giúp phát hiện điều đó.

## 15. Bài thực hành kết thúc một lần chạy

Dùng một lab riêng và dữ liệu tổng hợp đã được phép dọn:

1. Ghi mục tiêu: giữ môi trường hay kết thúc hoàn toàn.
2. Lập danh sách user, client, session, credential và tài nguyên hạ tầng của một lần chạy.
3. Đối chiếu nguồn seed/import/controller để tránh tạo lại.
4. Xác định dữ liệu cần giữ và làm sạch mọi artifact được giữ.
5. Thu hồi truy cập thử theo chính sách.
6. Xóa tài nguyên Keycloak theo danh sách cụ thể.
7. Dọn workload, storage và tích hợp ngoài theo quyết định riêng.
8. Kiểm tra lại tài nguyên đã dọn và tài nguyên chia sẻ cần giữ.
9. Ghi các phần chưa xử lý cùng lý do và người chịu trách nhiệm.

Mẫu báo cáo không chứa secret:

```text
Môi trường và realm:
Lần thực hành:
Mục tiêu kết thúc:
Phạm vi tài nguyên đã xác nhận:
Dữ liệu được giữ và nơi lưu:
Tài khoản/credential đã thu hồi:
Tài nguyên đã xóa:
Volume/DB/snapshot còn lại:
Tích hợp ngoài đã xử lý:
Kiểm chứng sau dọn:
Phần còn lại và người chịu trách nhiệm:
```

## 16. Câu hỏi tự kiểm tra

1. Vì sao dừng container Keycloak chưa có nghĩa dữ liệu thử đã bị xóa?
2. Marker `labRunId` giúp gì và vì sao nó không tự là quyền xóa tài nguyên?
3. Tại sao không nên nối trực tiếp kết quả tìm kiếm user vào một lệnh xóa hàng loạt?
4. User bị xóa rồi xuất hiện lại có thể đến từ những nguồn nào?
5. Kết thúc phiên Keycloak còn khác việc xóa phiên ứng dụng và phiên IdP ở đâu?
6. Vì sao phải xem reclaim policy trước khi xóa PVC hoặc namespace?
7. Một client secret đã bị commit thì ngoài xóa file còn cần xử lý gì?
8. Tại sao backup cần được xem trong kế hoạch dọn và phục hồi?
9. Sau khi tạo lại realm cùng tên, những định danh hoặc vật liệu mật mã nào không nên mặc định còn giống?

Một lần thực hành chỉ kết thúc rõ ràng khi quyền truy cập, dữ liệu và tài nguyên đều có trạng thái được xác nhận. Quy trình dọn tốt giúp lần học tiếp theo bắt đầu từ một môi trường hiểu được, đồng thời tránh để lại credential hoặc dữ liệu ngoài phạm vi cần thiết.