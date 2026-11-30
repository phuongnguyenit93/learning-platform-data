# Nhận diện plan lỗi thời và điều kiện cần tạo lại trước khi apply

Terraform plan là bản ghi kế hoạch thay đổi được tính từ cấu hình, state và dữ liệu mà provider đọc được tại thời điểm lập kế hoạch. Trong quy trình có review hoặc phê duyệt, nhóm thường lưu plan thành một file rồi dùng chính file đó để apply. Cách làm này giúp triển khai đúng nội dung đã được duyệt, nhưng plan chỉ đáng tin cậy khi những điều kiện nền tảng của nó vẫn còn phù hợp.

Một saved plan có thể bị Terraform từ chối vì state đã thay đổi kể từ lúc lập kế hoạch. Ngoài lỗi stale được Terraform phát hiện, plan cũng có thể lỗi thời về mặt vận hành nếu mã nguồn, biến đầu vào, provider, workspace, danh tính cloud hoặc hạ tầng thực tế đã thay đổi. Trường hợp thứ hai không phải lúc nào cũng tạo ra thông báo stale rõ ràng; nếu vẫn apply, hệ thống có thể thực hiện một kế hoạch không còn phản ánh điều người review định phê duyệt.

Bài học này hướng dẫn cách nhận diện hai dạng lỗi thời, hiểu quan hệ giữa saved plan và state, xác định điều kiện cần lập kế hoạch mới, và xây dựng quy trình review/apply có thể kiểm soát.

## 1. Plan là ảnh chụp của một thời điểm

Khi chạy **terraform plan**, Terraform đọc cấu hình, các giá trị đầu vào, state hiện tại và trạng thái tài nguyên mà provider có thể truy vấn. Từ dữ liệu đó, Terraform tính toán những thao tác cần thiết để đưa hạ tầng về trạng thái mong muốn.

Lệnh plan thông thường hiển thị kế hoạch trên terminal:

~~~bash
terraform plan
~~~

Để lưu kế hoạch vào file:

~~~bash
terraform plan -out=tfplan
~~~

File **tfplan** là saved plan. Nó chứa thông tin cần thiết để apply đúng kế hoạch đã được tạo, bao gồm cấu hình và dữ liệu đầu vào được sử dụng, snapshot state liên quan và các thay đổi đã tính toán. Saved plan có thể chứa dữ liệu nhạy cảm, kể cả khi terminal đã che các giá trị sensitive.

Khi apply file đã lưu:

~~~bash
terraform apply tfplan
~~~

Terraform thực hiện kế hoạch trong file. Lệnh này không tạo một plan mới từ mã nguồn và biến đầu vào hiện tại. Vì vậy, nếu những điều kiện đã dùng để lập plan thay đổi, cần xem xét tạo plan mới trước khi apply.

### 1.1. Phân biệt plan hiển thị và saved plan

| Cách chạy | Kết quả | Hành vi khi apply |
|---|---|---|
| **terraform plan** | Tính và hiển thị kế hoạch | Chưa thực hiện thay đổi |
| **terraform plan -out=tfplan** | Tính kế hoạch và lưu thành file | File có thể được review rồi apply |
| **terraform apply** | Tạo một plan mới, hiển thị để xác nhận theo chế độ tương tác | Apply kế hoạch vừa tính sau khi xác nhận |
| **terraform apply tfplan** | Đọc kế hoạch đã lưu | Thực hiện đúng saved plan nếu vẫn hợp lệ |

Dùng saved plan thường phù hợp với CI/CD khi muốn bảo đảm artifact được review chính là artifact được triển khai. Với lệnh **terraform apply** không truyền plan file, Terraform sẽ lập kế hoạch mới dựa trên cấu hình và state hiện tại.

### 1.2. Plan không phải cam kết rằng hạ tầng sẽ giữ nguyên

Plan phản ánh dữ liệu Terraform quan sát được tại thời điểm lập kế hoạch. Sau đó, một người vận hành, hệ thống tự động hoặc một Terraform run khác có thể thay đổi state hoặc hạ tầng.

