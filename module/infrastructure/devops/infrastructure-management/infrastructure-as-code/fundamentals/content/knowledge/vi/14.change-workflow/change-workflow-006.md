# Vì sao bản xem trước có thể cũ trước thời điểm áp dụng

Kế hoạch thay đổi (plan) của Infrastructure as Code (IaC) là bản xem trước những thao tác mà công cụ dự kiến thực hiện dựa trên cấu hình, đầu vào, state và thông tin đọc được từ hạ tầng tại thời điểm lập kế hoạch. Plan giúp nhóm rà soát trước khi thay đổi tài nguyên. Tuy nhiên, nó không khóa toàn bộ hạ tầng và cũng không bảo đảm rằng thế giới bên ngoài sẽ giữ nguyên trong lúc chờ phê duyệt.

Giữa lúc tạo plan và lúc apply, một pipeline khác có thể cập nhật state, người vận hành có thể sửa tài nguyên trực tiếp, dữ liệu từ API có thể thay đổi hoặc một phiên bản mã mới có thể được đưa vào. Khi đó, plan đã duyệt có thể không còn phản ánh đúng trạng thái hiện tại. Hiểu rõ nguyên nhân và cách phát hiện plan cũ giúp tránh áp dụng thay đổi dựa trên giả định đã lỗi thời.

Trong module `DEVOPS_IAC_FUNDAMENTALS`, plan là một điểm kiểm soát quan trọng trong quy trình review và triển khai. Bài viết dùng Terraform làm ví dụ cụ thể; nguyên tắc về thời điểm chụp trạng thái, thay đổi đồng thời và tính hợp lệ của bản xem trước cũng áp dụng cho các công cụ IaC khác.

## 1. Plan là ảnh chụp tại một thời điểm

Khi chạy `terraform plan`, Terraform đọc cấu hình và biến đầu vào, tải provider theo dependency đã khóa, truy cập state và thường refresh các tài nguyên được quản lý để so sánh với hạ tầng thực tế. Từ những thông tin đó, công cụ tính toán các thao tác dự kiến như tạo, cập nhật, thay thế hoặc hủy tài nguyên.

Có thể xem plan như một ảnh chụp logic của một số yếu tố tại thời điểm lập kế hoạch:

- **Phiên bản mã và cấu hình:** resource, module, biểu thức, provider configuration và các file liên quan.
- **Đầu vào:** biến, giá trị theo môi trường và các tham số được truyền cho lượt chạy.
- **State:** các tài nguyên đang được quản lý và phiên bản state mà lượt plan đã đọc.
- **Thông tin từ provider/API:** thuộc tính thực tế được đọc trong quá trình refresh hoặc truy vấn data source.
- **Toolchain:** phiên bản Terraform, provider và dependency có ảnh hưởng đến cách tính toán.
- **Ngữ cảnh thực thi:** workspace, backend, danh tính, quyền và môi trường đích.

Plan trả lời câu hỏi: “Nếu áp dụng dựa trên những thông tin hiện có, công cụ dự kiến làm gì?”. Nó không phải cam kết rằng các tài nguyên, quyền, quota, dữ liệu hoặc dịch vụ bên ngoài sẽ giữ nguyên đến lúc apply.

### Plan không phải khóa hạ tầng

Plan không giữ độc quyền các tài nguyên cloud trong suốt thời gian chờ người phê duyệt. Một người khác vẫn có thể thao tác qua console, API hoặc một pipeline khác. Các dịch vụ bên ngoài vẫn có thể thay đổi dữ liệu, quota, policy và trạng thái vận hành.

Do đó, cần phân biệt:

- **Bản xem trước:** mô tả thay đổi dự kiến dựa trên dữ liệu đã đọc.
- **State locking:** ngăn các lượt chạy được hỗ trợ cùng ghi một state trong khoảng thời gian khóa có hiệu lực.
- **Phê duyệt:** xác nhận con người hoặc policy chấp thuận một plan cụ thể.
- **Apply:** thực hiện các thao tác thay đổi tài nguyên theo plan hoặc theo kế hoạch mới được tạo.

Các cơ chế này hỗ trợ nhau nhưng không thay thế nhau.

## 2. Những nguyên nhân làm plan trở nên cũ

### State đã thay đổi sau khi plan được tạo

