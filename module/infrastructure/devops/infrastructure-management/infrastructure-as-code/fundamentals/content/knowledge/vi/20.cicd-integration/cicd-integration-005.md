# Tuần tự hóa lần chạy trên cùng phạm vi tài nguyên hoặc trạng thái

Khi nhiều người hoặc pipeline cùng thay đổi hạ tầng, hai lượt chạy có thể đọc cùng một trạng thái rồi đưa ra các quyết định khác nhau. Nếu cả hai cùng apply, chúng có thể tranh chấp state, ghi đè thay đổi hoặc tác động đồng thời lên một tài nguyên dùng chung. Infrastructure as Code (IaC) cần cơ chế điều phối để những lần chạy có khả năng xung đột được thực hiện lần lượt.

Tuần tự hóa (serialization) nghĩa là chỉ cho phép một lượt chạy trong cùng phạm vi được thực hiện tại một thời điểm; các lượt còn lại phải chờ, bị từ chối hoặc được lên lịch theo chính sách hàng đợi. Phạm vi có thể là một state, workspace, môi trường, dịch vụ hoặc nhóm tài nguyên dùng chung. Chọn đúng phạm vi giúp ngăn xung đột mà vẫn cho phép các hệ thống độc lập triển khai song song.

Trong module `DEVOPS_IAC_FUNDAMENTALS`, điều phối concurrency là một phần của quy trình CI/CD an toàn: mỗi lượt chạy cần biết mình đang thay đổi state và tài nguyên nào, sử dụng khóa phù hợp và xử lý plan cũ khi phải chờ. Bài viết dùng Terraform và các nền tảng CI/CD làm ví dụ; tên tùy chọn và hành vi hàng đợi cần được xác minh theo nền tảng đang sử dụng.

## 1. Vì sao cần tuần tự hóa?

Giả sử hai pipeline cùng quản lý một state production:

1. Pipeline A đọc state và lập plan để thay đổi security group.
2. Pipeline B cũng đọc state gần cùng thời điểm và lập plan để thay đổi một tài nguyên khác.
3. A apply và ghi state mới.
4. B tiếp tục apply dựa trên state cũ hoặc kế hoạch không còn phù hợp.

Backend có locking có thể ngăn hai thao tác ghi state đồng thời và phát hiện saved plan đã stale. Tuy nhiên, locking của backend chỉ bảo vệ các thao tác sử dụng đúng backend và cơ chế khóa đó. Nó không tự điều phối mọi job CI/CD, không khóa thao tác thủ công trên cloud và không bảo vệ tài nguyên được quản lý từ một state khác.

Tuần tự hóa ở pipeline bổ sung lớp điều phối ở cấp workflow. Nhờ đó, nhóm có thể:

- tránh nhiều lượt apply cùng thay đổi một state;
- giữ thứ tự triển khai giữa các thay đổi phụ thuộc;
- ngăn hai pipeline cùng sửa một nhóm tài nguyên dùng chung;
- quy định lượt chạy nào được ưu tiên khi có nhiều thay đổi chờ;
- giảm số lần plan bị stale do một lượt chạy khác cập nhật trước;
- tạo lịch sử triển khai dễ truy vết.

## 2. Phân biệt pipeline concurrency và state locking

Hai cơ chế này có phạm vi và thời gian hiệu lực khác nhau. Chúng nên được dùng bổ sung, không coi là hai tên gọi cho cùng một chức năng.

| Cơ chế | Phạm vi bảo vệ | Thời gian thường có hiệu lực | Hạn chế chính |
|---|---|---|---|
| Pipeline concurrency / resource group | Các job hoặc workflow cùng dùng một khóa logic do CI/CD quy định | Theo thời gian job hoặc critical section giữ khóa | Chỉ điều phối các lượt chạy tham gia cùng nhóm khóa |
| Backend state locking | State cụ thể trong backend hỗ trợ locking | Trong lúc lệnh IaC giữ khóa | Không khóa tài nguyên cloud khỏi thay đổi ngoài backend/state |
| Cloud/API resource lock | Tài nguyên hoặc thao tác cụ thể nếu nền tảng hỗ trợ | Theo cơ chế của dịch vụ đích | Không thay thế khóa state hoặc điều phối workflow tổng thể |
| Change window / approval gate | Thời điểm và thẩm quyền thay đổi | Theo lịch hoặc quy trình phê duyệt | Không tự ngăn hai job chạy đồng thời nếu thiếu concurrency control |