Do đó, plan có hai giới hạn cần nhớ:

- Terraform có thể phát hiện saved plan không còn khớp với state đã được ghi nhận.
- Một thay đổi ngoài Terraform có thể làm hạ tầng thực tế khác với plan mà không nhất thiết làm thay đổi state serial.

Điều thứ nhất thường dẫn tới lỗi stale rõ ràng khi apply. Điều thứ hai cần được quản lý bằng quy trình kiểm soát thay đổi, refresh/plan mới và review lại trước khi triển khai.

## 2. Saved plan bị stale theo state nghĩa là gì?

Terraform lưu metadata trong state, trong đó có **lineage** và **serial**:

- **Lineage** là định danh của một dòng state. Nó giúp phân biệt state của một cấu hình/backend với một state khác.
- **Serial** là số thứ tự phiên bản của state trong cùng lineage. Khi state được ghi nhận thay đổi, serial được tăng lên.

Saved plan được tạo dựa trên snapshot state cụ thể. Khi apply, Terraform kiểm tra state hiện tại có còn phù hợp với snapshot mà plan dựa vào hay không. Nếu state đã thay đổi theo cách làm saved plan không còn hợp lệ, Terraform từ chối apply.

Thông báo thường gặp có nội dung tương tự:

~~~text
Error: Saved plan is stale

The given plan file can no longer be applied because the state was changed
by another operation after the plan was created.
~~~

Nội dung chính xác có thể khác theo phiên bản Terraform và backend. Ý nghĩa là state đã được cập nhật sau khi plan file được tạo; cần lập kế hoạch mới từ state hiện tại.

### 2.1. Vì sao state serial có thể thay đổi?

Một số tình huống thường gặp:

- Một người khác chạy **terraform apply** trên cùng state.
- Một pipeline khác apply thay đổi trước khi pipeline hiện tại được duyệt.
- Một thao tác refresh-only cập nhật state.
- Một lệnh import hoặc thao tác quản trị state ghi lại state.
- Một lần apply trước đó thất bại một phần nhưng vẫn cập nhật state cho các thao tác đã hoàn tất.
- State được khôi phục từ backup hoặc di chuyển theo quy trình quản trị.

Ví dụ, hai pipeline cùng tạo plan từ state serial 20. Pipeline A apply trước và ghi state serial 21. Saved plan của pipeline B vẫn dựa trên serial 20. Khi pipeline B apply, Terraform nhận ra snapshot state không còn khớp và báo stale.

~~~mermaid
sequenceDiagram
    participant A as Pipeline A
    participant B as Pipeline B
    participant S as Shared state
    A->>S: Đọc state serial 20
    B->>S: Đọc state serial 20
    A->>A: Tạo plan A
    B->>B: Tạo plan B
    A->>S: Apply A, ghi serial 21
    B->>S: Apply plan B dựa trên serial 20
    S-->>B: Từ chối vì saved plan stale
    B->>B: Tạo và review plan mới
~~~

Terraform ngăn pipeline B áp dụng một kế hoạch dựa trên snapshot state cũ. Đây là cơ chế bảo vệ tính nhất quán của state.

### 2.2. State lock và stale plan là hai vấn đề khác nhau

Backend hỗ trợ state locking sẽ khóa state trong thời gian một thao tác cần quyền ghi hoặc đọc/ghi đang chạy. Khóa giúp ngăn hai tiến trình Terraform đồng thời sửa state.

Tuy nhiên, lock không thường được giữ trong toàn bộ khoảng thời gian giữa plan và approval. Một pipeline có thể tạo saved plan, nhả lock, chờ người review, rồi apply sau đó. Trong khoảng chờ, pipeline khác có thể apply và cập nhật state.

