# Xem trước thay đổi và giới hạn giữa kế hoạch với thực tế

Trong hệ thống khai báo trạng thái mong muốn (desired state), người vận hành mô tả trạng thái cần đạt, còn công cụ hoặc controller so sánh trạng thái đó với trạng thái đang quan sát được để xác định việc cần làm. Trước khi thực hiện, nhiều công cụ có thể tạo một bản xem trước (preview), bản khác biệt (diff) hoặc kế hoạch (plan) cho biết những thay đổi dự kiến.

Preview giúp người vận hành hiểu hệ thống định tạo, sửa, thay thế hay xóa tài nguyên nào. Tuy nhiên, bản kế hoạch chỉ phản ánh thông tin mà công cụ đã đọc và các giả định tại thời điểm lập kế hoạch. Khi môi trường thay đổi, quyền truy cập khác đi, API trả dữ liệu khác hoặc bước thực thi gặp lỗi, kết quả thực tế có thể khác kế hoạch.

Bài này giải thích cách đọc plan/diff, phân biệt preview với apply, nhận biết các giá trị chưa xác định, phát hiện drift, xử lý khoảng thời gian giữa kiểm tra và thực thi, cũng như kiểm chứng trạng thái sau khi áp dụng. Các ví dụ tập trung vào Terraform và Kubernetes; nguyên tắc cũng áp dụng cho công cụ triển khai cấu hình và controller desired-state khác.

## 1. Desired state, current state và phần chênh lệch

Một hệ thống desired-state có ít nhất hai khái niệm:

- **Desired state:** trạng thái mà người dùng hoặc hệ thống quản lý khai báo cần đạt.
- **Current/observed state:** trạng thái công cụ đang quan sát từ tài nguyên, API hoặc hệ thống đích.

Ví dụ, cấu hình khai báo một dịch vụ cần có ba bản sao (replicas), còn cụm Kubernetes hiện chỉ có hai Pod sẵn sàng. Phần chênh lệch cho biết hệ thống chưa đạt trạng thái mong muốn.

~~~mermaid
flowchart LR
    D["Desired state"] --> C["So sánh / tính diff"]
    O["Observed state"] --> C
    C --> P["Kế hoạch thay đổi"]
    P --> A["Apply / reconcile"]
    A --> O2["Observed state mới"]
    O2 --> C
~~~

Một cách biểu diễn khái niệm:

\[
\Delta = DesiredState - ObservedState
\]

Phép trừ ở đây không nhất thiết là phép trừ số học. Nó là phép so sánh cấu trúc để xác định thuộc tính nào thiếu, khác hoặc không còn cần thiết.

### 1.1. Vì sao cần preview?

Thay đổi hạ tầng và cấu hình có thể ảnh hưởng dịch vụ đang chạy. Preview giúp:

- Biết tài nguyên nào sẽ được tạo, cập nhật, thay thế hoặc xóa.
- Phát hiện thay đổi ngoài dự kiến trước khi ghi vào môi trường thật.
- Hiểu tác động dây chuyền do phụ thuộc giữa tài nguyên.
- Kiểm tra thay đổi có phù hợp yêu cầu và quyền hạn hay không.
- Lưu bằng chứng để review, phê duyệt hoặc kiểm toán.

Preview đặc biệt có giá trị khi thay đổi liên quan đến mạng, lưu trữ, quyền truy cập, cơ sở dữ liệu, số lượng máy chủ hoặc tài nguyên dùng chung.

### 1.2. Preview không phải trạng thái mới

Khi công cụ tạo plan, nó đang mô tả một tập hành động dự kiến. Tài nguyên chưa nhất thiết được thay đổi. Sau bước apply, hệ thống mới bắt đầu thực hiện các thao tác ghi hoặc gửi yêu cầu đến API.

Do đó, cần phân biệt:

| Khái niệm | Câu hỏi được trả lời |
|---|---|
| Preview/plan | Nếu thực hiện theo kế hoạch này, công cụ dự kiến làm gì? |
| Apply | Công cụ thực hiện những thay đổi nào? |
| Reconcile | Hệ thống tiếp tục quan sát và điều chỉnh thế nào để tiến gần desired state? |
| Verify | Trạng thái thực tế sau thực thi có đạt yêu cầu không? |

Một lệnh preview thành công không chứng minh rằng thay đổi đã được áp dụng. Một lệnh apply kết thúc thành công cũng chưa chắc chứng minh ứng dụng đã sẵn sàng phục vụ người dùng.

## 2. Vòng đời từ khai báo đến kiểm chứng

Một quy trình triển khai an toàn thường có các giai đoạn:

1. Đọc cấu hình desired state và biến đầu vào.
2. Đọc trạng thái hiện tại từ hệ thống đích hoặc state store.
3. Tính toán khác biệt và phụ thuộc.
4. Tạo plan/diff cùng cảnh báo và giá trị chưa xác định.
5. Review tác động, chính sách và quyền thực hiện.
6. Apply kế hoạch đã được chấp thuận.
7. Quan sát tiến trình và trạng thái tài nguyên.
8. Kiểm chứng trạng thái thực tế, rồi tiếp tục reconcile nếu cần.

~~~mermaid
flowchart TD
    A["Khai báo desired state"] --> B["Đọc current state"]
    B --> C["Tính diff / plan"]
    C --> D["Review và phê duyệt"]
    D --> E{"Plan còn hợp lệ?"}
    E -->|Không| B
    E -->|Có| F["Apply"]
    F --> G["Quan sát tài nguyên"]
    G --> H{"Đạt điều kiện mong muốn?"}
    H -->|Có| I["Hoàn tất và lưu bằng chứng"]
    H -->|Chưa| J["Chẩn đoán / reconcile tiếp"]
    J --> G