### Pipeline concurrency

CI/CD thường cho phép khai báo một nhóm concurrency hoặc resource group. Các job có cùng khóa được chạy lần lượt. Ví dụ, mọi lượt apply production của dịch vụ `payments` cùng dùng khóa `iac-payments-production`.

Khóa pipeline cần được đặt theo phạm vi có thể xung đột. Nếu đặt một khóa chung cho mọi môi trường, development có thể phải chờ production dù hai môi trường dùng state và tài nguyên độc lập. Nếu khóa quá hẹp, hai pipeline có thể cùng thay đổi một tài nguyên dùng chung mà không bị điều phối.

### State locking

Terraform tự yêu cầu khóa khi backend hỗ trợ và thao tác cần khóa state. Khóa giúp ngăn nhiều tiến trình ghi state cùng lúc. Có thể cấu hình thời gian chờ khóa, ví dụ:

```shell
terraform apply -lock-timeout=5m
```

Tùy chọn này yêu cầu Terraform chờ tối đa khoảng thời gian chỉ định để lấy khóa. Nó không tạo khóa cho backend không hỗ trợ locking và cũng không thay thế concurrency group ở CI/CD.

Plan thường giữ khóa trong thời gian lệnh plan thực thi rồi nhả khóa khi kết thúc. Nếu saved plan được giữ trong hàng chờ phê duyệt, backend lock không tiếp tục được giữ chỉ vì artifact đang chờ. Một lượt chạy khác có thể cập nhật state trong thời gian đó; khi apply, Terraform có thể từ chối saved plan cũ vì state đã thay đổi.

## 3. Xác định phạm vi cần tuần tự hóa

Trước khi cấu hình concurrency, hãy xác định đơn vị nào có thể bị thay đổi đồng thời. Không nên chọn phạm vi chỉ dựa trên tên pipeline hoặc tên repository.

### Tuần tự hóa theo state

Nếu nhiều workflow thao tác cùng một backend key hoặc cùng một workspace/state, chúng thường cần chung concurrency key. Đây là lựa chọn rõ ràng khi một state là đơn vị quản lý và triển khai chính.

Ví dụ:

```text
state key: payments/production/terraform.tfstate
concurrency key: iac-payments-production
```

Các workflow plan/apply liên quan đến state này cần phối hợp với nhau theo cùng quy ước. Cần tính cả workflow vận hành định kỳ, workflow import/move state và các job có thao tác state đặc biệt.

### Tuần tự hóa theo môi trường hoặc dịch vụ

Một dịch vụ có thể có nhiều state nhưng vẫn cùng thay đổi một nhóm tài nguyên dùng chung, ví dụ network nền, DNS zone hoặc IAM role. Trong trường hợp đó, concurrency key có thể cần phản ánh service/environment hoặc phạm vi tài nguyên dùng chung thay vì chỉ key của từng state.

Ví dụ:

```text
iac-network-production
iac-payments-production
iac-orders-production
```

Nếu `payments` và `orders` cùng sửa một shared network do một nhóm quản lý, hai workflow có thể cần thêm một cơ chế điều phối chung cho thay đổi network. Tốt nhất là tách ownership và chỉ có một root configuration quản lý tài nguyên dùng chung; nhiều state cùng quản lý một tài nguyên vật lý là thiết kế rủi ro.

### Không tuần tự hóa quá rộng

Development và production thường có state, danh tính và tài nguyên riêng. Nếu không có phụ thuộc hoặc tài nguyên chung, chúng có thể triển khai song song. Tương tự, hai dịch vụ độc lập có thể chạy đồng thời để giảm thời gian chờ.

Hãy chọn khóa theo nguyên tắc: mọi lượt chạy có khả năng xung đột phải gặp cùng một khóa; những lượt chạy độc lập không cần dùng chung khóa.

## 4. Thiết kế concurrency key ổn định

Concurrency key là định danh logic để CI/CD nhận biết những lượt chạy thuộc cùng phạm vi. Một key tốt cần:

- ổn định giữa các lần chạy;
- chứa môi trường và state/service scope cần bảo vệ;
- không chứa giá trị ngẫu nhiên hoặc run ID khiến mỗi job thành một nhóm riêng;
- nhất quán giữa các workflow có thể tác động cùng tài nguyên;
- tránh gộp các phạm vi độc lập vào một khóa toàn cục;
- không chứa secret hoặc thông tin nhạy cảm.