| Tình huống | Ý nghĩa | Cách xử lý |
|---|---|---|
| Không lấy được state lock | Một tiến trình khác đang giữ khóa | Chờ thao tác kia kết thúc; kiểm tra lock và thử lại |
| Saved plan stale | State đã thay đổi so với snapshot trong plan | Tạo plan mới từ state hiện tại và review lại |
| Hạ tầng drift ngoài Terraform | Nền tảng thay đổi nhưng state có thể chưa đổi | Refresh/plan mới để đánh giá khác biệt |
| Plan không còn phù hợp với commit hoặc input | Artifact không còn đại diện cho thay đổi được yêu cầu | Tạo plan mới từ đúng mã nguồn và input |

Không dùng **-lock=false** để né lỗi khóa trong workflow dùng chung. Bỏ khóa có thể cho phép các thao tác cạnh tranh cập nhật state và làm tăng nguy cơ hỏng hoặc mất thông tin state.

## 3. Plan có thể lỗi thời về vận hành dù Terraform chưa báo stale

Không phải mọi thay đổi sau lúc plan đều làm serial của state tăng. Một saved plan có thể vượt qua kiểm tra stale của Terraform nhưng vẫn không còn phù hợp với quyết định triển khai hiện tại.

Ví dụ, sau khi tạo plan:

- Pull request được cập nhật và mã HCL đã thay đổi.
- Tệp biến hoặc biến môi trường được điều chỉnh.
- Người vận hành chuyển sang workspace khác hoặc thay đổi backend.
- Provider lock file được cập nhật.
- Một người thay đổi thủ công thuộc tính của tài nguyên cloud.
- Một sự kiện bảo mật hoặc vận hành yêu cầu dừng thay đổi.
- Cửa sổ bảo trì hoặc thời điểm hiệu lực của dữ liệu đã qua.

Saved plan lưu kế hoạch đã tính trước đó. Khi chạy **terraform apply tfplan**, Terraform không đọc lại toàn bộ cấu hình hiện tại để tạo một kế hoạch mới thay thế file cũ. Do đó, cần kiểm tra bối cảnh trước khi apply, kể cả khi không có lỗi stale.

### 3.1. Mã nguồn hoặc module thay đổi

Giả sử plan được tạo từ commit A. Trong lúc chờ approval, pull request được cập nhật thành commit B và thay đổi cấu hình resource.

Nếu apply saved plan của commit A, Terraform sẽ thực hiện kế hoạch được tính từ nội dung cũ. Kết quả có thể không còn phù hợp với phiên bản code mà reviewer vừa xem hoặc phiên bản dự kiến merge.

Cần tạo plan mới khi:

- HCL trong root module thay đổi.
- Module nguồn được cập nhật hoặc đổi version.
- Một module con được sửa và ảnh hưởng tới resource trong plan.
- Provider configuration hoặc cấu hình backend thay đổi.
- Lock file thay đổi làm lựa chọn provider khác đi.

Nên gắn mỗi plan artifact với commit SHA và pull request cụ thể. Trước apply, xác nhận commit của artifact vẫn là commit đã được review và được phép triển khai.

### 3.2. Biến đầu vào hoặc môi trường chạy thay đổi

Saved plan sử dụng các giá trị đầu vào tại thời điểm plan được tạo. Thay đổi các nguồn input sau đó không làm saved plan tự tính lại:

- Tệp **terraform.tfvars** hoặc tệp biến môi trường cụ thể.
- Tham số **-var** hoặc **-var-file**.
- Biến môi trường **TF_VAR_...**.
- Các giá trị được cấp từ hệ thống CI/CD.
- Workspace, backend, tài khoản hoặc region được chọn.

Nếu input mới là input cần triển khai, phải tạo plan mới bằng đúng bộ input đó. Không apply một file cũ rồi kỳ vọng Terraform tự lấy giá trị mới từ biến môi trường.

### 3.3. Provider hoặc phiên bản Terraform thay đổi

Provider quyết định cách Terraform đọc và thao tác với tài nguyên. Một thay đổi phiên bản provider có thể làm thay đổi schema, default, quy tắc diff hoặc hành vi API. Phiên bản Terraform CLI cũng có thể ảnh hưởng cách cấu hình và plan được xử lý.

Nếu lock file hoặc phiên bản công cụ thay đổi sau khi tạo plan, hãy khởi tạo và tạo lại plan theo phiên bản được dự án phê duyệt. Không trộn plan artifact được tạo bởi một bộ công cụ với môi trường apply đã thay đổi ngoài quy trình.