Một pipeline khác có thể apply trước, import tài nguyên, di chuyển địa chỉ resource hoặc thực hiện thao tác state. Khi state được ghi lại, serial của state có thể tăng. Plan cũ được tạo từ một phiên bản state trước đó nên không còn là cơ sở hợp lệ để áp dụng.

Ví dụ:

1. Pipeline A đọc state serial 12 và tạo plan.
2. Người vận hành hoặc pipeline B apply một thay đổi khác, ghi state serial 13.
3. Pipeline A được phê duyệt và thử apply plan cũ.
4. Terraform phát hiện state đã thay đổi kể từ lúc plan được tạo và từ chối áp dụng saved plan vì plan đã stale.

Đây là trường hợp stale plan mà kiểm tra state của Terraform có thể phát hiện. Cần tạo plan mới từ state hiện tại và review lại các thay đổi.

### Hạ tầng bị thay đổi ngoài IaC

Người vận hành có thể chỉnh sửa tài nguyên trực tiếp trên console hoặc gọi API bên ngoài Terraform. Một hệ thống tự động khác cũng có thể thay đổi cấu hình. Những thay đổi này tạo ra **configuration drift**.

Nếu thay đổi ngoài IaC xảy ra sau khi plan được tạo nhưng không ghi state Terraform, serial state có thể chưa đổi. Vì vậy, kiểm tra saved plan dựa trên state không nhất thiết phát hiện được mọi thay đổi bên ngoài. Khi apply, provider có thể báo xung đột, cập nhật tài nguyên theo plan cũ hoặc gặp hành vi khác tùy loại tài nguyên và API.

Ví dụ, plan dự kiến cập nhật firewall rule từ cấu hình A sang B. Trong lúc chờ phê duyệt, một người vận hành thêm rule C trực tiếp trên cloud. Nếu thay đổi đó chưa được phản ánh vào state, plan cũ không thể được xem là bản xem trước đầy đủ của cấu hình hiện tại. Cần refresh và lập plan mới để xem xét rule C trước khi quyết định.

### Data source hoặc dữ liệu bên ngoài thay đổi

Plan có thể truy vấn data source hoặc API để lấy thông tin như image mới nhất, subnet có sẵn, DNS record, thông tin tài khoản hoặc dữ liệu từ hệ thống khác. Giá trị đọc được tại thời điểm plan có thể thay đổi trước khi apply.

Ví dụ:

- Một truy vấn chọn image theo nhãn `latest` trả về image A lúc plan.
- Một image B mới được phát hành sau đó.
- Saved plan vẫn chứa kết quả đã chọn tại thời điểm plan, nên không tự chuyển sang image B.

Nếu muốn sử dụng dữ liệu mới nhất, cần chạy plan mới. Với triển khai cần tái lập, nên pin phiên bản hoặc ID cụ thể thay vì phụ thuộc vào tên trỏ động như `latest`.

### Mã, biến hoặc dependency đã thay đổi

Trong lúc chờ review, pull request có thể được cập nhật, biến môi trường có thể đổi, module hoặc provider có thể được nâng cấp, hoặc một commit mới có thể được đưa vào nhánh triển khai. Saved plan đại diện cho cấu hình và đầu vào đã dùng để tạo nó; thay đổi mới không tự động được đưa vào plan cũ.

Nếu mã hoặc biến đã thay đổi, cần tạo plan mới từ đúng commit và bộ đầu vào sẽ triển khai. Không nên phê duyệt plan được tạo từ một commit rồi áp dụng như thể nó đại diện cho commit khác.

### Quyền, quota và điều kiện nền tảng thay đổi

Ngay cả khi state và mã không đổi, môi trường đích vẫn có thể thay đổi:

- quyền của danh tính thực thi bị thu hồi hoặc thay đổi;
- quota tài nguyên bị dùng hết bởi workload khác;
- policy tổ chức được cập nhật;
- vùng triển khai hoặc dịch vụ đích gặp sự cố;
- API rate limit, giới hạn tên hoặc điều kiện duy nhất của tài nguyên thay đổi.

Những thay đổi này có thể làm apply thất bại hoặc khiến thao tác không còn phù hợp với phê duyệt trước đó. Plan không dự trữ quota hay quyền cho thời điểm tương lai.