Một mẫu dễ quản lý:

```text
iac-<service>-<environment>-<state-scope>
```

Ví dụ:

```text
iac-network-production-core
iac-payments-staging-app
iac-payments-production-database
```

Nếu state key đã thể hiện đủ dịch vụ, môi trường và phạm vi, có thể dùng một biểu diễn chuẩn hóa từ backend/workspace. Tránh để mỗi pipeline tự ghép key theo cách khác nhau vì chỉ cần khác một ký tự là chúng có thể chạy đồng thời ngoài ý muốn.

## 5. Hành vi hàng đợi: chờ, thay thế hay hủy?

Khi một lượt chạy đang giữ khóa, lượt tiếp theo có thể được xếp hàng, bị từ chối hoặc thay thế một lượt đang chờ. Cần chọn hành vi dựa trên loại công việc.

| Hành vi | Cách hoạt động | Phù hợp khi |
|---|---|---|
| Queue / wait | Lượt mới chờ đến khi khóa được giải phóng | Mọi thay đổi đều cần được xử lý theo thứ tự |
| Reject | Lượt mới thất bại hoặc yêu cầu người dùng chạy lại | Không muốn hàng đợi dài hoặc có thể retry có kiểm soát |
| Cancel pending | Lượt chờ cũ bị thay thế bởi lượt mới | Chỉ cần trạng thái mong muốn mới nhất, các lượt cũ chưa thực thi có thể bỏ |
| Cancel running | Lượt đang chạy bị hủy khi có lượt mới | Thường rủi ro với apply vì hủy giữa chừng có thể để lại thay đổi một phần |

Không nên tự động hủy một apply đang chạy chỉ vì có commit mới. Terraform/provider có thể đã thực hiện một phần thao tác trước khi tiến trình bị dừng. Việc hủy có thể để lại tài nguyên đã thay đổi, state chưa hoàn tất hoặc cần refresh/điều tra.

### Thứ tự hàng đợi

Không phải nền tảng nào cũng bảo đảm FIFO. Một số hệ thống giữ một job đang chạy và một job chờ; job chờ mới có thể thay thế job chờ cũ. Một số nền tảng có chế độ chọn job cũ nhất hoặc mới nhất. Vì vậy, không nên giả định rằng job được gửi trước luôn được apply trước.

Nếu thứ tự thay đổi có ý nghĩa nghiệp vụ, hãy dùng cơ chế hàng đợi có thứ tự được nền tảng hỗ trợ hoặc quy trình release có phiên bản rõ ràng. Với IaC, cần xác định liệu một commit cũ có còn cần triển khai sau khi commit mới hơn đã thay thế nó hay không.

## 6. Ví dụ concurrency trong CI/CD

### GitHub Actions

GitHub Actions hỗ trợ concurrency group để giới hạn các run/job cùng nhóm. Ví dụ:

```yaml
name: deploy-production-infrastructure

on:
  workflow_dispatch:

concurrency:
  group: iac-payments-production
  cancel-in-progress: false

jobs:
  plan-and-apply:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Terraform Init
        run: terraform init

      - name: Terraform Plan
        run: terraform plan -out=tfplan

      - name: Terraform Apply
        run: terraform apply tfplan
```

Ví dụ này minh họa khóa ở cấp workflow để các lần chạy cùng group không triển khai đồng thời. Cần lưu ý GitHub Actions concurrency không phải hàng đợi FIFO không giới hạn: thông thường có tối đa một run đang chạy và một run pending trong một group; run pending mới có thể thay thế run pending trước đó. `cancel-in-progress: false` tránh chủ động hủy run đang chạy do run mới, nhưng không biến concurrency group thành hàng đợi bảo đảm mọi run đều được giữ.

Trong workflow thực tế, cần bổ sung approval cho production, xác minh artifact và quyền OIDC phù hợp. Không cấp credential production cho mọi workflow chỉ vì nó thuộc cùng repository.

### GitLab CI/CD

GitLab có `resource_group` để giới hạn các job dùng chung một tài nguyên logic:

```yaml
apply_production:
  stage: deploy
  resource_group: terraform-payments-production
  script:
    - terraform init
    - terraform apply -auto-approve
```

`resource_group` giúp các job cùng group không thực thi đồng thời. Thứ tự xử lý phụ thuộc process mode của resource group và cấu hình GitLab; cần kiểm tra chế độ thực tế nếu thứ tự cũ nhất/mới nhất quan trọng. Ví dụ chỉ minh họa concurrency, không phải pipeline production hoàn chỉnh: approval, protected environment, saved plan, identity và policy cần được cấu hình riêng.