### 3.4. Workspace, backend hoặc danh tính cloud thay đổi

Một plan được tạo cho state của workspace **staging** không phải kế hoạch để áp dụng cho **production**. Tương tự, thay đổi backend, tài khoản AWS, role hoặc region có thể khiến bối cảnh triển khai khác với bối cảnh reviewer đã duyệt.

Trước khi apply, xác minh tối thiểu:

- Root module và backend.
- Workspace hiện tại.
- Cloud account/project/subscription.
- Role hoặc principal đang sử dụng.
- Region hoặc khu vực triển khai.
- Commit, biến đầu vào và provider lock file.

Nếu bất kỳ thông tin nào không khớp với bản ghi review, dừng và tạo lại plan từ đúng môi trường.

## 4. Drift ngoài Terraform và tác động tới saved plan

Drift xảy ra khi trạng thái thực tế trên nền tảng khác với cấu hình Terraform mong muốn hoặc state mà Terraform đang lưu. Drift có thể do chỉnh sửa thủ công, hệ thống tự động khác hoặc thay đổi do chính sách nền tảng.

Ví dụ:

1. Terraform tạo plan để đổi tag của một EC2 instance.
2. Trong lúc chờ approval, người vận hành thay đổi security group trực tiếp trên AWS.
3. State Terraform chưa được cập nhật nên serial có thể vẫn như lúc plan.
4. Saved plan không nhất thiết bị đánh dấu stale chỉ vì thay đổi ngoài cloud.
5. Apply có thể ghi đè một phần thay đổi, gặp lỗi API hoặc tạo ra trạng thái khác với điều reviewer nghĩ.

Vì vậy, thông báo stale theo state không phải cơ chế phát hiện mọi thay đổi ngoài nền tảng. Nếu có khả năng drift hoặc có thay đổi bên ngoài kể từ lúc plan, hãy refresh và tạo plan mới trước khi apply.

### 4.1. Dùng refresh-only để xem thay đổi bên ngoài

Lệnh:

~~~bash
terraform plan -refresh-only
~~~

Refresh-only plan cho biết Terraform cần cập nhật state thế nào để phản ánh trạng thái thực tế mà provider đọc được. Nó không lập kế hoạch thay đổi hạ tầng để đưa tài nguyên về cấu hình.

Nếu những thay đổi bên ngoài là hợp lệ và cần được ghi nhận, có thể review rồi thực hiện:

~~~bash
terraform apply -refresh-only
~~~

Lệnh này cập nhật state theo dữ liệu provider đọc được mà không thay đổi đối tượng cloud. Sau đó, chạy plan thông thường để xem cấu hình hiện tại còn khác với hạ tầng thực tế ở điểm nào.

Nếu drift không được chấp nhận và hạ tầng cần trở về cấu hình, dùng plan thông thường sau khi refresh để xem Terraform đề xuất sửa lại điều gì. Không apply trước khi hiểu tác động.

### 4.2. Phân biệt refresh-only với plan thông thường

| Lệnh | Mục tiêu | Có yêu cầu thay đổi hạ tầng không? |
|---|---|---|
| **terraform plan** | Tính thay đổi để hạ tầng phù hợp cấu hình | Chỉ lập kế hoạch, chưa thay đổi |
| **terraform plan -refresh-only** | Tính thay đổi state để phản ánh hạ tầng thực tế | Chỉ lập kế hoạch, chưa thay đổi |
| **terraform apply -refresh-only** | Ghi nhận trạng thái thực tế vào state | Không thay đổi hạ tầng |
| **terraform apply** | Tính plan mới rồi apply sau khi xác nhận | Có thể thay đổi hạ tầng |
| **terraform apply tfplan** | Apply saved plan đã lưu | Thực hiện thay đổi đã có trong file nếu plan còn hợp lệ |