~~~

Không phải công cụ nào cũng có đủ các bước dưới cùng một tên lệnh. Một số công cụ gộp đọc trạng thái và tạo plan; một số controller liên tục reconcile mà không có bước apply thủ công. Dù giao diện khác nhau, vẫn nên giữ ranh giới rõ giữa dự đoán, phê duyệt, thực thi và xác minh.

## 3. Plan và diff thể hiện điều gì?

Plan thường liệt kê các thay đổi mà công cụ dự định thực hiện. Các loại thay đổi phổ biến:

| Loại thay đổi | Ý nghĩa |
|---|---|
| Create | Tạo tài nguyên chưa tồn tại |
| Update in-place | Sửa thuộc tính của tài nguyên hiện có |
| Replace | Xóa/tạo lại hoặc tạo mới rồi thay thế tài nguyên cũ |
| Delete | Xóa tài nguyên không còn được khai báo hoặc được yêu cầu xóa |
| No-op | Không cần thay đổi theo mô hình hiện tại |
| Read/refresh | Đọc dữ liệu hoặc cập nhật thông tin quan sát; không nhất thiết là thay đổi tài nguyên |

Tên ký hiệu và cách hiển thị phụ thuộc công cụ. Ví dụ, Terraform thường dùng các ký hiệu trong plan để thể hiện create, update, destroy hoặc replace; Kubernetes diff thể hiện khác biệt giữa cấu hình gửi lên và đối tượng hiện tại theo cơ chế apply.

### 3.1. Đọc thay đổi theo thuộc tính

Giả sử cấu hình mong muốn một Deployment có ba replica, image phiên bản 2.4 và giới hạn CPU 500m. Trạng thái hiện tại có hai replica, image 2.3 và giới hạn CPU 300m.

Một diff khái niệm:

~~~diff
replicas: 2 -> 3
image: app:2.3 -> app:2.4
cpu_limit: 300m -> 500m
~~~

Không nên chỉ đếm số dòng thay đổi. Cần xem:

- Tài nguyên nào bị ảnh hưởng?
- Thuộc tính nào là bắt buộc hay nhạy cảm?
- Có thay đổi nào buộc tạo lại tài nguyên?
- Tài nguyên phụ thuộc nào cũng bị tác động?
- Có thuộc tính nào bị xóa hoặc trở về mặc định?
- Thay đổi có ảnh hưởng tính sẵn sàng hoặc dữ liệu hay không?

### 3.2. Thay đổi thay thế có thể nguy hiểm hơn cập nhật

Một thuộc tính có thể cập nhật tại chỗ, nhưng thuộc tính khác yêu cầu tạo lại tài nguyên. Ví dụ, thay đổi một định danh mạng hoặc thuộc tính bất biến của volume có thể khiến công cụ đề xuất replace.

Replace có thể dẫn đến:

- Gián đoạn dịch vụ.
- Mất dữ liệu nếu tài nguyên lưu trữ bị xóa sai cách.
- Thay đổi địa chỉ IP, endpoint hoặc định danh.
- Tác động dây chuyền tới tài nguyên phụ thuộc.
- Chi phí tăng do tạo tài nguyên mới trước khi xóa tài nguyên cũ.

Khi plan cho biết replace hoặc delete, cần đọc rõ thứ tự và chính sách lifecycle. Không suy ra mức độ an toàn chỉ từ việc công cụ có thể thực hiện thao tác đó.

### 3.3. Plan có thể chứa thay đổi gián tiếp

Một thay đổi đầu vào nhỏ có thể ảnh hưởng nhiều tài nguyên. Ví dụ, thay subnet có thể kéo theo route table, network interface, firewall rule hoặc địa chỉ gắn với máy ảo.

Vì vậy, review cần nhìn toàn bộ plan và quan hệ phụ thuộc, không chỉ dòng cấu hình người viết vừa sửa.

## 4. Ví dụ Terraform: plan trước apply

Terraform mô tả hạ tầng bằng cấu hình khai báo. Một cấu hình nhỏ:

~~~hcl
variable "instance_count" {
  type    = number
  default = 2
}

resource "example_instance" "app" {
  count = var.instance_count

  name = format("app-%d", count.index + 1)
  size = "small"
}
~~~

Giả sử trạng thái hiện tại có hai instance, còn người vận hành đổi instance_count thành 3. Có thể chạy:

~~~bash
terraform plan
~~~

Plan sẽ đọc cấu hình, state và dữ liệu từ provider để tính toán các thao tác dự kiến. Trong trường hợp đơn giản, nó có thể cho biết sẽ tạo thêm một instance.

Khi muốn lưu kế hoạch để review và áp dụng chính kế hoạch đó:

~~~bash
terraform plan -out=tfplan
terraform show tfplan
terraform apply tfplan
~~~

Lưu ý:

- terraform plan thông thường chỉ tạo kế hoạch, không thực hiện thay đổi hạ tầng.
- Tùy chọn -out lưu một saved plan để dùng lại.
- terraform show giúp đọc nội dung saved plan.
- terraform apply tfplan yêu cầu Terraform thực hiện kế hoạch đã lưu, thay vì tự tạo một plan mới từ đầu theo cách gọi apply không có file plan.

Saved plan giúp nối bước review với bước apply cụ thể. Tuy vậy, nó không đóng băng thế giới bên ngoài: API, quyền, tài nguyên, state hoặc điều kiện môi trường vẫn có thể thay đổi và khiến apply thất bại hoặc phải xử lý khác theo bảo đảm của Terraform/provider.