### Nguyên tắc áp dụng cho nền tảng khác

Jenkins lockable resources, Azure DevOps environment/resource locks hoặc cơ chế tương đương ở nền tảng khác có thể cung cấp cách điều phối riêng. Hãy kiểm tra:

- khóa được áp dụng ở cấp job, stage, environment hay resource;
- các workflow khác có thể dùng cùng khóa hay không;
- hàng đợi có FIFO không;
- job bị hủy hoặc runner mất kết nối thì khóa được giải phóng ra sao;
- người dùng có thể bypass hoặc chạy apply thủ công ngoài khóa không.

## 7. Điều phối plan và apply khi có phê duyệt thủ công

Một vấn đề thường gặp là plan được tạo trước, sau đó chờ người review và approval. Trong thời gian chờ, một lượt chạy khác có thể apply vào cùng state. Khi đó, saved plan cũ có thể bị stale.

Có hai cách tổ chức phổ biến.

### Cách A: Giữ concurrency group xuyên suốt plan, review và apply

Pipeline lấy khóa trước khi plan, tạo plan, chờ approval và apply khi được duyệt. Cách này giữ thứ tự rõ ràng cho toàn bộ workflow.

Ưu điểm:

- giảm khả năng một pipeline khác cùng phạm vi apply chen giữa plan và apply;
- người review nhìn thấy plan gắn với một lượt triển khai đang giữ quyền điều phối;
- thứ tự các thay đổi dễ theo dõi hơn nếu nền tảng hỗ trợ hàng đợi phù hợp.

Hạn chế:

- khóa có thể bị giữ lâu khi chờ người phê duyệt;
- các thay đổi khẩn cấp hoặc độc lập nhưng cùng key phải chờ;
- job có thể vượt thời gian tối đa của runner hoặc approval timeout.

Chỉ dùng cách này khi nền tảng hỗ trợ giữ concurrency trong thời gian approval và thời gian chờ được kiểm soát.

### Cách B: Plan trước, tuần tự hóa apply và xử lý stale plan

Pipeline tạo plan và review trước. Khi tới lượt apply, job lấy concurrency lock. Nếu state hoặc ngữ cảnh đã thay đổi, apply saved plan có thể bị từ chối; pipeline phải tạo plan mới, hiển thị khác biệt và yêu cầu review/approval lại khi nội dung thay đổi.

Ưu điểm:

- không giữ khóa triển khai trong toàn bộ thời gian review;
- các bước kiểm tra và review có thể diễn ra song song;
- thời gian giữ concurrency ngắn hơn.

Hạn chế:

- saved plan có thể stale khi chờ trong hàng đợi;
- cần logic rõ để dừng, replan và yêu cầu approval lại;
- không được tự động apply plan mới nếu nội dung chưa được duyệt.

Với cả hai cách, không nên bỏ qua lỗi stale hoặc ép apply plan cũ. Chọn chiến lược theo thời gian review, mức độ thay đổi và khả năng của CI/CD.

## 8. Tuần tự hóa nhiều state có tài nguyên dùng chung

State locking chỉ bảo vệ một state cụ thể. Nếu hai state khác nhau cùng quản lý một tài nguyên vật lý hoặc cùng tác động đến một dịch vụ dùng chung, backend lock của chúng không tự ngăn xung đột.

Ví dụ:

- state `network` quản lý security group;
- state `application` cũng khai báo cùng security group;
- hai pipeline chạy song song và cùng sửa rule.

Đây là dấu hiệu ranh giới ownership chưa tốt. Tài nguyên nên có một nguồn quản lý duy nhất. Các state khác nên nhận output hoặc dữ liệu công bố từ owner thay vì cùng khai báo và sửa tài nguyên đó.

Nếu nhiều state thật sự cần điều phối một thay đổi liên quan, có thể dùng concurrency group chung ở cấp resource scope hoặc orchestration workflow cấp cao hơn. Cần tránh tạo khóa liên hoàn phức tạp vì có thể gây deadlock hoặc làm pipeline khó vận hành.

### Thứ tự giữa các state

Khi một lượt triển khai phụ thuộc vào state khác, ví dụ network phải sẵn sàng trước application, hãy điều phối theo dependency:

1. triển khai state nền tảng;
2. xác minh output và trạng thái tài nguyên;
3. triển khai state ứng dụng;
4. xác minh dịch vụ sau triển khai.

Nếu hai state độc lập, không cần tuần tự hóa chỉ vì chúng nằm trong cùng repository. Nếu cùng dùng một dịch vụ ngoài hoặc một quota giới hạn, cần đánh giá concurrency theo tài nguyên đó.

## 9. Kết hợp concurrency với Terraform state locking

Pipeline concurrency và backend locking có thể cùng bảo vệ một lượt chạy:

1. CI/CD cấp concurrency slot cho phạm vi state.
2. Terraform khởi chạy và yêu cầu backend lock.
3. Nếu một tác nhân khác đang giữ state lock, Terraform chờ theo `-lock-timeout` hoặc thất bại.
4. Terraform hoàn thành thao tác và giải phóng state lock.
5. Pipeline hoàn thành critical section và giải phóng concurrency slot.

Hai lớp khóa có thể chồng lấp nhưng không giống nhau. Pipeline lock điều phối những workflow dùng chung khóa; backend lock bảo vệ state với các client sử dụng backend đúng cách.

### Thứ tự lấy nhiều khóa

Nếu một job cần nhiều concurrency/resource locks, hãy định nghĩa thứ tự lấy khóa thống nhất trên mọi workflow. Nếu job A lấy khóa network rồi chờ khóa application, còn job B lấy khóa application rồi chờ khóa network, cả hai có thể chờ nhau vô thời hạn.

Để tránh deadlock:

- giảm số khóa một job cần giữ;
- quy định thứ tự lấy khóa nhất quán;
- tránh giữ khóa trong lúc chờ thao tác thủ công kéo dài nếu không cần;
- đặt timeout và thông báo rõ khi không lấy được khóa;
- có quy trình xử lý khóa bị treo sau khi xác minh job đã dừng.

## 10. Xử lý job bị hủy, timeout hoặc runner mất kết nối

Job có thể kết thúc bất thường do timeout, runner bị mất, người dùng hủy hoặc provider trả lỗi. Cần phân biệt trạng thái của pipeline, state lock và tài nguyên thật.

Sau khi job bị gián đoạn:

1. Xác định job có còn chạy trên runner hoặc worker khác không.
2. Kiểm tra concurrency/resource lock đã được nền tảng giải phóng chưa.
3. Kiểm tra backend state lock; không gỡ khóa nếu tiến trình vẫn có thể ghi state.
4. Kiểm tra log để biết Terraform đang ở bước nào và thao tác nào đã thành công.
5. Đọc state và refresh/plan lại trước khi chạy tiếp.
6. Điều tra tài nguyên có thể đã được tạo hoặc cập nhật một phần.
7. Chỉ retry sau khi hiểu trạng thái thực tế và bảo đảm không có lượt chạy khác cùng phạm vi.

Không giả định job thất bại đồng nghĩa mọi thay đổi đã được rollback. Nhiều API cloud thực hiện thao tác không đồng bộ; một tài nguyên có thể tiếp tục tạo sau khi runner ngừng theo dõi.

### Retry có kiểm soát

Retry phù hợp với lỗi tạm thời như rate limit hoặc kết nối gián đoạn, nhưng cần:

- giới hạn số lần thử;
- dùng backoff;
- xác minh state và tài nguyên trước khi thử lại;
- tránh retry tự động khi lỗi là stale plan, policy deny hoặc quyền bị từ chối;
- tạo plan mới nếu trạng thái hoặc đầu vào đã thay đổi.

## 11. Thay đổi khẩn cấp và thao tác ngoài pipeline

Concurrency group chỉ điều phối các job tham gia cùng cơ chế khóa. Người có quyền cloud vẫn có thể sửa tài nguyên qua console hoặc CLI; một pipeline khác có thể không dùng cùng group; công cụ quản lý khác cũng có thể tác động đến tài nguyên.

Để giảm khoảng trống:

- hạn chế quyền sửa production trực tiếp;
- yêu cầu mọi workflow triển khai dùng cùng quy ước concurrency key;
- ghi nhận và cảnh báo thao tác ngoài pipeline;
- dùng cloud audit log và configuration monitoring để phát hiện thay đổi;
- quy định break-glass cho tình huống khẩn cấp;
- sau thay đổi khẩn cấp, refresh/plan và đưa trạng thái về quản lý IaC.