Refresh-only không sửa nguyên nhân gây drift. Nó chỉ ghi nhận trạng thái quan sát được vào state. Sau đó vẫn cần quyết định cấu hình có nên được cập nhật để chấp nhận trạng thái đó hay cần đưa hạ tầng về trạng thái mong muốn.

## 5. Những tín hiệu cho biết cần tạo plan mới

Có thể nhóm tín hiệu thành ba loại.

### 5.1. Terraform từ chối saved plan

Đây là tín hiệu rõ nhất:

- Thông báo **Saved plan is stale**.
- State đã thay đổi bởi một operation khác.
- State lineage hoặc serial hiện tại không còn khớp với snapshot plan.
- Backend cho biết state đã được ghi bởi một run mới hơn.

Khi gặp lỗi này, không tiếp tục retry cùng file plan. Hãy lấy state mới nhất, chạy plan mới và review lại toàn bộ thay đổi.

### 5.2. Bối cảnh triển khai thay đổi

Ngay cả khi Terraform chưa báo lỗi, cần tạo plan mới nếu:

- Commit hoặc module nguồn thay đổi.
- Biến đầu vào hoặc var file thay đổi.
- Provider version, lock file hoặc CLI thay đổi.
- Workspace, backend, account, role hoặc region thay đổi.
- Plan được tạo cho một pull request đã bị thay thế hoặc đóng.
- Approval gắn với một phiên bản code khác.

Đây là yêu cầu về tính toàn vẹn quy trình: artifact được apply phải đại diện cho đúng nội dung đã review.

### 5.3. Hạ tầng thực tế có thể đã thay đổi

Cần tạo plan mới khi:

- Có thay đổi thủ công trên cloud console hoặc API.
- Có pipeline khác quản lý cùng một tài nguyên.
- Một lần apply trước đó thất bại hoặc hoàn tất một phần.
- Có thay đổi từ autoscaling, policy controller hoặc dịch vụ tự động.
- Data source phụ thuộc dữ liệu động hoặc kết quả truy vấn đã thay đổi.
- Plan đã chờ quá lâu so với chu kỳ thay đổi của hệ thống.

Không có một thời hạn cố định áp dụng cho mọi plan. Plan cho môi trường thử nghiệm ít thay đổi có thể giữ giá trị lâu hơn plan cho hệ thống production thay đổi liên tục. Tổ chức nên quy định thời hạn tối đa theo mức độ rủi ro và yêu cầu vận hành.

## 6. Đọc plan để đánh giá mức độ còn phù hợp

Trước khi apply saved plan, reviewer nên xem lại nội dung file và thông tin gắn với artifact.

Dùng:

~~~bash
terraform show tfplan
~~~

Để xem dạng không có màu, phù hợp lưu trong một số hệ thống review:

~~~bash
terraform show -no-color tfplan
~~~

Có thể xuất JSON cho công cụ phân tích:

~~~bash
terraform show -json tfplan
~~~

JSON plan có thể chứa dữ liệu nhạy cảm. Chỉ sử dụng trong môi trường có quyền truy cập phù hợp và không đẩy toàn bộ nội dung vào log công khai.

### 6.1. Những nội dung cần review

Kiểm tra:

- Resource nào sẽ được tạo, cập nhật, thay thế hoặc xóa.
- Thay đổi nào là in-place, thay đổi nào buộc replacement.
- Thuộc tính nào chưa biết cho tới apply.
- Data source nào sẽ được đọc trong apply.
- Provider và module nào tham gia.
- Có thay đổi nào ngoài phạm vi pull request không.
- Có thao tác nào tác động dữ liệu, quyền truy cập, mạng hoặc bảo mật không.
- Có output hoặc artifact chứa dữ liệu nhạy cảm không.

Đọc phần tổng kết ở cuối plan là chưa đủ. Với thay đổi quan trọng, cần xem từng resource và các thuộc tính gây replacement hoặc xóa.

### 6.2. Đối chiếu plan với bối cảnh review

Một plan chỉ có ý nghĩa khi có thể trả lời:

| Câu hỏi | Bằng chứng cần đối chiếu |
|---|---|
| Plan thuộc commit nào? | Commit SHA hoặc pull request |
| Plan tạo cho môi trường nào? | Backend, workspace, account và region |
| Dùng phiên bản công cụ nào? | Terraform CLI và provider lock file |
| Dùng bộ input nào? | Var file và nguồn biến đã được ghi nhận |
| Plan được tạo lúc nào? | Thời điểm tạo artifact hoặc CI run |
| Ai đã review? | Approval hoặc trạng thái review trong pipeline |
| Artifact nào được apply? | Tên/ID/checksum của saved plan |

Nếu không xác định được plan thuộc commit, môi trường hoặc lần review nào, không nên dùng nó cho production. Hãy tạo lại plan trong pipeline có thể truy vết.

## 7. Quy trình tạo lại plan khi state đã thay đổi

Khi nhận lỗi stale, xử lý theo trình tự:

1. Dừng apply và giữ lại thông báo lỗi để điều tra.
2. Xác nhận không có thao tác Terraform khác vẫn đang chạy.
3. Kiểm tra workspace, backend và cloud identity hiện tại.
4. Lấy state mới nhất qua backend theo cơ chế được hỗ trợ.
5. Xác định thay đổi nào đã cập nhật state kể từ lúc plan cũ được tạo.
6. Xem các commit, input hoặc thay đổi hạ tầng mới có liên quan.
7. Chạy plan mới và lưu thành artifact mới.
8. Review lại toàn bộ plan, kể cả những thay đổi đã từng được duyệt.
9. Gắn approval với artifact mới.
10. Apply đúng artifact mới đã được review.

Ví dụ:

~~~bash
terraform workspace show
terraform providers
terraform plan -out=tfplan-new
terraform show tfplan-new
~~~

Sau khi review và phê duyệt plan mới:

~~~bash
terraform apply tfplan-new
~~~

Tên file chỉ là ví dụ. Trong CI/CD, nên dùng artifact ID duy nhất hoặc tên có run ID/commit SHA để tránh nhầm file cũ với file mới.

Không chỉnh sửa trực tiếp nội dung plan file. Saved plan là định dạng do Terraform tạo; không nên sửa, ghép hoặc tái sử dụng bằng cách thay đổi thủ công.

## 8. Quy trình review và apply có kiểm soát trong CI/CD

Một pipeline có thể chia thành các giai đoạn sau:

~~~mermaid
flowchart TD
    A["Commit được chọn"] --> B["Khởi tạo đúng Terraform và provider"]
    B --> C["Xác nhận backend, workspace, identity"]
    C --> D["Tạo saved plan"]
    D --> E["Lưu artifact được bảo vệ"]
    E --> F["Review thay đổi và approval"]
    F --> G{"State và bối cảnh còn hợp lệ?"}
    G -->|"Có"| H["Apply đúng saved plan"]
    G -->|"Không"| I["Tạo plan mới"]
    I --> J["Review và approval lại"]
    J --> G
    H --> K["Kiểm tra kết quả và lưu audit"]
~~~

### 8.1. Gắn metadata với plan artifact

Mỗi plan artifact nên được liên kết với:

- Commit SHA.
- Pull request hoặc change request.
- Root module.
- Backend và workspace.
- Account/project/subscription và region.
- Phiên bản Terraform CLI.
- Provider lock file hoặc checksum.
- Tệp biến và nguồn input.
- Thời điểm tạo plan.
- CI run ID và người review.

Không cần lưu secret trong metadata. Chỉ lưu định danh hoặc checksum cần thiết để xác định đúng bộ cấu hình đã tạo plan.

### 8.2. Tạo plan và lưu artifact

Ví dụ lệnh trong bước plan:

~~~bash
terraform init -lockfile=readonly
terraform workspace show
terraform plan -out=tfplan
terraform show -no-color tfplan
~~~

Trong pipeline, lưu **tfplan** dưới dạng artifact được bảo vệ. Hạn chế người có thể tải artifact và đặt thời hạn lưu theo chính sách. Plan file có thể chứa giá trị nhạy cảm và dữ liệu hạ tầng nội bộ.