### 4.1. Plan không có file lưu và saved plan

Có hai cách làm phổ biến:

~~~bash
terraform plan
terraform apply
~~~

Trong quy trình này, lệnh apply không nhận saved plan sẽ tạo kế hoạch mới theo trạng thái mà nó đọc tại thời điểm apply. Vì vậy, plan vừa review trước đó không nhất thiết chính là plan được thực thi.

Với quy trình cần review chính xác:

~~~bash
terraform plan -out=tfplan
terraform show tfplan
terraform apply tfplan
~~~

Saved plan gắn review với một bản kế hoạch cụ thể. Nếu trạng thái liên quan thay đổi sau khi tạo saved plan, Terraform có thể từ chối apply do plan đã cũ. Khi đó cần tạo và review plan mới thay vì cố áp dụng bản không còn phù hợp.

### 4.2. Saved plan là dữ liệu nhạy cảm

File plan có thể chứa giá trị cấu hình và dữ liệu nhạy cảm mà Terraform cần để biểu diễn kế hoạch. Việc đánh dấu giá trị là sensitive trong output không có nghĩa mọi bản lưu đều không chứa giá trị đó.

Hãy:

- Giới hạn quyền đọc file plan.
- Không đưa file plan vào nơi lưu công khai.
- Không đính kèm plan vào log hoặc ticket công khai nếu chưa rà soát.
- Dùng thời hạn lưu và quy trình xóa phù hợp.
- Bảo vệ state và backend theo cùng mức độ nhạy cảm.

### 4.3. Giá trị chưa xác định (unknown values)

Một số giá trị chỉ biết sau khi tài nguyên khác được tạo hoặc provider trả kết quả. Ví dụ, địa chỉ IP hoặc ID do nhà cung cấp cấp có thể chưa biết lúc plan.

Plan có thể biểu diễn các thuộc tính đó là unknown hoặc “known after apply”. Đây không phải lỗi; đó là thông tin mà công cụ chưa thể xác định tại thời điểm lập kế hoạch.

Tuy nhiên, nếu unknown nằm ở thuộc tính quan trọng đối với review, người phê duyệt cần hiểu giới hạn:

- Không thể xác nhận giá trị cuối cùng trước apply.
- Một thuộc tính phụ thuộc unknown có thể làm các thay đổi phía sau chưa thể tính chính xác.
- Cần xác minh giá trị sau khi tài nguyên được tạo.
- Nếu unknown có thể ảnh hưởng an toàn, quyền truy cập hoặc chi phí, có thể cần tách thay đổi thành nhiều giai đoạn.

## 5. Ví dụ Kubernetes: diff và server-side dry-run

Kubernetes sử dụng API server để nhận và lưu các object như Deployment, Service, ConfigMap. Manifest biểu đạt trạng thái mong muốn; controller trong cluster tiếp tục quan sát và điều chỉnh các object phụ thuộc để tiến tới trạng thái đó.

Ví dụ manifest:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: example/web:2.4
~~~

### 5.1. Xem khác biệt

Có thể dùng:

~~~bash
kubectl diff -f deployment.yaml
~~~

Lệnh này hiển thị khác biệt dự kiến giữa cấu hình được cung cấp và object đang lưu trên API server theo cơ chế server-side apply/dry-run mà kubectl sử dụng.

Nó hữu ích để review:

- Replicas thay đổi.
- Image hoặc cấu hình container thay đổi.
- Label, annotation hoặc selector thay đổi.
- Trường nào bị thêm, sửa hoặc loại bỏ theo semantics của apply.

### 5.2. Server-side dry-run

Có thể gửi yêu cầu apply ở chế độ server-side dry-run:

~~~bash
kubectl apply --dry-run=server -f deployment.yaml
~~~

API server xử lý yêu cầu như một thao tác thử, có thể chạy validation, defaulting và admission logic được hỗ trợ, nhưng không lưu thay đổi object vào kho dữ liệu cluster.

So sánh ba thao tác:

| Lệnh | Mục đích | Có ghi object vào cluster? |
|---|---|---|
| kubectl diff -f ... | Xem khác biệt dự kiến | Không |
| kubectl apply --dry-run=server -f ... | Kiểm tra yêu cầu ở API server mà không lưu | Không |
| kubectl apply -f ... | Gửi thay đổi thật | Có, nếu được chấp nhận |

Dry-run server-side không thay thế apply thật. Nó không bảo đảm controller sẽ tạo Pod thành công, image tải được, volume mount được hoặc ứng dụng trở nên Ready.

### 5.3. Admission webhook và dry-run

Kubernetes admission webhook có khai báo side effects. Để tương thích dry-run, webhook cần khai báo side effect phù hợp, thường là None hoặc NoneOnDryRun theo hợp đồng API. Nếu webhook không hỗ trợ dry-run, API server có thể từ chối yêu cầu dry-run thay vì gọi một webhook có thể gây tác dụng phụ.

Điều này cho thấy dry-run phụ thuộc vào các thành phần tham gia xử lý yêu cầu. Một dry-run thành công xác nhận một số bước API đã chấp nhận request, không chứng minh toàn bộ quy trình triển khai sau đó sẽ thành công.

## 6. Preview không có cùng mức bảo đảm ở mọi công cụ

Từ “dry-run” hoặc “plan” có thể mang ý nghĩa khác nhau tùy hệ thống.

