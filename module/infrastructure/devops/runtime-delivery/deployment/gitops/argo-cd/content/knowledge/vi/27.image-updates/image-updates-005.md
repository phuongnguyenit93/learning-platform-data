# Quản lý xác thực registry và giới hạn tần suất truy vấn

Argo CD Image Updater cần đọc registry để tìm image phù hợp với chính sách cập nhật. Khi dùng registry riêng hoặc có nhiều ứng dụng, hai vấn đề thường xuất hiện cùng nhau: credential không còn hợp lệ và lượng truy vấn vượt giới hạn.

Một cấu hình tốt phải trả lời được bốn câu hỏi:

1. Updater dùng danh tính nào để đọc từng image repository?
2. Credential lấy từ đâu, được cache bao lâu và được thay mới bằng cách nào?
3. Mỗi vòng kiểm tra tạo bao nhiêu request, dùng chung quota với những hệ thống nào?
4. Khi có lỗi, làm sao phân biệt xác thực, quyền, TLS và throttling?

Bài học dùng cấu hình CRD và registry configuration đối chiếu với Argo CD Image Updater `v1.4.1`. Với bản khác, kiểm tra schema, tham số và cách reload tương ứng trước khi áp dụng ví dụ.

## 1. Phân biệt các đường xác thực

Một hệ thống GitOps thường có nhiều credential độc lập:

| Thành phần sử dụng | Công việc | Credential điển hình |
|---|---|---|
| CI | Push image mới | Token có quyền publish theo repository |
| Image Updater | Đọc tag, manifest và metadata cần thiết | Registry reader hoặc robot account phù hợp |
| Argo CD repo-server | Đọc source Git/Helm/OCI của Application | Credential nguồn |
| Image Updater khi Git write-back | Ghi commit hoặc tạo PR | Git/SCM credential |
| Kubelet trong cluster đích | Kéo image để chạy container | Runtime registry credential hoặc imagePullSecrets |
| Controller updater | Đọc CR, Application và Secret theo quyền | Kubernetes ServiceAccount |

Image Updater đọc được registry không chứng minh Pod ở cluster đích kéo được image. Argo CD đọc được Git cũng không chứng minh updater có quyền đọc registry hoặc ghi Git.

Với nhiều cluster, updater thường chạy ở control plane chứa Application, còn workload ở cluster khác. Credential dành cho updater phải có mặt ở nơi controller có thể đọc; một Secret chỉ tồn tại trong namespace workload ở cluster đích không tự được chuyển về control plane.