Không nên coi concurrency group là ranh giới bảo mật. IAM/RBAC, backend permissions, state locking và audit vẫn cần được cấu hình độc lập.

## 12. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Không có concurrency control cho cùng state | Nhiều workflow có thể tranh chấp hoặc tạo plan stale | Dùng concurrency key chung cho state scope |
| Chỉ dựa vào state locking | Workflow và tài nguyên dùng chung ngoài state vẫn có thể xung đột | Kết hợp pipeline concurrency và ownership rõ ràng |
| Dùng một khóa toàn cục cho mọi môi trường | Các triển khai độc lập phải chờ nhau | Tạo key theo service, environment và state/resource scope |
| Key chứa run ID hoặc commit SHA | Mỗi run có khóa khác nhau nên không được tuần tự hóa | Dùng định danh ổn định theo phạm vi tài nguyên |
| Mỗi workflow ghép key khác nhau | Hai pipeline cùng state không gặp cùng khóa | Chuẩn hóa key và tái sử dụng cấu hình chung |
| Hủy apply đang chạy khi có commit mới | Có thể để lại thay đổi một phần hoặc state cần phục hồi | Không cancel running apply mặc định; xác minh trước khi dừng |
| Giả định queue luôn FIFO | Thay đổi có thể chạy sai thứ tự mong muốn | Kiểm tra queue semantics và chọn process mode phù hợp |
| Apply saved plan sau khi chờ lâu mà không kiểm tra | Plan có thể stale hoặc không còn đúng ngữ cảnh | Kiểm tra state, tạo plan mới và review lại khi cần |
| Nhiều state cùng quản lý một resource | State lock riêng không ngăn hai bên sửa cùng đối tượng | Một owner quản lý resource; các bên khác dùng output |
| Retry job ngay sau timeout | Job cũ có thể vẫn tác động đến cloud | Kiểm tra runner, lock, state và tài nguyên trước retry |

## 13. Quy trình thực hành đề xuất

Khi tích hợp concurrency vào pipeline IaC, hãy thực hiện:

1. Liệt kê root module, backend, workspace, state key và tài nguyên dùng chung.
2. Xác định các workflow có thể cùng sửa một phạm vi.
3. Chọn concurrency key ổn định theo state hoặc resource scope.
4. Bảo đảm mọi workflow liên quan dùng cùng key và không có đường apply ngoài kiểm soát.
5. Bật backend state locking nếu backend hỗ trợ; cấu hình timeout phù hợp.
6. Chọn queue semantics: chờ, từ chối, thay thế pending hay hủy; không hủy apply đang chạy một cách tùy tiện.
7. Thiết kế plan/approval/apply để xử lý saved plan stale và yêu cầu review lại khi nội dung thay đổi.
8. Đặt concurrency riêng cho các môi trường hoặc dịch vụ độc lập để giữ khả năng chạy song song.
9. Kiểm tra quy trình khi job timeout, runner mất kết nối và khi có thao tác khẩn cấp.
10. Theo dõi thời gian chờ, số lần stale plan, retry và xung đột để điều chỉnh phạm vi khóa.

## 14. Tự kiểm tra

Một nhóm có ba pipeline cùng quản lý `payments/production`, đồng thời một pipeline khác quản lý `network/production` dùng chung với dịch vụ payments. Hãy trả lời:

- Những pipeline nào phải dùng chung concurrency key?
- State locking bảo vệ phần nào và không bảo vệ phần nào?
- Có cần một khóa ở cấp network resource scope ngoài khóa state không?
- Key nên chứa thông tin gì để ổn định và tránh khóa quá rộng?
- Nếu nền tảng thay thế job pending mới bằng job pending cũ, điều đó ảnh hưởng thứ tự phát hành ra sao?
- Nếu plan chờ approval trong khi state được cập nhật, pipeline cần xử lý thế nào?
- Khi runner mất kết nối giữa apply, cần kiểm tra gì trước khi retry?
- Làm sao ngăn thao tác console hoặc pipeline khác bỏ qua concurrency group?

Tuần tự hóa đúng phạm vi giúp các lượt IaC có khả năng xung đột được thực hiện có trật tự, trong khi những state và dịch vụ độc lập vẫn có thể triển khai song song. Khi kết hợp concurrency ở CI/CD với state locking, ownership rõ ràng và quy trình xử lý plan stale, nhóm giảm xung đột và duy trì trạng thái hạ tầng nhất quán.