| Kiểu preview | Nó thường kiểm tra gì? | Giới hạn |
|---|---|---|
| Local/static plan | Phân tích cấu hình, biểu thức và phụ thuộc cục bộ | Có thể thiếu dữ liệu từ hệ thống đích |
| Provider-aware plan | Đọc state và hỏi provider để dự đoán thay đổi | Provider/API có thể thay đổi sau đó |
| Server-side dry-run | Gửi request thử tới API server và chạy validation/admission tương thích | Không lưu object, không mô phỏng toàn bộ controller hoặc runtime |
| Client-side dry-run | Mô phỏng một phần xử lý ở client | Không phản ánh đầy đủ defaulting, policy hoặc trạng thái server |
| Mock/simulation | Chạy trên dữ liệu hoặc môi trường mô phỏng | Độ chính xác phụ thuộc mô hình và dữ liệu mô phỏng |

Khi đọc kết quả preview, hãy hỏi:

1. Công cụ có đọc current state thật không?
2. Có gọi API hoặc provider thật không?
3. Có chạy admission, validation hoặc policy ở server không?
4. Có thực hiện side effect nào không?
5. Có bao gồm controller và tác vụ bất đồng bộ không?
6. Phần nào chỉ là dự đoán hoặc mô phỏng?

Không nên suy ra “dry-run không có tác dụng phụ” chỉ từ tên lệnh. Cần đọc hợp đồng của công cụ và plugin tích hợp.

## 7. Drift: thực tế đã lệch khỏi cấu hình hoặc state

**Configuration drift** xảy ra khi trạng thái thực tế khác với trạng thái mà cấu hình hoặc hệ thống quản lý kỳ vọng.

Drift có thể xuất hiện do:

- Người vận hành sửa tài nguyên trực tiếp trên console.
- Một hệ thống khác cập nhật cùng tài nguyên.
- Controller khác thay đổi trường dùng chung.
- Provider tự cập nhật thuộc tính hoặc trạng thái.
- Tài nguyên được tạo/xóa ngoài công cụ quản lý.
- State file không còn phản ánh chính xác hạ tầng.
- Một thay đổi thủ công được thực hiện trong lúc pipeline đang chạy.

### 7.1. Drift giữa desired state và observed state

Ví dụ, manifest mong muốn ba replica nhưng người vận hành sửa Deployment thành năm replica. Lần reconcile tiếp theo có thể đưa số replica về ba nếu trường đó do controller quản lý.

Trong Terraform, nếu hạ tầng bị sửa ngoài Terraform, một plan có refresh có thể phát hiện khác biệt giữa state/configuration và provider. Công cụ có thể đề xuất cập nhật hoặc sửa lại tài nguyên theo cấu hình.

### 7.2. Phân biệt drift với thay đổi mong muốn

Không phải mọi khác biệt đều là lỗi. Một thay đổi có thể là:

- Drift ngoài quy trình.
- Thay đổi hợp lệ được phê duyệt nhưng chưa cập nhật cấu hình.
- Giá trị do hệ thống tự sinh.
- Trường do controller khác sở hữu.
- Sai lệch tạm thời trong quá trình hội tụ.

Trước khi “sửa drift”, cần xác định nguồn chân lý (source of truth) cho thuộc tính đó. Nếu hai controller cùng quản lý một trường, chúng có thể liên tục ghi đè nhau.

### 7.3. Refresh và reconcile

Refresh đọc trạng thái hiện tại để cập nhật hiểu biết của công cụ. Reconcile so sánh trạng thái quan sát với desired state và thực hiện hành động để giảm chênh lệch.

Hai hoạt động liên quan nhưng không đồng nghĩa:

- Refresh có thể chỉ cập nhật state hoặc dữ liệu quan sát.
- Reconcile có thể tạo/sửa/xóa tài nguyên để tiến gần desired state.

Một lần refresh không tự sửa drift. Một lần reconcile cũng không đảm bảo mọi tài nguyên hội tụ ngay lập tức.

## 8. Khoảng cách thời gian giữa plan và apply

Plan được tạo tại một thời điểm. Apply xảy ra sau đó. Trong khoảng này, môi trường có thể thay đổi.

Ví dụ:

1. Pipeline A đọc thấy còn đủ quota và lập plan tạo hai máy ảo.
2. Pipeline B tạo thêm máy ảo khác, tiêu thụ quota.
3. Pipeline A áp dụng plan cũ.
4. Provider từ chối tạo máy vì quota không còn đủ.

Plan ban đầu có thể hoàn toàn hợp lý theo dữ liệu lúc tạo, nhưng điều kiện đã thay đổi trước khi thực thi.

### 8.1. Time-of-check to time-of-use (TOCTOU)

Đây là khoảng cách giữa lúc kiểm tra điều kiện và lúc sử dụng kết quả kiểm tra. Nếu tài nguyên thay đổi giữa hai thời điểm, quyết định dựa trên kiểm tra cũ có thể không còn đúng.

Các cách giảm rủi ro:

- Dùng saved plan hoặc artifact gắn với lần review cụ thể.
- Dùng state locking nếu backend và công cụ hỗ trợ.
- Giới hạn thời gian từ plan đến apply.
- Tạo plan mới nếu có thay đổi liên quan.
- Kiểm tra lại trạng thái và quyền ngay trước thao tác nhạy cảm.
- Điều phối để tránh nhiều pipeline cùng sửa một tập tài nguyên.

Lock thường chỉ bảo vệ một phạm vi state hoặc thao tác mà công cụ quản lý. Nó không ngăn mọi thay đổi thủ công trên cloud console hoặc thay đổi từ hệ thống bên ngoài.

### 8.2. Plan có thể trở nên stale

Một plan stale là kế hoạch được tạo từ trạng thái không còn phù hợp với môi trường hiện tại. Dấu hiệu:

- State serial/version đã thay đổi.
- Tài nguyên phụ thuộc bị thay đổi.
- Provider trả dữ liệu khác.
- Biến hoặc file cấu hình đã đổi.
- Quyền hoặc policy không còn giống lúc plan.

Khi plan không còn hợp lệ, nên refresh/replan và review lại. Không nên cố dùng artifact cũ chỉ vì nó từng được phê duyệt.

### 8.3. Phê duyệt cũng có thời hạn

Một bản phê duyệt không phải giấy phép vô thời hạn. Nếu plan thay đổi, tài nguyên bị drift hoặc thời gian chờ quá dài, phạm vi rủi ro có thể khác với điều người phê duyệt đã xem.

Quy trình có thể đặt:

- Thời hạn hiệu lực của plan.
- Điều kiện bắt buộc tạo plan mới.
- Ngưỡng thay đổi cần phê duyệt lại.
- Người chịu trách nhiệm xác nhận thay đổi phá hủy dữ liệu.

## 9. Apply không phải giao dịch nguyên tử

Một plan có thể chứa nhiều thao tác. Khi apply, một số thao tác thành công trước khi thao tác khác thất bại.

Ví dụ:

- Mạng mới được tạo.
- Máy ảo đầu tiên được tạo.
- Máy ảo thứ hai thất bại do quota.
- Cấu hình DNS chưa được cập nhật.

Kết quả có thể là trạng thái dở dang, không phải toàn bộ thay đổi được rollback như một transaction cơ sở dữ liệu.

### 9.1. Xử lý trạng thái một phần

Khi apply thất bại:

1. Đọc log và xác định thao tác thành công/thất bại.
2. Đọc lại current state thay vì giả định mọi thao tác đã rollback.
3. Kiểm tra tài nguyên được tạo một phần hoặc còn sót.
4. Xác định lỗi có thể sửa và thử lại hay cần can thiệp.
5. Tạo plan mới từ trạng thái hiện tại.
6. Review lại các thay đổi trước khi tiếp tục.

Không nên chạy lại mù quáng một tập lệnh có side effect nếu chưa biết trạng thái sau lần chạy trước.

### 9.2. Thứ tự thao tác và phụ thuộc

Engine có thể sắp xếp thao tác theo đồ thị phụ thuộc. Tuy vậy:

- Không phải mọi thao tác đều có thể chạy song song.
- Tài nguyên được tạo có thể cần thời gian để sẵn sàng.
- API có thể trả thành công trước khi dịch vụ thực sự hoạt động.
- Một số thay đổi cần chờ propagation hoặc eventual consistency.

Review plan nên chú ý replace, destroy, dependency và lifecycle order. Kiểm tra sau apply phải quan sát trạng thái ứng dụng, không chỉ mã thoát của lệnh.

## 10. Desired-state controller và vòng lặp reconcile

Trong mô hình controller, hệ thống liên tục:

1. Quan sát trạng thái hiện tại.
2. So sánh với desired state.
3. Tính hành động cần thực hiện.
4. Thực hiện hành động.
5. Quan sát lại và lặp.

Đây là **reconciliation loop**. Controller không chỉ chạy một lần để “áp dụng cấu hình”; nó duy trì trạng thái qua thời gian.

Ví dụ Kubernetes Deployment:

- Desired state: replicas = 3.
- Observed state: chỉ có 2 Pod sẵn sàng.
- Deployment controller/ReplicaSet controller điều chỉnh số Pod.
- Scheduler và kubelet tiếp tục xử lý việc đặt Pod và chạy container.
- Controller quan sát lại cho đến khi đạt điều kiện hoặc gặp lỗi.

### 10.1. Preview của object khác preview hội tụ của hệ thống

kubectl diff tập trung vào khác biệt của object được gửi tới API server. Nó không phải bản mô phỏng đầy đủ mọi hành động mà tất cả controller, scheduler, kubelet, storage plugin và ứng dụng sẽ thực hiện sau đó.

Ví dụ, manifest hợp lệ và được lưu thành công nhưng:

- Node không đủ CPU/memory.
- Image registry không truy cập được.
- Secret tham chiếu không tồn tại.
- Persistent volume không thể attach.
- Readiness probe liên tục thất bại.

Do đó, sau apply phải kiểm tra rollout, events, Pod conditions, log và tín hiệu ứng dụng.

### 10.2. Eventual consistency

Một số hệ thống phân tán không cập nhật mọi thành phần cùng lúc. Sau khi apply, các API hoặc controller khác nhau có thể quan sát trạng thái mới ở những thời điểm khác nhau.

Vì vậy, verify nên có:

- Timeout hợp lý.
- Điều kiện sẵn sàng cụ thể.
- Retry có giới hạn.
- Phân biệt trạng thái đang tiến triển với trạng thái lỗi.
- Bằng chứng cuối cùng về trạng thái đạt được.

Không nên chỉ chờ một khoảng thời gian cố định rồi giả định mọi thứ đã hội tụ.

## 11. Idempotency và khả năng thử lại

Một thao tác idempotent có đặc tính rằng thực hiện lặp lại cùng yêu cầu trong cùng điều kiện không làm thay đổi kết quả cuối sau lần đầu.

Trong hệ desired-state, reconcile thường được thiết kế idempotent: nếu current state đã khớp desired state, controller không cần tạo thêm thay đổi.

Ví dụ:

- Đặt replicas về 3 nhiều lần không nên tạo thêm số replica vượt 3.
- Đảm bảo một label có giá trị cụ thể không nên nhân bản object.
- Tạo một tài nguyên theo định danh ổn định cần xử lý trường hợp tài nguyên đã tồn tại.

### 11.1. Idempotent không có nghĩa không có side effect