[Kubernetes hướng dẫn imagePullSecrets](https://kubernetes.io/docs/tasks/configure-pod-container/pull-image-private-registry/) cho quá trình kéo image của Pod. Đó là đường runtime riêng, dù định dạng Docker config có thể được dùng làm đầu vào cho updater khi được tham chiếu đúng.

## 2. Xác định đúng registry trước khi cấp credential

Một image đầy đủ có dạng:

~~~text
registry.example.com/team/catalog:1.4.1
~~~

Trong đó:

~~~text
registry host: registry.example.com
repository: team/catalog
tag: 1.4.1
~~~

Registry configuration cần ánh xạ image prefix tới API endpoint đúng. Ví dụ Docker Hub có image prefix `docker.io` nhưng API endpoint thường dùng `https://registry-1.docker.io`.

Các field liên quan:

| Field | Vai trò |
|---|---|
| `name` | Tên mô tả registry |
| `prefix` | Prefix dùng để nhận diện image thuộc cấu hình |
| `api_url` | API endpoint của registry |
| `credentials` | Nguồn credential mặc định của registry |
| `credsexpire` | Thời gian giữ credential trong cache của updater |
| `limit` | Giới hạn request mỗi giây của endpoint trong updater |
| `insecure` | Điều khiển xác minh TLS |
| `ca_file` hoặc `ca_data` | CA tùy biến khi phiên bản hỗ trợ |

Ví dụ các thông tin sau không được dùng lẫn:

~~~text
registry.example.com
registry.example.com:5443
https://registry.example.com
registry.example.com/team/catalog
~~~

Host có port có thể là một endpoint khác. Prefix image và URL API cũng không có cùng cú pháp. Khi credential đúng nhưng kết nối vẫn lỗi, kiểm tra mapping trước khi tạo thêm token.

## 3. Chọn phạm vi credential: theo registry hoặc theo image

### 3.1. Credential ở cấp registry

Phù hợp khi nhiều image trong cùng registry dùng một danh tính được phép đọc tập repository cần thiết.

Ví dụ file `registries.conf`:

~~~yaml
registries:
  - name: Team registry
    prefix: registry.example.com
    api_url: https://registry.example.com
    credentials: secret:argocd/registry-reader#credentials
    credsexpire: 30m
    limit: 3
    insecure: false
~~~

Giá trị `3` request/giây và `30m` là thông số minh họa cho lab. Chọn chúng từ quota, tải và vòng đời credential thực tế, không coi là mặc định phù hợp cho mọi môi trường.

Credential reference ở đây là metadata, không phải giá trị token. Token thật không nằm trong ConfigMap.

### 3.2. Credential ở cấp image

Phù hợp khi các repository trong cùng registry có quyền truy cập khác nhau hoặc cần cách thay mới riêng.

Fragment CR:

~~~yaml
spec:
  applicationRefs:
    - namePattern: catalog-dev
      images:
        - alias: catalog
          imageName: registry.example.com/team/catalog:~1.4.0
          commonUpdateSettings:
            updateStrategy: semver
            pullSecret: pullsecret:argocd/catalog-registry-reader
~~~

Theo [tài liệu pull secrets của Image Updater](https://argocd-image-updater.readthedocs.io/en/stable/configuration/images/#specifying-pull-secrets), credential cấu hình cho image ghi đè credential mặc định của registry đối với image đó.

Điều này tạo một điểm cần chú ý khi xoay token: cập nhật Secret ở cấp registry không sửa được một image vẫn đang dùng override trỏ tới Secret khác.

Trước khi đổi credential, ghi lại nguồn có hiệu lực:

~~~text
Application → image → per-image reference nếu có
                    → registry reference nếu không có override
~~~

Không chỉ kiểm tra một Secret có tên “registry-reader” rồi kết luận mọi ứng dụng đã dùng nó.

## 4. Các dạng nguồn credential

### 4.1. Docker pull Secret

Dạng tham chiếu:

~~~text
pullsecret:argocd/catalog-registry-reader
~~~

Secret cần có Docker config phù hợp, thường là type `kubernetes.io/dockerconfigjson` với key `.dockerconfigjson`. Registry entry bên trong phải tương ứng endpoint mà client cần xác thực.

Không giả định một Docker config chỉ chứa `credsStore` hoặc `credHelpers` trên laptop sẽ được controller giải quyết giống Docker CLI của máy đó. Chuẩn bị dữ liệu xác thực theo định dạng mà phiên bản updater hỗ trợ.

### 4.2. Generic Secret

Dạng tham chiếu:

~~~text
secret:argocd/registry-reader#credentials
~~~

Field `credentials` chứa dữ liệu theo định dạng:

~~~text
username:password-or-token
~~~

Ví dụ cấu trúc để đọc hiểu:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: registry-reader
  namespace: argocd
type: Opaque
stringData:
  credentials: "<registry-reader-username>:<registry-token>"
~~~

Các chuỗi trong ngoặc nhọn phải được thay bằng dữ liệu thật qua cơ chế cấp phát bí mật của tổ chức. Không commit giá trị thật vào repository cấu hình thông thường.

[Tài liệu authentication](https://argocd-image-updater.readthedocs.io/en/stable/basics/authentication/) mô tả định dạng credential và các nguồn hỗ trợ. Một token đúng của Git không tự trở thành token đúng cho registry, dù hai dịch vụ dùng chung một nhà cung cấp.

### 4.3. Biến môi trường

Dạng tham chiếu:

~~~text
env:REGISTRY_READER_CREDENTIALS
~~~

Biến môi trường trong container chứa giá trị credential theo định dạng mà updater yêu cầu. Có thể lấy giá trị từ Secret thông qua Pod spec.

Nhưng việc sửa Secret không tự sửa môi trường của một process đang chạy. Nếu nguồn là environment variable được đưa vào khi Pod khởi động, đọc lại tên biến vẫn có thể trả về giá trị cũ cho tới khi có một Pod/process mới theo cấu hình.

Vì vậy “đọc credential mỗi vòng” không đồng nghĩa mọi kiểu nguồn đều tự nhận giá trị mới theo cùng cách.

### 4.4. Script cấp credential

Dạng tham chiếu:

~~~text
ext:/app/auth/registry-token.sh
~~~

Script phải tồn tại trong filesystem của container và có quyền thực thi. Hợp đồng đầu ra là một dòng `username:password`, kết thúc bằng newline; log chẩn đoán không được trộn vào stdout chứa credential.

Một script dùng token tạm thời cần:

- Trả lỗi khi không cấp được token.
- Không trả chuỗi rỗng như một kết quả thành công.
- Không bật shell tracing làm lộ dữ liệu.
- Được mount hoặc đóng gói từ nguồn tin cậy.
- Có danh tính cấp token đúng quyền và thời hạn phù hợp.

Script không nên chứa một password dài hạn hardcode chỉ để đổi hình thức lưu trữ. Với cloud registry, dùng cơ chế danh tính phù hợp để lấy token mới khi cần.

## 5. Namespace và RBAC khi đọc Secret

Có hai lớp điều kiện:

1. Cấu hình reference được updater cho phép.
2. ServiceAccount có quyền đọc Secret tương ứng.

Trong mô hình per-image của v1.4.1, reference `secret:` và `pullsecret:` phải trỏ tới namespace của ImageUpdater CR. Reference xuyên namespace bị từ chối theo cơ chế của công cụ, không chỉ do Kubernetes RBAC. Xem [cấu hình image tại tag v1.4.1](https://github.com/argoproj-labs/argocd-image-updater/blob/v1.4.1/docs/configuration/images.md).

Ví dụ:

~~~text
ImageUpdater CR: team-a/catalog-updater
Per-image Secret: team-a/registry-reader     → cùng namespace

ImageUpdater CR: team-a/catalog-updater
Per-image Secret: team-b/registry-reader     → không hợp lệ ở mô hình này
~~~

Không sửa bằng cách cấp ClusterRole đọc mọi Secret. Quyền rộng hơn không làm một reference bị guard của updater từ chối trở thành thiết kế đúng.

Với cấu hình registry toàn cục do đội nền tảng quản lý, đánh giá riêng quyền chia sẻ danh tính đó và nguồn Secret tương ứng. Không coi credential mặc định toàn cục là tự động cô lập từng đội.

### 5.1. Kiểm tra quyền mà không in token

Ví dụ cho môi trường có quyền impersonation:

~~~bash
UPDATER_SA="argocd-image-updater-controller"

kubectl auth can-i get secret/registry-reader \
  --namespace argocd \
  --as="system:serviceaccount:argocd:$UPDATER_SA"
~~~

Đổi tên và namespace theo bản cài đặt thực tế. Người chạy lệnh cũng cần quyền impersonation phù hợp.

Để xem type mà không in dữ liệu:

~~~bash
kubectl -n argocd get secret registry-reader \
  -o jsonpath='{.type}{"\n"}'
~~~

Kiểm tra tồn tại key bằng một đầu ra chỉ có trạng thái:

~~~bash
kubectl -n argocd get secret registry-reader \
  -o go-template='{{if index .data "credentials"}}credentials key present{{else}}credentials key missing or empty{{end}}{{"\n"}}'
~~~

Không dùng lệnh xuất toàn bộ Secret vào log CI hoặc gửi nội dung base64 của Secret để chẩn đoán. Base64 không làm token trở thành dữ liệu công khai an toàn.

## 6. Cache credential và thời hạn token là hai đồng hồ

`credsexpire` là thời gian updater giữ credential trước khi đọc lại nguồn. Nó không gia hạn token ở registry và không thu hồi token cũ.

~~~text
Nguồn cấp credential
  → updater đọc/cấp token
  → cache credential trong updater
  → dùng credential để truy cập registry

Registry hoặc hệ thống danh tính
  → quyết định token còn hợp lệ hay không
~~~

Hai đồng hồ có thể không khớp. Nếu token hết hạn sau một giờ nhưng updater giữ giá trị đó nhiều giờ, các vòng kiểm tra sau có thể tiếp tục dùng token không hợp lệ.

Theo [tài liệu registry của bản tham chiếu](https://github.com/argoproj-labs/argocd-image-updater/blob/v1.4.1/docs/configuration/registries.md), registry-level credential có cache; khi không cấu hình expiry, giá trị có thể được giữ tới khi process restart. Per-image credential được đọc từ nguồn trong các vòng kiểm tra thay vì dùng cùng cơ chế cache mặc định của endpoint.

### 6.1. Chọn credsexpire có khoảng dự phòng

Một cách tính thiết kế:

~~~text
thời gian cache
  < thời hạn còn lại thực tế của token
    - khoảng dự phòng cho cấp token, queue và sai lệch thời gian
~~~

Ví dụ token có tuổi thọ danh nghĩa 12 giờ không có nghĩa nên chờ đúng 12 giờ mới đọc lại. Token có thể đã được tạo trước khi updater nhận nó, hoặc nguồn Secret chưa được bên cấp token cập nhật.

Amazon ECR là ví dụ cụ thể: [tài liệu AWS](https://docs.aws.amazon.com/AmazonECR/latest/userguide/registry_auth.html) nêu authorization token có thời hạn 12 giờ và scope gắn với IAM principal lấy token. Thiết kế refresh cần tính cả quyền IAM và cách cấp lại, không chỉ đặt một duration.

### 6.2. Đọc lại nguồn cũ không tạo token mới

Nếu Secret vẫn chứa token đã hết hạn, `credsexpire: 5m` chỉ khiến updater đọc lại cùng token đó nhiều hơn.

Nguồn phải được làm mới theo một cơ chế xác định:

- Secret được hệ thống cấp token cập nhật trước hạn.
- Script gọi hệ thống danh tính để lấy token mới.
- Một phương thức workload identity được tích hợp theo khả năng của registry và phiên bản.

Giảm thời gian cache xuống vài giây không sửa được một quy trình cấp token bị hỏng, nhưng có thể tạo thêm tải lên Kubernetes API hoặc identity provider.

### 6.3. Ví dụ helper cho ECR

Một helper minh họa, chỉ dùng trong môi trường đã có AWS CLI và danh tính được cấp quyền đúng:

~~~sh
#!/bin/sh
set -eu

token="$(aws ecr get-login-password --region "$AWS_REGION")"

if [ -z "$token" ]; then
  echo "Registry token acquisition returned an empty value" >&2
  exit 1
fi

printf 'AWS:%s\n' "$token"
~~~

Stdout của script là dữ liệu bí mật dành cho consumer; không chạy script vào một job in toàn bộ stdout ra log.

Ở registry configuration có thể tham chiếu helper:

~~~yaml
registries:
  - name: ECR lab
    prefix: 123456789012.dkr.ecr.ap-southeast-1.amazonaws.com
    api_url: https://123456789012.dkr.ecr.ap-southeast-1.amazonaws.com
    credentials: ext:/app/auth/registry-token.sh
    credsexpire: 10h
    limit: 3
    insecure: false
~~~

Account ID và region là giá trị minh họa. `10h` cũng là lựa chọn minh họa, cần kiểm chứng với tuổi token thực và chính sách của môi trường. Helper chỉ giải quyết cấp credential, không tự cấp quyền đọc mọi image repository.

### 6.4. Tải cấp token cũng cần được tính

Đặt script ở per-image level có thể làm nó chạy nhiều lần theo tập image được kiểm tra. Đặt ở registry level cùng cache thích hợp có thể giảm công việc cấp token, nếu một danh tính dùng chung là thiết kế phù hợp.

Không đánh đổi cô lập quyền giữa các đội chỉ để giảm số lần gọi identity provider. Chọn phạm vi danh tính trước, rồi tối ưu cache trong phạm vi đó.

## 7. Cấu hình registry và xác nhận process đã nhận cấu hình

Trong cách cài tham chiếu, registry configuration thường được đưa vào ConfigMap:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-image-updater-config
  namespace: argocd
data:
  registries.conf: |
    registries:
      - name: Team registry
        prefix: registry.example.com
        api_url: https://registry.example.com
        credentials: secret:argocd/registry-reader#credentials
        credsexpire: 30m
        limit: 3
        insecure: false
~~~

Cập nhật ConfigMap qua nguồn quản lý hạ tầng của bạn. Đừng áp một manifest rút gọn để làm mất các key khác đang được chart hoặc GitOps quản lý.

Cần kiểm tra:

- Container thực sự mount đúng ConfigMap/key chưa?
- Tham số trỏ tới đúng file `registries.conf` chưa?
- Process đã reload hoặc restart theo yêu cầu của release chưa?
- Log xác nhận đã nạp cấu hình đúng chưa?
- Registry prefix của image có chọn đúng endpoint này không?

[Tài liệu registry hiện hành](https://argocd-image-updater.readthedocs.io/en/stable/configuration/registries/) nêu rằng thay đổi registry configuration cần restart Pod để có hiệu lực trong cơ chế được mô tả. Không suy rằng file ConfigMap đã đổi là mọi client đang dùng cấu hình mới.

Khác biệt giữa ba thay đổi:

| Thay đổi | Điều phải kiểm chứng |
|---|---|
| Sửa credential value trong Secret | Cơ chế cache và lần đọc lại giá trị |
| Sửa registry configuration | Cách nạp lại cấu hình của process |
| Sửa Secret được đưa vào environment | Pod/process mới có nhận môi trường mới không? |

## 8. TLS là điều kiện bảo vệ credential trên đường truyền

Nếu registry dùng CA nội bộ, cấu hình trust phù hợp thay vì tắt xác minh chứng chỉ để xử lý lỗi authentication.

Fragment minh họa cho bản hỗ trợ:

~~~yaml
registries:
  - name: Private registry with internal CA
    prefix: registry.example.com
    api_url: https://registry.example.com
    credentials: secret:argocd/registry-reader#credentials
    ca_file: /app/certs/registry-ca.pem
    insecure: false
    credsexpire: 30m
    limit: 3
~~~

File CA phải thực sự được mount vào container ở đường dẫn đó. Cũng cần xác nhận hostname trong chứng chỉ và thời hạn chứng chỉ.

Không đổi `insecure: true` để che các lỗi như:

~~~text
certificate signed by unknown authority
certificate has expired
certificate is valid for a different hostname
~~~

Chúng có nguyên nhân khác nhau. Một token đúng không sửa được lỗi TLS; một TLS connection thành công cũng chưa chứng minh token có quyền đọc repository.

Nếu dùng proxy hoặc registry mirror, đánh giá endpoint nào thực sự nhận credential và endpoint nào chịu quota. Không giả định mọi proxy tự chuyển tiếp credential hoặc mọi mirror có cùng cơ chế xác thực như registry nguồn.

## 9. Giới hạn request mỗi giây khác với quota của nhà cung cấp

Có ít nhất ba loại ngân sách:

| Loại | Ví dụ ý nghĩa |
|---|---|
| Request rate | Tối đa một nhịp request mỗi giây hoặc phút |
| Pull quota theo cửa sổ | Một số thao tác được tính vào ngân sách theo thời gian |
| Giới hạn danh tính/IP/tổ chức | Nhiều client cùng chia sẻ một quota |
| Giới hạn identity provider | Số lần cấp token hoặc gọi dịch vụ xác thực |

Một cấu hình:

~~~yaml
limit: 3
~~~

không có nghĩa:

~~~text
chỉ kiểm tra ba image mỗi vòng
hoặc
chỉ pull ba lần mỗi ngày
~~~

Nó điều tiết request của endpoint trong updater. Một image hoặc một tag có thể cần nhiều request: liệt kê tag theo trang, lấy manifest, đọc metadata và xử lý xác thực.

Do đó, giảm `limit` có thể làm phẳng đợt request nhưng vẫn giữ gần như cùng tổng công việc trong một khoảng dài. Để giảm quota tiêu thụ, thường phải giảm số image/tag cần kiểm tra, tần suất hoặc độ tốn kém của strategy.

### 9.1. Khai báo limit dương tường minh

Trong ví dụ, luôn đặt `limit` là một số nguyên dương. Không dùng `0` như cách “không cho gọi registry”.

Ở [mã endpoint v1.4.1](https://github.com/argoproj-labs/argocd-image-updater/blob/v1.4.1/registry-scanner/pkg/registry/endpoints.go), giá trị không dương trong đường tạo endpoint được coi là không giới hạn theo cơ chế đó. Các đường mặc định và cấu hình tường minh cần được phân biệt.

Vì vậy, khi cần tạm ngừng kiểm tra một tập image, dùng cách điều khiển phạm vi hoặc controller được hỗ trợ bởi phiên bản. Đừng biến một giới hạn dự kiến bằng 0 thành lưu lượng không bị hạn chế.

### 9.2. Limit của một process không phải quota phân tán

Limiter được tạo trong endpoint của client đang chạy. Không mặc định hai instance updater, hai môi trường hoặc nhiều công cụ độc lập cùng chia sẻ một bộ đếm phân tán.

Nếu ba client độc lập cùng có `limit: 3`, tổng tải có thể cao hơn ba request/giây. Leader election hoặc phân chia ownership còn ảnh hưởng số instance thực hoạt động; cần đo, không đơn giản lấy số Pod nhân với limit.

Tính cả CI, node runtime, developer và các bot khác nếu registry/provider tính quota theo cùng tài khoản hoặc IP egress.

## 10. Ước lượng tải trước khi giảm interval

Một mô hình đơn giản cho một vòng kiểm tra:

~~~text
Q ≈ request liệt kê tag theo trang
   + request manifest/metadata của ứng viên
   + request liên quan xác thực và thao tác bổ sung
   + request phát sinh do retry
~~~

Với chu kỳ mục tiêu `T` giây:

~~~text
request trung bình dự kiến ≈ Q / T
~~~

Đây là ước lượng thiết kế. Cache, số repository duy nhất, strategy, platform, phiên bản và response của registry đều có thể làm giá trị thực khác đi.

### 10.1. Ví dụ ngân sách giả định

Giả sử một phép đo lab cho thấy mỗi vòng có khoảng 600 request và nhóm muốn kiểm tra mỗi 300 giây.

~~~text
600 / 300 = 2 request/giây trung bình
~~~

Nếu endpoint có `limit: 3`, vẫn cần dự phòng cho biến động, retry và client khác. Nếu hạ limit xuống 1, chỉ riêng 600 request đã cần khoảng 600 giây theo nhịp đó, chưa tính latency và công việc khác.

Điều này có thể làm tăng độ trễ kiểm tra. Không kết luận updater “bỏ sót phiên bản” chỉ vì một vòng chưa hoàn tất trong chu kỳ mà bạn kỳ vọng.

### 10.2. Chu kỳ và concurrency là hai nút khác nhau

Chu kỳ kiểm tra quyết định mức độ thường xuyên có nhu cầu quét lại. Concurrency quyết định số công việc có thể đang diễn ra; limiter điều tiết request ở endpoint.

Tăng worker không làm quota tăng. Giảm interval không làm registry phản hồi nhanh hơn. Khi một nút nghẽn đã bão hòa, cả hai thay đổi có thể tăng queue, retry hoặc áp lực tài nguyên.

[Tham chiếu lệnh run](https://argocd-image-updater.readthedocs.io/en/stable/install/cmd/run/) mô tả `--interval` và cấu hình liên quan. Đối chiếu precedence giữa flag, biến môi trường và mặc định của release khi xác định chu kỳ đang dùng.

## 11. Strategy và tag policy ảnh hưởng số request

Một strategy chọn theo semver có nhu cầu metadata khác strategy chọn theo thời gian build. Với `newest-build`, client có thể cần đọc metadata của nhiều ứng viên để xác định thứ tự.

[Tài liệu update strategies](https://argocd-image-updater.readthedocs.io/en/stable/basics/update-strategies/) lưu ý rằng đọc manifest cho chiến lược theo build có thể tiêu tốn pull quota ở nhà cung cấp như Docker Hub.

Các biện pháp nên xem xét:

- Chỉ chọn đúng Application và image cần quản lý.
- Dùng constraint hoặc tag filter phản ánh phạm vi được phép.
- Giữ một quy ước phát hành có thể lựa chọn rõ ràng.
- Đánh giá số tag và số trang thực tế.
- Chọn strategy theo nhu cầu nghiệp vụ thay vì dùng “mới nhất” không giới hạn.
- Tránh nhiều updater độc lập cùng quét và ghi một tập ứng dụng.
- Cân nhắc registry mirror hoặc cơ chế cache được tổ chức vận hành đúng cách.

Bộ lọc tag có thể giảm số ứng viên cần xử lý sâu, nhưng không bảo đảm loại bỏ mọi request liệt kê tag. Cần đo request thực để biết tác dụng.

Không khai báo thứ tự tag do registry trả về là đã sắp theo thời gian nếu registry không bảo đảm điều đó. Một tối ưu giả định sai thứ tự có thể làm chọn sai image, dù số request giảm.

## 12. Docker Hub: phân biệt pull limit và abuse limit

Không phải mọi lỗi `429` ở Docker Hub đều có cùng nguyên nhân.

[Tài liệu usage của Docker Hub](https://docs.docker.com/docker-hub/usage/) phân biệt abuse rate limit với pull rate limit. Abuse limit có thể liên quan tổng request theo IP/subnet; pull limit có quy tắc tính riêng theo loại truy cập và tài khoản.

Điều này có nghĩa:

- Xác thực có thể thay đổi cách tính quota pull theo chính sách provider.
- Xác thực không tự loại bỏ mọi giới hạn abuse.
- Nhiều hệ thống dùng chung NAT có thể cùng ảnh hưởng một ngân sách.
- Giới hạn request của updater chỉ là một phần trong tổng lưu lượng.

Không giữ cố định một con số quota lấy từ hướng dẫn cũ. Khi thiết kế capacity, đọc chính sách hiện hành cho gói và danh tính đang dùng.

Theo [hướng dẫn troubleshooting Docker Hub](https://docs.docker.com/docker-hub/troubleshoot/), cần đọc cả nội dung lỗi để phân biệt loại throttling, đồng thời xử lý các pipeline tạo request lặp và dùng backoff phù hợp.

Giải pháp là giảm và điều phối tải, dùng đúng danh tính và ngân sách, hoặc thay đổi kiến trúc phù hợp. Tạo một vòng retry rất nhanh không khôi phục quota đã hết.

## 13. Xử lý 401, 403 và 429 theo đúng nguyên nhân

| Dấu hiệu | Điều cần kiểm tra | Không nên mặc định |
|---|---|---|
| Lỗi DNS/timeout | Network, proxy, egress, endpoint | Token sai |
| Lỗi TLS | CA, hostname, hạn chứng chỉ | Registry permission sai |
| 401 cuối quá trình auth | Credential, expiry, challenge/token exchange | Mọi 401 đều là sự cố |
| 403 | Scope, repository permission, policy provider | Chỉ cần retry |
| 404 | Tên repository/tag và cách provider biểu diễn quyền truy cập | Image chắc chắn không tồn tại |
| 429 | Quota/rate limit và client dùng chung | Đổi password là hết |
| 5xx | Registry, gateway hoặc dịch vụ phụ thuộc | Manifest của ứng dụng sai |

### 13.1. Một 401 ban đầu có thể thuộc handshake bình thường

Docker Registry API có thể yêu cầu client thực hiện quy trình challenge/token. Một response 401 ở bước khám phá không tự chứng minh credential hỏng nếu client tiếp tục hoàn thành xác thực.

Quan sát kết quả cuối cùng của thao tác và chuỗi request liên quan. Ngược lại, một vòng liên tục kết thúc bằng 401 hoặc denied không nên bị che bằng retry vô hạn.

### 13.2. Retry có giới hạn và phụ thuộc phiên bản

Ở [client registry v1.4.1](https://github.com/argoproj-labs/argocd-image-updater/blob/v1.4.1/registry-scanner/pkg/registry/client.go), một đường xử lý retry một số GET/HEAD khi gặp 429 có giới hạn số lần và thời gian chờ từ `Retry-After` bị chặn trên.

Đó không phải lời hứa công cụ sẽ chờ hết mọi quota nhiều giờ hoặc retry vô hạn. Bản khác có thể có hành vi khác. Khi quota không thể phục hồi trong một vòng xử lý ngắn, cần điều chỉnh tải hoặc chờ theo quy tắc của provider.

Nếu có script vận hành hoặc job kiểm tra bên ngoài, không bọc chúng trong vòng lặp retry không giới hạn. Có thể làm tăng tải ngay khi registry đang yêu cầu giảm tải.

### 13.3. Tách lỗi credential khỏi “không có ứng viên”

Không đọc được tag list khác với tag list hợp lệ nhưng không có version phù hợp. Báo cáo nên ghi rõ:

~~~text
registry_access: FAIL
candidate_selection: NOT_COMPLETED
~~~

thay vì:

~~~text
no new image
~~~

Nếu không phân biệt, một token hết hạn có thể bị hiểu nhầm là hệ thống đang ở version mới nhất.

## 14. Xoay credential với bằng chứng đã dùng giá trị mới

Một quy trình có thể kiểm tra được gồm:

1. Xác định tất cả nguồn credential có hiệu lực, kể cả per-image override.
2. Tạo credential mới với quyền đọc cần thiết.
3. Kiểm tra credential mới trên repository lab hoặc repository mục tiêu theo phạm vi được phép.
4. Cập nhật Secret hoặc nguồn cấp token.
5. Thực hiện reload, restart hoặc chờ cache refresh theo cơ chế đã chọn.
6. Quan sát một lần truy vấn mới thành công bằng danh tính/credential mới.
7. Thu hồi credential cũ khi điều kiện chuyển đổi đã đạt.
8. Theo dõi lỗi sau thu hồi và giữ record của đợt xoay.

Không chỉ dựa vào thời điểm Secret đổi để kết luận updater đã chuyển credential. Một process còn cache hoặc một override khác có thể vẫn dùng giá trị cũ.

Bằng chứng có thể gồm audit phía registry, log nguồn cấp token và một lần kiểm tra mới đã gắn đúng phiên bản nguồn credential. Không lưu token thật vào record.

Ví dụ record:

~~~text
registry: registry.example.com
source: secret:argocd/registry-reader#credentials
change_id: registry-rotation-42
source_updated_at: <timestamp>
consumer_refresh_method: <cache refresh hoặc rollout>
fresh_query_result: <thành công/thất bại>
old_credential_revoked_at: <timestamp nếu đã thực hiện>
observed_errors_after_rotation: <kết quả>
~~~

Với provider dùng bearer token trung gian hoặc có thời gian lan truyền thu hồi, kiểm tra cơ chế của provider khi xác định ý nghĩa “credential cũ đã mất hiệu lực”. Không suy từ một connection cũ còn thành công rằng Secret chưa đổi.

Nếu rotation hỏng, xác định bước thất bại: cấp token, đọc Secret, reload, network hay scope. Khôi phục theo kế hoạch cụ thể; đừng tạo hàng loạt token mới mà không biết consumer đang dùng nguồn nào.

## 15. Thực hành kiểm tra registry mà không ghi thay đổi ứng dụng

Lệnh `test` của Image Updater dùng để kiểm tra registry và lựa chọn image. Bắt đầu bằng help của đúng binary:

~~~bash
argocd-image-updater version
argocd-image-updater test --help
~~~

Ví dụ dùng file cấu hình registry của lab:

~~~bash
argocd-image-updater test registry.example.com/team/catalog \
  --registries-conf-path ./registries.conf \
  --update-strategy semver \
  --semver-constraint '~1.4.0' \
  --platforms linux/amd64 \
  --rate-limit 3 \
  --loglevel info
~~~

Thay image và platform bằng môi trường thật. Cố ý đặt `--rate-limit` trong lệnh test: [tham chiếu lệnh test](https://argocd-image-updater.readthedocs.io/en/stable/install/cmd/test/) có option ghi đè giới hạn registry configuration. Không giả định lệnh test luôn dùng đúng limit từ file nếu option hoặc mặc định CLI khác.

Nếu reference là Kubernetes Secret, lệnh chạy trên workstation cần kết nối và quyền phù hợp tới cluster đó. Thành công trên laptop bằng một biến môi trường riêng không chứng minh Pod controller đang có cùng credential.

Lệnh test không cần tạo commit hoặc sync workload để kiểm tra truy cập registry. Tuy vậy nó vẫn tạo lưu lượng thật; chỉ chạy trên repository và tần suất phù hợp.

### 15.1. Các tình huống cần thử trong lab

| Tình huống | Thay đổi có kiểm soát | Kết quả cần quan sát |
|---|---|---|
| Credential đúng | Dùng reader hợp lệ | Đọc được repository và chọn ứng viên phù hợp |
| Không có quyền repository | Dùng reader lab không được cấp repo đó | Báo lỗi access/scope, không báo “không có version mới” |
| Secret reference sai | Trỏ tới tên/key không có trong lab | Lỗi nguồn credential |
| Per-image override | Dùng một reference riêng | Chứng minh override được dùng |
| Token được thay mới | Cập nhật nguồn theo quy trình lab | Truy vấn mới dùng nguồn mới sau refresh phù hợp |
| Limit thấp | Chọn limit dương thấp hơn | Thời gian kiểm tra tăng, request được điều tiết |
| Nhiều client | Quan sát hai client được phép | Tổng tải không được nhầm là một limiter chung |
| Provider throttling mô phỏng | Dùng test registry/proxy do nhóm kiểm soát | Phân loại 429 và retry đúng phạm vi |

Không cố tình làm cạn quota registry dùng chung để chứng minh bài học. Có thể dùng log đã có, một test registry hoặc môi trường mô phỏng được quản lý.

### 15.2. Ghi số liệu thực

Một bảng hữu ích:

~~~text
image/repository:
strategy:
platforms:
credential source reference:
credential cache duration:
client rate limit:
observed requests per check:
check duration:
HTTP error counts:
candidate result:
shared clients/egress:
~~~

Không điền số request theo giả định “một image bằng một request”. Đo cùng một workload trong điều kiện cache lạnh và cache đã có dữ liệu nếu cần hiểu cả hai trạng thái.

## 16. Quan sát vận hành và điều chỉnh ngân sách

Các tín hiệu cần có thể bao gồm:

- Lần kiểm tra thành công gần nhất theo registry hoặc tập ứng dụng.
- Lỗi đọc credential, token expiry hoặc repository permission.
- Tỷ lệ và loại response 429.
- Request thực tế theo endpoint và danh tính nếu provider cung cấp.
- Thời gian hoàn thành vòng kiểm tra.
- Số ứng viên/tag được xử lý.
- Tần suất cấp token và lỗi identity provider.
- Thay đổi cấu hình limit/interval trong cùng thời gian.

Tên metric và label cụ thể cần đối chiếu với bản triển khai. Không đặt một tên metric tự nghĩ ra vào dashboard rồi coi dữ liệu trống là hệ thống không có lỗi.

Một cảnh báo “không có image update” thường thiếu ngữ cảnh: registry có thể thực sự không có phiên bản mới. Cảnh báo “không có lần đọc registry thành công trong khoảng đã thống nhất” gần với vấn đề authentication hoặc availability hơn, nếu metric đó được đo đúng.

Khi gặp 429, một trình tự điều chỉnh hợp lý là:

~~~text
Xác định quota nào bị chạm
  → thống kê các client dùng chung
  → kiểm tra vòng retry lỗi
  → giảm công việc không cần thiết
  → đặt limit/interval phù hợp
  → đo lại độ trễ kiểm tra và số lỗi
~~~

Đừng tăng limit và worker chỉ vì updater đang kiểm tra chậm mà chưa biết registry là nút nghẽn. Cũng đừng hạ limit quá thấp rồi bỏ qua việc mục tiêu phát hiện image không còn đạt.

## 17. Tiêu chí hoàn thành

Một cấu hình đáp ứng mục tiêu bài học khi đội ngũ có thể chứng minh:

1. Mỗi image sử dụng đúng registry endpoint và nguồn credential có hiệu lực.
2. Credential chỉ có quyền cần thiết, nằm đúng phạm vi namespace và được controller đọc hợp lệ.
3. Token mới được consumer sử dụng theo một cơ chế cache/reload đã kiểm chứng.
4. `credsexpire` phù hợp vòng đời nguồn credential, có khoảng dự phòng.
5. `limit` được đặt rõ ràng bằng số dương và không bị hiểu nhầm thành quota theo ngày hoặc số image.
6. Tổng tải đã tính các client và danh tính/IP dùng chung.
7. Lỗi authentication, permission, TLS và throttling được phân biệt với việc không có ứng viên.
8. Kiểm tra registry được tách khỏi write-back và runtime image pull.
9. Có số liệu để cân bằng độ trễ phát hiện image với ngân sách truy vấn.

Khi đó, xác thực và rate limit trở thành hai phần có thể vận hành, đo lường và thay đổi có căn cứ. Updater đọc được đúng nguồn bằng đúng danh tính, còn tần suất truy vấn nằm trong khả năng của registry và yêu cầu phân phối ứng dụng.