### 8.3. Apply đúng artifact đã review

Ở bước apply, lấy đúng artifact từ run đã được phê duyệt và kiểm tra lại bối cảnh triển khai. Sau đó:

~~~bash
terraform apply tfplan
~~~

Nếu state đã thay đổi và Terraform từ chối file, tạo plan mới. Nếu commit hoặc input không còn khớp approval, tạo plan mới ngay cả khi Terraform không báo stale.

Không chạy một lệnh **terraform apply** không có plan file để thay thế saved plan đã review mà không có vòng review mới. Lệnh đó có thể tạo một kế hoạch khác với artifact được phê duyệt.

### 8.4. Approval phải gắn với plan cụ thể

Approval nên gắn với một artifact xác định, không chỉ gắn với một pipeline chung. Nếu plan được tạo lại, nội dung có thể khác; do đó cần review lại và lấy approval mới.

Một hệ thống có thể lưu checksum hoặc ID của artifact để bảo đảm bước apply nhận đúng file mà reviewer đã xem. Đồng thời, cần xác nhận commit, workspace và input không đổi giữa review và apply.

## 9. Các tình huống thực tế

### Tình huống 1: Pipeline khác apply trước

Pipeline A và B cùng tạo plan từ một state. A được duyệt và apply, state tăng serial. B sau đó thử apply plan cũ và nhận lỗi **Saved plan is stale**.

Cách xử lý: B không retry file cũ. B tạo plan mới từ state hiện tại, review lại thay đổi còn cần thiết và lấy approval mới.

### Tình huống 2: Pull request được cập nhật sau approval

Plan được tạo từ commit A và đã được review. Sau đó tác giả push commit B thay đổi số lượng instance. Terraform có thể vẫn chấp nhận file plan A nếu state chưa đổi, nhưng file đó không đại diện cho commit B.

Cách xử lý: hủy hoặc đánh dấu plan A không còn dùng được; tạo plan mới từ commit B và review lại.

### Tình huống 3: Người vận hành sửa security group ngoài Terraform

Plan được tạo để cập nhật một resource. Trong lúc chờ duyệt, người vận hành thay đổi rule trực tiếp trên cloud. State có thể chưa đổi nên saved plan không nhất thiết bị đánh dấu stale.

Cách xử lý: refresh và tạo plan mới để phát hiện drift. Xác định thay đổi bên ngoài có được chấp nhận hay cần hoàn nguyên; review plan sau khi đã hiểu trạng thái thực tế.

### Tình huống 4: Tệp biến production được cập nhật

Plan được tạo với số replica là 2. Sau đó nhóm vận hành cập nhật biến production thành 4. Saved plan cũ vẫn chứa giá trị được dùng khi lập kế hoạch.

Cách xử lý: tạo plan mới bằng tệp biến đã cập nhật, đối chiếu thay đổi replica và review lại.

### Tình huống 5: Apply trước đó thất bại một phần

Một lần apply tạo được một số resource nhưng gặp lỗi ở bước tiếp theo. State có thể đã được cập nhật cho những thao tác hoàn tất. Saved plan ban đầu không còn là cơ sở đáng tin cậy cho lần chạy tiếp.

Cách xử lý: kiểm tra state và hạ tầng thực tế, xác định resource nào đã được tạo hoặc thay đổi, rồi tạo plan mới. Không giả định apply thất bại đồng nghĩa không có thay đổi nào xảy ra.

### Tình huống 6: Workspace bị chuyển nhầm

Plan được tạo trong workspace **staging**, nhưng bước apply được cấu hình chạy ở workspace **production**. Dù file plan có thể mang theo thông tin state liên quan, đây vẫn là sai lệch môi trường nghiêm trọng và không được tiếp tục.

Cách xử lý: dừng pipeline, xác minh backend/workspace và tạo plan trong đúng môi trường. Không dùng một artifact cho môi trường khác với môi trường được review.

## 10. Những cách xử lý sai cần tránh

### Retry saved plan cũ nhiều lần