Một lần reconcile có thể gửi API request, ghi log, tạo event hoặc kích hoạt hệ thống ngoài. Dù trạng thái cuối giống nhau, số lần gọi và side effect vẫn có thể khác.

Ví dụ, một script luôn gửi email mỗi lần chạy có thể giữ cấu hình đúng nhưng không idempotent về mặt tác động người dùng.

### 11.2. Retry sau lỗi

Retry an toàn hơn khi:

- Thao tác có idempotency key hoặc định danh ổn định.
- Controller có thể đọc lại trạng thái trước khi tạo.
- API hỗ trợ cập nhật theo version/resourceVersion.
- Có thể xác định thao tác trước đã thành công hay chưa.
- Side effect ngoài hệ thống được tách và kiểm soát.

Không nên giả định mọi provider action đều idempotent chỉ vì công cụ sử dụng desired state.

## 12. Chính sách sở hữu trường và nhiều controller

Trong hệ thống có nhiều actor, cần biết ai là nguồn quản lý một thuộc tính.

Ví dụ:

- Terraform quản lý network và database.
- Kubernetes operator quản lý cấu hình database trong cluster.
- Autoscaler quản lý số replica.
- Người vận hành có thể cập nhật annotation phục vụ điều tra.

Nếu nhiều controller cùng ghi một trường, có thể xuất hiện hiện tượng:

- Controller A đặt replicas = 3.
- Controller B đặt replicas = 5.
- Controller A reconcile lại về 3.
- Controller B tiếp tục đặt về 5.

Hệ thống không hội tụ vì hai nguồn mong muốn xung đột.

### 12.1. Field ownership

Một số API, như Kubernetes Server-Side Apply, theo dõi field manager và quyền sở hữu trường. Điều này giúp phát hiện xung đột khi nhiều manager cùng muốn quản lý một trường.

Field ownership không tự giải quyết mọi xung đột nghiệp vụ. Nhóm vận hành vẫn phải quyết định:

- Controller nào là chủ sở hữu chính?
- Trường nào được phép ghi đè?
- Trường nào do autoscaler hoặc operator quản lý?
- Có cần chuyển giao ownership có chủ đích không?

### 12.2. Drift do controller khác gây ra

Một khác biệt trong diff không nhất thiết là thay đổi cần áp dụng. Nó có thể là thuộc tính được controller khác quản lý hoặc giá trị do API server default.

Trước khi thêm cấu hình để “sửa” khác biệt, hãy kiểm tra quyền sở hữu và semantics của trường. Nếu không, công cụ có thể liên tục chống lại controller khác.

## 13. Review plan trước khi phê duyệt

Người review nên đọc plan theo mức độ tác động.

### 13.1. Phạm vi

- Có đúng workspace, project, cluster, namespace và environment không?
- Có đúng account, region hoặc subscription không?
- Có đúng phiên bản cấu hình và biến đầu vào không?
- Plan có chứa tài nguyên ngoài phạm vi yêu cầu không?

### 13.2. Tác động

- Có thao tác destroy hoặc replace không?
- Có thay đổi network, firewall, IAM hoặc secret không?
- Có ảnh hưởng lưu trữ hoặc dữ liệu lâu dài không?
- Có thay đổi capacity, quota, chi phí hoặc availability không?
- Có tài nguyên phụ thuộc bị tác động gián tiếp không?

### 13.3. Độ chắc chắn

- Có giá trị unknown nào quan trọng không?
- Plan được tạo từ state mới nhất chưa?
- Có cảnh báo provider hoặc admission không?
- Có thay đổi nào xảy ra sau thời điểm plan?
- Có cần tạo plan mới trước apply không?

### 13.4. Khả năng khôi phục

- Có backup hoặc snapshot phù hợp không?
- Có cách rollback hoặc forward-fix không?
- Apply có thể để lại trạng thái một phần không?
- Ai theo dõi rollout và điều kiện dừng?
- Có kế hoạch xử lý khi dịch vụ không hội tụ không?

Không nên phê duyệt chỉ vì số lượng thay đổi nhỏ. Một thay đổi duy nhất vào quyền truy cập hoặc storage có thể có tác động lớn hơn hàng trăm thay đổi metadata.

## 14. Quy trình CI/CD cho plan và apply

Một pipeline phổ biến có thể tách thành các job:

~~~mermaid
flowchart TD
    A["Commit cấu hình"] --> B["Validate và lint"]
    B --> C["Tạo plan/diff"]
    C --> D["Lưu artifact và báo cáo"]
    D --> E["Review / approval"]
    E --> F{"Artifact còn hợp lệ?"}
    F -->|Không| C
    F -->|Có| G["Apply đúng artifact"]
    G --> H["Verify / rollout"]
    H --> I{"Đạt điều kiện?"}
    I -->|Có| J["Ghi nhận hoàn tất"]
    I -->|Không| K["Dừng rollout / chẩn đoán"]
~~~

### 14.1. Gắn plan với commit và môi trường

Artifact plan nên có thông tin:

- Commit hoặc revision cấu hình.
- Workspace/environment/cluster.
- Phiên bản công cụ và provider.
- Thời điểm tạo plan.
- Người hoặc pipeline tạo.
- Biến đầu vào và nguồn state liên quan.
- Hash hoặc định danh artifact để bảo đảm apply đúng bản đã review.

Thông tin này giúp tránh apply nhầm plan của branch, workspace hoặc môi trường khác.

### 14.2. Không dùng artifact cũ tùy tiện

Nếu commit mới xuất hiện, state thay đổi hoặc plan quá thời hạn, cần tạo lại plan. Approval gắn với một diff cụ thể; nếu diff thay đổi, phải review lại theo chính sách.