## 3. Phân biệt stale plan với plan cũ theo thời gian

Hai khái niệm này có liên quan nhưng không hoàn toàn giống nhau.

- **Stale theo state:** state đã thay đổi kể từ lúc plan được tạo. Terraform thường phát hiện trường hợp saved plan không còn khớp với state hiện tại và từ chối apply.
- **Cũ theo thời gian:** plan được tạo cách đây lâu, nhưng chưa chắc state serial đã thay đổi. Dù công cụ có thể vẫn chấp nhận, dữ liệu bên ngoài hoặc điều kiện vận hành có thể đã khác.
- **Lỗi thời theo ngữ cảnh:** mã, biến, provider, quyền, quota hoặc dữ liệu phụ thuộc đã thay đổi khiến plan không còn đại diện cho thay đổi mà nhóm muốn phát hành.

Terraform không áp dụng một thời hạn hết hạn chung cho mọi file plan chỉ dựa trên số phút hoặc số giờ. Tổ chức nên tự đặt thời hạn sử dụng tối đa cho plan artifact dựa trên rủi ro, tốc độ thay đổi và yêu cầu phê duyệt. Plan quá thời hạn cần được tạo lại và review lại.

## 4. State locking giúp gì và không giúp gì?

State locking bảo vệ thao tác đọc/ghi state trong khoảng thời gian một lệnh đang giữ khóa trên backend hỗ trợ locking. Nó giúp ngăn hai lượt chạy Terraform cùng cập nhật một state đồng thời.

Trong quy trình thông thường, lệnh plan hoàn tất rồi nhả khóa. Sau đó, plan có thể nằm trong hàng đợi phê duyệt vài phút hoặc vài giờ. Khóa state không được giữ liên tục chỉ vì một file plan đang chờ được duyệt.

Vì vậy:

- Locking giảm nguy cơ xung đột giữa các thao tác đồng thời lên cùng state.
- Locking không khóa tài nguyên cloud khỏi thao tác thủ công hoặc API ngoài Terraform.
- Locking không bảo đảm data source hoặc dữ liệu bên ngoài không đổi.
- Locking không giữ state bất biến trong toàn bộ thời gian review.
- Khi một thao tác khác ghi state, saved plan cũ có thể bị phát hiện stale khi apply.

Không nên cố giữ khóa trong suốt thời gian chờ phê duyệt bằng cách để một tiến trình treo. Cách đó có thể làm tắc các hoạt động hợp lệ và không bảo vệ được mọi thay đổi ngoài IaC. Hãy dùng điều phối pipeline, giới hạn concurrency và tạo lại plan khi cần.

## 5. Saved plan và rủi ro của khoảng thời gian chờ

Terraform hỗ trợ lưu plan vào file để một bước sau có thể xem xét và áp dụng đúng bản plan đó.

```shell
terraform plan -out=tfplan
terraform show -no-color tfplan
```

Sau khi được phê duyệt, pipeline có thể áp dụng saved plan:

```shell
terraform apply tfplan
```

Khi apply bằng file plan, Terraform thực hiện kế hoạch đã lưu thay vì tạo một plan tương tác mới. Điều này giúp bảo đảm người phê duyệt xem đúng nội dung mà pipeline sẽ áp dụng. Tuy nhiên, saved plan không phải bản xem trước luôn đúng bất kể thời gian chờ.

Terraform kiểm tra saved plan có còn phù hợp với state hiện tại hay không. Nếu state đã được cập nhật sau khi plan tạo, apply thường bị từ chối với lỗi saved plan stale. Nếu hạ tầng bị chỉnh sửa ngoài Terraform mà state chưa phản ánh, kiểm tra này có thể không phát hiện thay đổi đó.

### Saved plan cũng là dữ liệu nhạy cảm

File plan có thể chứa cấu hình, giá trị đầu vào và dữ liệu nhạy cảm cần thiết cho thao tác apply. Đánh dấu `sensitive` giúp che một số giá trị khi hiển thị, nhưng không làm file plan trở thành dữ liệu công khai an toàn.

Hãy:

- lưu plan như artifact có kiểm soát quyền truy cập;
- giới hạn ai được tải xuống hoặc áp dụng plan;
- gắn plan với commit, workspace, backend và lượt pipeline cụ thể;
- đặt thời hạn lưu và xóa artifact theo chính sách;
- không gửi plan qua kênh chat, email hoặc kho lưu trữ công khai;
- không tái sử dụng plan của môi trường này cho môi trường khác.

## 6. Một ví dụ về plan bị stale

Giả sử nhóm muốn tăng kích thước máy chủ production từ `small` lên `medium`.

1. Lúc 09:00, pipeline A tạo plan từ commit `abc123`, state serial 20. Plan dự kiến cập nhật một máy chủ.
2. Lúc 09:10, người phê duyệt xem plan và chuẩn bị chấp thuận.
3. Lúc 09:12, pipeline B apply một thay đổi khác trên cùng state, làm state serial tăng lên 21.
4. Lúc 09:15, pipeline A thử apply file plan đã tạo lúc 09:00.
5. Terraform phát hiện state không còn là phiên bản mà plan dựa vào và từ chối apply.

Pipeline A cần lấy mã và đầu vào đang có hiệu lực, tạo plan mới từ state serial 21, so sánh thay đổi mới với plan đã duyệt và yêu cầu review lại. Không được bỏ qua lỗi stale hoặc cố ép file plan cũ tiếp tục chạy.

Một trường hợp khác: nếu lúc 09:12 người vận hành sửa kích thước máy chủ trực tiếp trên cloud nhưng state Terraform chưa được cập nhật, serial có thể vẫn là 20. Khi đó, việc kiểm tra serial không đủ để chứng minh plan vẫn phù hợp. Một lượt plan mới có refresh sẽ giúp phát hiện khác biệt để nhóm đánh giá.

## 7. Thiết kế quy trình plan, review và apply

Một quy trình an toàn cần liên kết plan với đúng mã nguồn, đầu vào, state và môi trường.

### Bước 1: Xác định đầu vào bất biến cho lượt plan

Ghi nhận commit hoặc phiên bản module, phiên bản Terraform, provider lock file, workspace, backend, biến theo môi trường và danh tính dùng để truy cập API. Nếu đầu vào thay đổi, plan cần được tạo lại.

### Bước 2: Tạo plan và lưu artifact

Tạo saved plan từ đúng môi trường. Lưu file plan cùng metadata như commit SHA, pipeline run ID, workspace, thời điểm tạo và phiên bản toolchain. Nếu hệ thống hỗ trợ, ghi hash của artifact để xác minh file được apply chính là file đã review.

### Bước 3: Hiển thị và đánh giá thay đổi

Người review cần kiểm tra:

- tài nguyên nào sẽ được tạo, cập nhật, thay thế hoặc hủy;
- thay đổi có ảnh hưởng đến dữ liệu, mạng, quyền hoặc tính sẵn sàng không;
- có giá trị nào chưa biết khi apply không;
- plan có dùng đúng môi trường và state không;
- plan được tạo từ commit và dependency đã được xác định không;
- có dấu hiệu drift hoặc thay đổi ngoài dự kiến không.

### Bước 4: Phê duyệt đúng artifact

Approval phải gắn với đúng plan và ngữ cảnh. Nếu pipeline tạo plan mới, commit thay đổi hoặc đầu vào khác đi, sự phê duyệt cũ không tự động áp dụng cho plan mới.

### Bước 5: Kiểm tra độ mới trước khi apply

Trước apply, pipeline cần xác nhận:

- đúng artifact đã được phê duyệt;
- commit, workspace và backend vẫn đúng;
- plan chưa vượt quá thời hạn nội bộ;
- không có lượt triển khai khác đang chạy trên cùng state;
- state vẫn phù hợp; nếu Terraform báo stale thì dừng và tạo plan mới;
- nếu có thay đổi ngoài IaC hoặc thời gian chờ dài, thực hiện refresh/plan mới và review lại.

### Bước 6: Apply và xác minh

Apply saved plan đã được chấp thuận, sau đó kiểm tra trạng thái tài nguyên, dịch vụ và state. Ghi lại kết quả và thông tin kiểm toán để truy vết.

## 8. Giảm khoảng thời gian giữa plan và apply

Khoảng thời gian từ lúc plan tạo đến lúc apply càng dài, cơ hội để state hoặc môi trường thay đổi càng lớn. Có thể giảm rủi ro bằng cách:

1. Tạo plan gần thời điểm review và triển khai.
2. Tự động hóa review để giảm thời gian chờ mà vẫn giữ kiểm soát cần thiết.
3. Đặt thời hạn nội bộ cho plan artifact theo mức rủi ro.
4. Tuần tự hóa apply theo workspace/state để tránh các lượt chạy cạnh tranh.
5. Hạn chế thay đổi thủ công trên tài nguyên được IaC quản lý.
6. Dùng change window cho môi trường có nhiều nhóm cùng vận hành.
7. Khi plan chờ quá lâu hoặc có sự kiện thay đổi quan trọng, tạo plan mới.

Không nên chỉ rút ngắn thời gian phê duyệt bằng cách bỏ review. Mục tiêu là làm cho review đủ nhanh và đủ thông tin để plan vẫn phản ánh gần với trạng thái tại thời điểm apply.

## 9. Xử lý khi plan không còn hợp lệ

Khi apply báo saved plan stale hoặc pipeline nhận thấy ngữ cảnh đã thay đổi, hãy dừng quy trình hiện tại và thực hiện:

1. Giữ lại log, artifact và thông tin commit của lượt plan cũ để truy vết.
2. Xác định state đã thay đổi do pipeline khác, thao tác state hay nguyên nhân nào.
3. Kiểm tra có thay đổi trực tiếp trên hạ tầng ngoài IaC hay không.
4. Đồng bộ mã và đầu vào về phiên bản được dự định triển khai.
5. Chạy plan mới để refresh và tính lại thay đổi dự kiến.
6. So sánh plan mới với plan cũ; giải thích mọi thay đổi mới xuất hiện.
7. Yêu cầu review/phê duyệt lại nếu nội dung hoặc tác động thay đổi.
8. Apply plan mới và xác minh kết quả.

Nếu phát hiện drift, không tự động ghi đè ngay. Xác định thay đổi ngoài IaC có hợp lệ hay không. Nếu thay đổi được chấp nhận, cập nhật mã để phản ánh trạng thái mong muốn; nếu không, lập kế hoạch khôi phục qua IaC và đánh giá tác động trước khi apply.

Không dùng `-lock=false`, `force-unlock`, chỉnh sửa state thủ công hoặc `state push` để vượt qua lỗi plan stale. Những thao tác đó không làm plan cũ trở nên đúng và có thể gây xung đột state nghiêm trọng hơn.

## 10. Pipeline mẫu có kiểm soát freshness

Ví dụ dưới đây mô tả logic pipeline tổng quát, không gắn với cú pháp của một nhà cung cấp CI/CD cụ thể:

```yaml
jobs:
  plan:
    steps:
      - checkout: pinned_commit
      - setup: pinned_terraform_and_providers
      - validate: true
      - create_saved_plan: tfplan
      - publish_protected_artifact:
          file: tfplan
          metadata:
            commit: commit_sha
            workspace: production
            created_at: timestamp
            toolchain: locked_versions

  review:
    needs: plan
    steps:
      - show_plan: tfplan
      - policy_check: true
      - require_approval: production_change

  apply:
    needs: review
    concurrency: production_state
    steps:
      - verify_same_commit_and_artifact: true
      - verify_plan_age: organization_limit
      - apply_saved_plan: tfplan
      - verify_infrastructure: true
```

Đây là pseudocode để thể hiện các điểm kiểm soát. Cấu hình thực tế cần dùng cú pháp đúng của CI/CD đang triển khai và bảo đảm artifact được truyền nguyên vẹn giữa các job. Nếu plan vượt thời hạn hoặc có thay đổi state/ngữ cảnh, pipeline cần quay lại bước plan, hiển thị khác biệt và yêu cầu phê duyệt lại.

## 11. Các chiến lược theo mức độ rủi ro

Không phải mọi thay đổi đều cần cùng một thời hạn và quy trình. Có thể phân loại:

| Loại thay đổi | Ví dụ | Cách xử lý plan |
|---|---|---|
| Rủi ro thấp, môi trường tạm | Tạo tài nguyên sandbox có thể hủy | Plan và apply trong cùng job hoặc trong khoảng ngắn; vẫn kiểm tra artifact và state |
| Rủi ro trung bình | Thay đổi staging hoặc dịch vụ nội bộ | Review plan, approval theo nhóm và giới hạn thời gian chờ |
| Rủi ro cao | Thay đổi mạng, quyền, database hoặc production | Plan riêng cho môi trường, review kỹ, phê duyệt, freshness check và cửa sổ triển khai |
| Có thay đổi ngoài IaC | Sửa trực tiếp firewall hoặc tài nguyên qua console | Refresh/plan mới, điều tra drift và review tác động trước apply |

Thời hạn plan nên dựa trên tốc độ thay đổi của hệ thống và khả năng kiểm soát. Một plan cho sandbox có thể chỉ cần hiệu lực trong vài phút; plan production có thể yêu cầu tạo mới ngay trước cửa sổ triển khai. Đây là chính sách nội bộ, không phải thời hạn mặc định do Terraform áp đặt.

## 12. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Plan đã được duyệt thì hạ tầng sẽ không đổi | Approval chỉ xác nhận plan tại thời điểm review; tài nguyên và dịch vụ bên ngoài vẫn có thể thay đổi |
| State locking giữ khóa đến khi người dùng bấm approve | Khóa thường chỉ tồn tại trong thời gian lệnh đang chạy; nó không giữ state cố định suốt khoảng chờ review |
| Saved plan luôn phát hiện mọi drift | Kiểm tra stale dựa trên state không nhất thiết phát hiện thay đổi ngoài IaC chưa được ghi vào state |
| Plan cũ vài giờ luôn bị Terraform từ chối | Terraform không có thời hạn tuổi chung cho mọi plan; chính sách freshness cần được tổ chức quy định |
| Có commit mới nhưng vẫn dùng plan cũ được | Saved plan đại diện cho cấu hình và đầu vào tại lúc tạo; commit mới cần plan mới |
| Lỗi stale có thể xử lý bằng cách bỏ locking | Tắt khóa không cập nhật lại giả định trong plan và có thể làm state xung đột |
| Chạy apply lại nhiều lần sẽ tự sửa được | Cần xác định state, drift và tài nguyên đã thay đổi trước khi tạo plan mới |

## 13. Quy trình thực hành đề xuất

Khi thiết kế workflow thay đổi IaC, hãy thực hiện:

1. Xác định commit, toolchain, biến, backend và workspace cho mỗi lượt plan.
2. Refresh trạng thái cần thiết và tạo saved plan.
3. Lưu plan artifact có kiểm soát, gắn metadata và thời hạn nội bộ.
4. Hiển thị nội dung plan và thực hiện kiểm tra policy.
5. Phê duyệt đúng artifact, đúng môi trường và đúng phạm vi thay đổi.
6. Tuần tự hóa apply theo state; xác minh plan chưa hết hạn và vẫn gắn với commit được duyệt.
7. Nếu state thay đổi hoặc phát hiện drift/ngữ cảnh cũ, tạo plan mới và review lại.
8. Apply và kiểm tra tài nguyên, dịch vụ cùng state sau triển khai.
9. Lưu log, phê duyệt, artifact và kết quả theo chính sách kiểm toán.

## 14. Tự kiểm tra

Với một plan production được tạo buổi sáng và chỉ được phê duyệt vào buổi chiều, hãy trả lời:

- Plan dựa trên commit, biến, workspace và state nào?
- Có pipeline hoặc người vận hành nào đã thay đổi cùng state sau khi plan được tạo không?
- State locking còn hiệu lực trong lúc chờ phê duyệt không?
- Có tài nguyên nào bị chỉnh sửa trực tiếp ngoài IaC không?
- Data source, quota, policy hoặc quyền có thể đã thay đổi không?
- Làm thế nào xác nhận artifact được apply chính là artifact đã được review?
- Khi nào cần tạo plan mới và yêu cầu phê duyệt lại?
- Plan, state và log được bảo vệ như dữ liệu nhạy cảm ra sao?

Plan chỉ đáng tin khi các giả định quan trọng của nó vẫn phù hợp với trạng thái và ngữ cảnh tại thời điểm áp dụng. Rút ngắn khoảng chờ, quản lý concurrency, phát hiện drift và tạo lại plan khi cần sẽ giúp quy trình IaC an toàn và dễ dự đoán hơn.