Khi Terraform báo stale, lỗi không tự biến mất bằng cách chạy lại cùng file. Cần lấy state mới và tạo plan mới.

### Dùng -lock=false để vượt qua vấn đề state

Tắt khóa không làm saved plan trở nên mới. Nó chỉ bỏ một lớp bảo vệ đồng thời và có thể khiến nhiều tiến trình ghi state cạnh tranh.

### Dùng force-unlock khi chưa xác định lock bị bỏ quên

**terraform force-unlock** chỉ nên dùng khi đã xác minh lock thuộc một thao tác không còn chạy và có quy trình xử lý phù hợp. Nó không phải lệnh sửa stale plan và không làm state snapshot trong plan trở nên mới.

### Apply plan cũ vì nghĩ thay đổi chỉ nhỏ

Một thay đổi nhỏ vẫn có thể ảnh hưởng dependency, security rule, IAM hoặc resource replacement. Approval phải gắn với nội dung plan cụ thể. Khi nội dung hoặc bối cảnh thay đổi, cần review lại.

### Chỉ kiểm tra timestamp của file

Timestamp giúp biết artifact được tạo khi nào, nhưng không xác nhận state, commit, input hoặc hạ tầng vẫn giống lúc plan. Cần đối chiếu metadata và tạo plan mới khi có thay đổi.

### Chỉ dựa vào lock file

Lock file cố định lựa chọn provider, nhưng không cố định state, biến đầu vào, workspace, tài khoản cloud hoặc hạ tầng thực tế. Đây chỉ là một phần của bối cảnh plan.

### Cho rằng plan stale luôn phát hiện drift

Terraform kiểm tra snapshot state khi apply saved plan. Thay đổi ngoài nền tảng có thể chưa được ghi vào state và do đó không nhất thiết tạo lỗi stale. Cần refresh/plan mới khi có dấu hiệu thay đổi bên ngoài.

## 11. Checklist trước khi apply saved plan

Trước khi apply, người vận hành hoặc pipeline cần xác nhận:

- [ ] Plan file được tạo từ commit đã được review.
- [ ] Root module và module nguồn không thay đổi sau khi plan.
- [ ] Bộ biến đầu vào và nguồn cấp biến vẫn đúng.
- [ ] Terraform CLI và provider lock file đúng phiên bản được phê duyệt.
- [ ] Backend và workspace trùng với môi trường được review.
- [ ] Cloud account, role và region đúng.
- [ ] Không có Terraform run khác đã cập nhật state kể từ lúc plan.
- [ ] Không có thay đổi thủ công hoặc drift chưa được đánh giá.
- [ ] Plan artifact chưa hết thời hạn theo chính sách của tổ chức.
- [ ] Approval gắn với đúng artifact sẽ được apply.
- [ ] Artifact và log được bảo vệ vì có thể chứa dữ liệu nhạy cảm.

Nếu bất kỳ điều kiện quan trọng nào không còn đúng hoặc không xác minh được, dừng apply và tạo plan mới từ bối cảnh đã được xác nhận.

## 12. Ghi nhớ

Saved plan được tạo từ cấu hình, input và snapshot state tại một thời điểm. Nếu state thay đổi sau đó, Terraform có thể từ chối apply với lỗi **Saved plan is stale**. State lock ngăn các thao tác ghi đồng thời trong thời gian chạy, nhưng không giữ khóa trong toàn bộ khoảng chờ review/approval.

Plan cũng có thể lỗi thời về vận hành khi commit, module, biến, provider, workspace, backend, danh tính cloud hoặc hạ tầng thực tế thay đổi. Những trường hợp này không phải lúc nào cũng được Terraform tự nhận diện là stale. Vì vậy, trước apply cần đối chiếu artifact với bối cảnh đã review, kiểm tra drift khi cần và tạo plan mới nếu điều kiện thay đổi.

Khi plan bị stale, không retry file cũ, không tắt state locking và không bỏ qua review. Hãy lấy state mới nhất, tạo saved plan mới, kiểm tra toàn bộ thay đổi, gắn approval với artifact mới rồi apply đúng file đã được duyệt.