### 14.3. Tách quyền plan và apply

Trong môi trường quan trọng, có thể cấp quyền đọc/plan rộng hơn quyền apply. Người review có thể xem thay đổi nhưng không có quyền ghi vào hệ thống đích. Job apply dùng danh tính và quyền được kiểm soát.

Việc tách quyền giúp giảm rủi ro một thay đổi chưa được review tự động đi thẳng vào production.

## 15. Rollback, forward-fix và phục hồi

Không phải thay đổi desired-state nào cũng có thể rollback bằng cách chạy lại cấu hình cũ.

Ví dụ:

- Xóa database có thể làm mất dữ liệu.
- Thay đổi schema có thể không tương thích ngược.
- Thay image mới có thể chạy migration không thể đảo ngược.
- Xóa volume có thể không phục hồi được chỉ bằng manifest.
- Một địa chỉ IP hoặc định danh tài nguyên có thể không được cấp lại giống cũ.

### 15.1. Rollback không phải lúc nào cũng đối xứng

Một plan tạo tài nguyên có thể đảo ngược bằng cách xóa tài nguyên, nhưng một plan xóa dữ liệu không thể luôn đảo ngược bằng cách tạo lại object cùng tên.

Trước apply, cần xác định:

- Thao tác có phá hủy dữ liệu không?
- Backup có thể khôi phục và đã kiểm tra chưa?
- Rollback có cần giữ nguyên định danh không?
- Có phụ thuộc bên ngoài đã thay đổi không?

### 15.2. Forward-fix

Trong một số trường hợp, cách phục hồi tốt hơn là tạo một thay đổi mới đưa hệ thống tới trạng thái mong muốn, thay vì quay ngược mọi thao tác. Ví dụ, nếu image mới không hoạt động, triển khai lại image trước đó bằng một plan mới sau khi kiểm tra trạng thái hiện tại.

Rollback và forward-fix đều cần dựa trên current state mới nhất. Không nên giả định trạng thái trước apply vẫn còn nguyên.

## 16. Quan sát và xác minh sau apply

Sau apply, hãy xác minh ở nhiều tầng:

| Tầng | Điều cần kiểm tra |
|---|---|
| Công cụ triển khai | Apply status, lỗi provider, thao tác còn dang dở |
| Tài nguyên | Object/instance/volume/network có tồn tại và thuộc tính đúng không |
| Controller | Reconcile có hoàn tất, có conflict hoặc retry liên tục không |
| Workload | Pod, service, process hoặc job có sẵn sàng không |
| Ứng dụng | Health check, request thật, log và metric |
| Nghiệp vụ | Luồng người dùng hoặc tác vụ quan trọng có hoạt động không |

Ví dụ Kubernetes:

~~~bash
kubectl rollout status deployment/web
kubectl get deployment web
kubectl get pods -l app=web
kubectl describe deployment web
~~~

Các lệnh này cung cấp bằng chứng về rollout và trạng thái workload. Nếu ứng dụng có health endpoint hoặc smoke test, cần kiểm tra thêm ở tầng ứng dụng.

### 16.1. Apply thành công không đồng nghĩa hội tụ

Một API có thể chấp nhận object nhưng controller chưa thực hiện xong. Lệnh apply có thể trả mã thoát thành công trong khi Pod đang Pending hoặc ứng dụng chưa Ready.

Do đó, tiêu chí hoàn tất nên được định nghĩa bằng trạng thái cần đạt, chẳng hạn:

- Đủ số replica Ready.
- Endpoint health trả thành công.
- Không có lỗi mới trong log.
- Request kiểm thử nghiệp vụ hoạt động.
- Tài nguyên không tiếp tục drift sau một khoảng quan sát phù hợp.

## 17. Ví dụ phân tích một plan trước khi áp dụng

Giả sử plan hiển thị:

| Tài nguyên | Thay đổi | Nhận định ban đầu |
|---|---|---|
| Deployment/web | replicas 2 → 3 | Tăng capacity |
| Deployment/web | image 2.3 → 2.4 | Thay phiên bản ứng dụng |
| Service/web | Không đổi | Không có khác biệt dự kiến |
| PersistentVolumeClaim/data | Replace | Thay đổi có thể ảnh hưởng dữ liệu |
| NetworkPolicy/web | Thêm rule ingress | Thay đổi bề mặt truy cập |

Không nên phê duyệt toàn bộ plan chỉ vì mục tiêu ban đầu là nâng image. Cần điều tra vì sao PVC bị replace và rule ingress mới cho phép nguồn nào.

Quy trình review:

1. Xác nhận PVC replace có thực sự thuộc thay đổi yêu cầu không.
2. Đọc thuộc tính bất biến khiến công cụ đề xuất replace.
3. Xác minh backup, retention và tác động dữ liệu.
4. Xem rule ingress có giới hạn đúng namespace, label và port không.
5. Xác nhận image mới đã được kiểm thử.
6. Tạo lại plan sau khi chỉnh sửa nếu diff thay đổi.
7. Apply đúng artifact được phê duyệt.
8. Verify rollout và kiểm tra dữ liệu sau apply.

Ví dụ này cho thấy preview hữu ích nhất khi người review hiểu ý nghĩa nghiệp vụ của từng thay đổi, chứ không chỉ đọc ký hiệu của công cụ.

## 18. Các lỗi thường gặp khi dùng preview

### 18.1. Xem preview như lời hứa chắc chắn

Plan là dự đoán theo dữ liệu và mô hình hiện tại. Provider/API có thể thay đổi, tài nguyên có thể bị sửa hoặc thao tác có thể thất bại.

### 18.2. Review một plan rồi apply một plan khác

Nếu apply tự tạo plan mới, nó có thể thực hiện thay đổi chưa từng được review. Trong quy trình cần approval chính xác, hãy áp dụng saved plan hoặc artifact gắn với lần review và kiểm tra tính hợp lệ của nó.

### 18.3. Bỏ qua unknown values

Unknown có thể nằm ở thuộc tính quan trọng. Nếu chưa biết giá trị sau apply, cần ghi nhận điều chưa thể review và xác định bước xác minh bổ sung.

### 18.4. Nhầm diff object với diff toàn hệ thống

Kubernetes diff không mô phỏng toàn bộ hoạt động của scheduler, kubelet, CSI và ứng dụng. Terraform plan cũng không bảo đảm mọi hành vi runtime của dịch vụ sau khi hạ tầng được tạo.

### 18.5. Không kiểm tra drift trước apply

Thay đổi ngoài luồng có thể làm plan cũ không còn phù hợp. Đọc lại state và tạo plan mới khi có thay đổi liên quan.

### 18.6. Giả định apply có rollback nguyên tử

Một phần thao tác có thể đã thành công trước khi lỗi. Luôn đọc lại trạng thái thực tế và tạo kế hoạch tiếp theo từ trạng thái đó.

### 18.7. Không xác định quyền sở hữu trường

Hai controller cùng ghi một thuộc tính có thể tạo vòng ghi đè. Cần chỉ định owner cho từng trường hoặc phạm vi tài nguyên.

## 19. Quy trình thực hành và checklist

Trước khi preview:

1. Xác nhận đúng môi trường, account, region, cluster và namespace.
2. Xác nhận revision cấu hình và phiên bản tool/provider.
3. Kiểm tra biến đầu vào, secret và nguồn dữ liệu.
4. Xác định source of truth và quyền sở hữu trường.

Khi review:

1. Đọc toàn bộ tài nguyên bị ảnh hưởng.
2. Tìm delete, replace và thay đổi quyền truy cập.
3. Kiểm tra unknown values và cảnh báo.
4. Xem phụ thuộc và thay đổi gián tiếp.
5. Xác nhận plan không stale.
6. Ghi nhận lý do chấp thuận hoặc từ chối.

Trước apply:

1. Xác nhận artifact đúng commit và môi trường.
2. Xác nhận approval còn hiệu lực.
3. Kiểm tra state/lock và thay đổi ngoài luồng.
4. Dùng đúng artifact đã review.
5. Chuẩn bị backup, rollback hoặc forward-fix khi cần.

Sau apply:

1. Đọc trạng thái thao tác và lỗi.
2. Đọc lại tài nguyên thực tế.
3. Chờ controller hội tụ theo điều kiện cụ thể.
4. Kiểm tra workload và health ứng dụng.
5. Kiểm tra drift còn lại.
6. Lưu log, plan, approval và bằng chứng verify theo chính sách.

## 20. Bài tập tự kiểm tra

### Bài 1: Phân biệt plan và apply

Một lệnh plan cho biết sẽ tạo hai máy ảo. Hãy giải thích điều gì đã được xác nhận và điều gì chưa xảy ra. Nêu bằng chứng cần có để kết luận máy ảo đã được tạo.

### Bài 2: Unknown value

Plan hiển thị địa chỉ IP là unknown until apply. Người review cần ghi nhận giới hạn nào và cần xác minh điều gì sau khi tạo tài nguyên?

### Bài 3: Drift

Manifest khai báo replicas = 3 nhưng cluster đang có replicas = 5 do một người sửa thủ công. Hãy xác định các nguồn có thể gây drift và cách tìm owner của trường replicas.

### Bài 4: TOCTOU

Plan được phê duyệt lúc 9 giờ, nhưng một pipeline khác thay đổi cùng tài nguyên lúc 9 giờ 10. Pipeline đầu định apply lúc 9 giờ 15. Hãy nêu điều kiện cần kiểm tra trước khi apply và khi nào phải tạo plan mới.

### Bài 5: Apply một phần

Một plan có năm thao tác, ba thao tác đầu thành công và thao tác thứ tư thất bại. Hãy mô tả cách xác định current state và lập kế hoạch phục hồi.

### Bài 6: Kubernetes dry-run

kubectl apply --dry-run=server thành công nhưng Pod sau apply ở trạng thái Pending. Vì sao hai kết quả không mâu thuẫn? Hãy liệt kê các bước kiểm tra tiếp theo.

### Bài 7: Review plan

Plan nâng image có thêm một thao tác replace PersistentVolumeClaim và mở rộng NetworkPolicy. Hãy lập checklist review trước khi phê duyệt.

## 21. Ghi nhớ

Preview, diff và plan giúp dự đoán thay đổi từ desired state và current state tại thời điểm kiểm tra. Chúng là công cụ review và lập kế hoạch, không phải bằng chứng rằng thay đổi đã được thực hiện hoặc hệ thống đã hội tụ.

Khoảng cách giữa plan và apply có thể tạo stale plan, drift và TOCTOU. Apply có thể thất bại một phần, tạo side effect hoặc chỉ hoàn tất bước ghi cấu hình trong khi controller vẫn đang làm việc. Vì vậy, hãy gắn approval với đúng artifact, kiểm tra lại điều kiện trước khi thực thi, xác định quyền sở hữu trường, rồi verify trạng thái tài nguyên và ứng dụng sau apply.

Một quy trình desired-state đáng tin cậy luôn phân biệt rõ điều đã khai báo, điều đã quan sát, điều dự kiến làm, điều thực sự đã làm và điều đã được xác minh.
