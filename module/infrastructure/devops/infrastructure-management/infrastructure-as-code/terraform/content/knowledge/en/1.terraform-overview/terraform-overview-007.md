# Nhận diện giới hạn của Terraform trong quản lý ứng dụng và dữ liệu nghiệp vụ

**Chương: Tổng quan Terraform**

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, người học thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình plan/apply và đồ thị phụ thuộc. Module cũng hướng dẫn bảo vệ state, sử dụng backend và khóa, phát hiện drift, kiểm thử thay đổi và tích hợp CI/CD để triển khai hạ tầng có kiểm soát. Để áp dụng đúng các kỹ thuật đó, cần xác định rõ Terraform quản lý tốt những gì và giới hạn của nó nằm ở đâu khi phạm vi công việc chuyển sang ứng dụng hoặc dữ liệu nghiệp vụ.

Terraform là công cụ Infrastructure as Code (IaC). Người vận hành mô tả trạng thái mong muốn của các tài nguyên mà provider hỗ trợ; Terraform so sánh mô tả đó với state và trạng thái từ hệ thống đích, lập kế hoạch thay đổi rồi thực hiện khi được chấp thuận. Mô hình này phù hợp với tài nguyên hạ tầng có vòng đời tương đối rõ ràng như mạng, máy ảo, quyền truy cập, cụm máy chủ, dịch vụ cơ sở dữ liệu được quản lý, DNS và các cấu hình nền tảng.

Giới hạn cốt lõi nằm ở ranh giới của mô hình tài nguyên. Terraform quản lý vòng đời của những đối tượng được biểu diễn qua provider. Nó không tự trở thành công cụ xây dựng phần mềm, hệ thống triển khai ứng dụng, bộ điều phối tác vụ nghiệp vụ hay nền tảng quản trị dữ liệu. Một số provider có thể tạo hoặc cấu hình đối tượng ở tầng ứng dụng và cơ sở dữ liệu, nhưng khả năng đó không đồng nghĩa Terraform phù hợp để điều khiển mọi hoạt động bên trong các hệ thống ấy.

## 1. Phân biệt hạ tầng, ứng dụng và dữ liệu nghiệp vụ

Ba lớp thường cùng xuất hiện trong một hệ thống nhưng có đặc tính quản lý khác nhau:

| Lớp | Ví dụ | Câu hỏi quản lý chính | Công cụ hoặc cơ chế phù hợp |
|---|---|---|---|
| Hạ tầng | VPC, subnet, máy ảo, load balancer, cụm Kubernetes, dịch vụ cơ sở dữ liệu | Tài nguyên nào cần tồn tại, cấu hình ra sao, phụ thuộc vào đâu? | Terraform và provider tương ứng |
| Ứng dụng | Mã nguồn, gói build, phiên bản phát hành, tiến trình, cấu hình runtime | Phiên bản nào được kiểm thử và triển khai? Làm sao rollout hoặc rollback? | CI/CD, hệ thống phát hành, orchestrator và công cụ cấu hình |
| Dữ liệu nghiệp vụ | Đơn hàng, tài khoản, số dư, hồ sơ khách hàng, lược đồ bảng, quy tắc lưu giữ | Dữ liệu có đúng, nhất quán, an toàn và đáp ứng quy tắc nghiệp vụ không? | Ứng dụng, công cụ migration, hệ thống ETL/ELT, công cụ quản trị và sao lưu dữ liệu |

Ranh giới không phải lúc nào cũng trùng với ranh giới sản phẩm. Ví dụ, một cơ sở dữ liệu được quản lý là tài nguyên hạ tầng; các tham số máy chủ và chính sách truy cập có thể là cấu hình nền tảng; bảng, chỉ mục, migration và bản ghi đơn hàng lại thuộc các lớp khác nhau. Cần phân loại theo mục đích và vòng đời của đối tượng thay vì chỉ dựa vào việc đối tượng đó nằm trong cùng một dịch vụ.

## 2. Những giới hạn khi quản lý ứng dụng

### 2.1. Terraform không thay thế quy trình phát triển và phát hành phần mềm

Terraform không đảm nhiệm các công việc chính của vòng đời phần mềm như biên dịch mã nguồn, chạy unit test, quét lỗ hổng trong dependency, đóng gói artifact, ký image, kiểm thử tích hợp hoặc quyết định phiên bản nào đủ điều kiện phát hành. Đây là trách nhiệm của quy trình build và CI/CD.

Terraform có thể tạo hạ tầng cho ứng dụng, chẳng hạn cụm Kubernetes, nhóm máy ảo, load balancer, registry hoặc dịch vụ chạy container. Một số provider còn cho phép khai báo đối tượng triển khai như Kubernetes Deployment hoặc Helm release. Trong trường hợp đó, Terraform quản lý cấu hình và vòng đời của đối tượng được provider mô hình hóa; nó vẫn không thay thế toàn bộ quy trình kiểm thử, phát hành, theo dõi sức khỏe, rollout theo chính sách của tổ chức và xử lý sự cố ứng dụng.

Ví dụ, Terraform có thể tạo cụm Kubernetes và namespace. Pipeline ứng dụng vẫn cần build image, kiểm thử image, đẩy image lên registry rồi triển khai phiên bản đã được phê duyệt. Nếu Terraform đồng thời quản lý một Kubernetes Deployment, nhóm vận hành phải thống nhất rõ công cụ nào là nguồn sự thật cho manifest và phiên bản image. Hai bộ điều khiển cùng sửa một đối tượng có thể tạo ra thay đổi qua lại hoặc drift liên tục.

### 2.2. Terraform không quản lý đầy đủ trạng thái chạy của ứng dụng

Một ứng dụng đang chạy có các trạng thái thay đổi liên tục: số request, hàng đợi, phiên người dùng, tiến trình, cache, kết nối, lỗi và mức sử dụng tài nguyên. Đây là trạng thái runtime. Terraform không liên tục giám sát và điều chỉnh các trạng thái này như một bộ điều khiển runtime.

Terraform có thể đặt một số cấu hình nền tảng, ví dụ số node tối thiểu, chính sách autoscaling hoặc cấu hình dịch vụ. Tuy nhiên, việc phản ứng với tải tức thời, kiểm tra readiness, điều phối traffic, xử lý retry, circuit breaker và tự phục hồi tiến trình thuộc trách nhiệm của orchestrator, nền tảng ứng dụng và hệ thống observability. Việc chạy lại plan/apply không phải cơ chế xử lý sự cố runtime.

### 2.3. Cấu hình runtime và bí mật cần vòng đời riêng

Terraform có thể tạo secret trong dịch vụ quản lý bí mật, tạo policy cho phép ứng dụng truy cập secret hoặc cấu hình tham chiếu tới secret. Đây là cách hữu ích để thiết lập hạ tầng và quyền truy cập ban đầu.

Tuy nhiên, cấu hình mà ứng dụng đọc khi khởi động, thay đổi cấu hình không cần triển khai lại, luân chuyển credential, cấp secret ngắn hạn và thu hồi secret đang được sử dụng thường cần cơ chế chuyên biệt như secret manager, hệ thống cấu hình runtime hoặc workload identity. Nếu đưa giá trị bí mật trực tiếp vào cấu hình Terraform, giá trị đó có thể xuất hiện trong state, log hoặc dữ liệu trung gian của pipeline.

Thuộc tính sensitive của Terraform giúp che một số giá trị trong đầu ra CLI và giao diện, nhưng không có nghĩa giá trị đó bị loại khỏi state. Vì vậy, cần bảo vệ backend state, giới hạn quyền đọc, mã hóa dữ liệu lưu trữ, quản lý phiên bản và tránh truyền bí mật qua những nơi không cần thiết. Khi có thể, hãy để dịch vụ quản lý bí mật sinh và lưu giá trị, còn Terraform chỉ cấu hình quyền hoặc tham chiếu cần thiết.

## 3. Những giới hạn khi quản lý cơ sở dữ liệu và dữ liệu nghiệp vụ

### 3.1. Tạo dịch vụ cơ sở dữ liệu khác với quản trị nội dung bên trong

Terraform phù hợp để tạo một dịch vụ cơ sở dữ liệu được quản lý và cấu hình các thuộc tính hạ tầng mà provider hỗ trợ, chẳng hạn:

- Loại engine, phiên bản và kích thước tài nguyên.
- Mạng, subnet, security group và quy tắc truy cập.
- Mã hóa lưu trữ, cấu hình backup hoặc cửa sổ bảo trì nếu API của nhà cung cấp hỗ trợ.
- Tham số máy chủ, giám sát và liên kết với secret manager.

Những việc đó giúp tạo môi trường cơ sở dữ liệu nhất quán giữa development, staging và production. Nhưng tạo một instance PostgreSQL không đồng nghĩa Terraform đã quản lý được toàn bộ hệ thống dữ liệu của ứng dụng.

Lược đồ bảng, migration, ràng buộc dữ liệu, chỉ mục phục vụ truy vấn, stored procedure, quyền ở cấp schema và tương thích giữa các phiên bản ứng dụng có vòng đời riêng. Một provider có thể hỗ trợ một số đối tượng trong cơ sở dữ liệu, nhưng phạm vi và cách xử lý phụ thuộc provider, phiên bản, API và yêu cầu của hệ quản trị. Với thay đổi lược đồ gắn với phiên bản ứng dụng, công cụ migration chuyên dụng thường phù hợp hơn vì hỗ trợ thứ tự migration, lịch sử đã chạy, kiểm tra và quy trình rollback hoặc sửa lỗi có chủ đích.

### 3.2. Dữ liệu nghiệp vụ không phải tài nguyên hạ tầng

Các bản ghi như đơn hàng, thanh toán, số dư, hồ sơ khách hàng và sự kiện giao dịch là dữ liệu có giá trị nghiệp vụ. Chúng được tạo và thay đổi thường xuyên bởi ứng dụng hoặc quy trình dữ liệu. Chúng không có vòng đời khai báo giống một subnet hay một instance máy chủ.

Terraform không phù hợp để nhập, sửa, xóa hoặc đồng bộ từng bản ghi nghiệp vụ. Những thao tác này cần hiểu quy tắc nghiệp vụ, tính hợp lệ, tính duy nhất, thứ tự giao dịch, tính nhất quán và quyền của người thực hiện. Một thay đổi cấu hình hạ tầng có thể được lập kế hoạch và áp dụng theo trạng thái mong muốn; một thay đổi dữ liệu nghiệp vụ thường cần kiểm tra theo từng bản ghi hoặc theo giao dịch, xử lý lỗi từng phần và lưu dấu vết kiểm toán.

Các công việc như nạp dữ liệu ban đầu, ETL/ELT, làm sạch dữ liệu, đối soát, phân loại, lưu trữ theo thời hạn, xóa theo yêu cầu và kiểm tra chất lượng dữ liệu nên được triển khai bằng ứng dụng, job dữ liệu hoặc công cụ chuyên trách. Terraform có thể tạo bucket, database, role, queue và quyền mà các quy trình đó cần, nhưng không nên được dùng làm bộ máy thực thi các quy tắc nghiệp vụ.

### 3.3. Data source không phải công cụ đồng bộ dữ liệu

Data source trong Terraform dùng để đọc thông tin từ hệ thống bên ngoài trong quá trình lập kế hoạch hoặc đánh giá cấu hình. Ví dụ, một data source có thể tra cứu thông tin của mạng, image hoặc một dịch vụ đã tồn tại để làm đầu vào cho resource khác.

Đọc được thông tin không có nghĩa Terraform chịu trách nhiệm đồng bộ hay bảo đảm tính đúng đắn của dữ liệu đó. Data source thường không tạo quyền sở hữu vòng đời đối với đối tượng được đọc. Nếu dữ liệu nguồn thay đổi, kết quả đọc có thể thay đổi theo lần plan tiếp theo; điều này không tương đương một pipeline dữ liệu có checkpoint, xử lý bản ghi lỗi, đảm bảo thứ tự hoặc kiểm tra chất lượng.

### 3.4. Thận trọng với SQL, provisioner và lệnh bên ngoài

Có thể gặp cấu hình dùng provisioner như local-exec hoặc remote-exec để chạy SQL, gọi script, cài phần mềm hay thực hiện một bước triển khai. Cách này có thể giải quyết một tình huống bootstrap hẹp, nhưng thường tạo ra nhiều vấn đề:

- Terraform khó biết chính xác một lệnh bên ngoài đã tạo ra trạng thái nào nếu lệnh chạy dở hoặc bị ngắt.
- Lệnh có thể không idempotent: chạy lại tạo bản ghi trùng, áp dụng migration nhiều lần hoặc gây tác động không mong muốn.
- Đầu ra và lỗi của lệnh không nhất thiết được mô hình hóa thành thuộc tính tài nguyên để Terraform lập kế hoạch chính xác.
- Credential có thể bị lộ trong biến môi trường, log, command line hoặc state.
- Việc phụ thuộc vào máy chạy pipeline làm giảm khả năng tái lập và gây khó khăn khi xử lý lỗi từng phần.

Với thay đổi lược đồ, hãy dùng công cụ migration và một bước pipeline có kiểm soát. Với dữ liệu nghiệp vụ, hãy dùng job hoặc ứng dụng có kiểm tra, ghi nhận kết quả và cơ chế phục hồi phù hợp. Chỉ dùng provisioner cho tác vụ khởi tạo nhỏ, có lý do rõ ràng, có thể lặp lại an toàn và không có cơ chế provider chuyên biệt tốt hơn.

## 4. Giới hạn do provider, state và mô hình thực thi

### 4.1. Terraform chỉ quản lý những gì provider mô hình hóa

Provider là lớp kết nối Terraform với API của nền tảng hoặc dịch vụ. Provider định nghĩa resource, data source, thuộc tính, quy tắc cập nhật và cách đọc trạng thái từ API. Nếu API chưa cung cấp một chức năng, provider chưa triển khai chức năng đó hoặc phiên bản đang dùng chưa hỗ trợ, Terraform có thể không quản lý được đối tượng theo cách mong muốn.

Ngay cả khi có resource tương ứng, hành vi vẫn phụ thuộc API đích. Một số thuộc tính có thể cập nhật tại chỗ; thuộc tính khác buộc thay thế tài nguyên. Một số API có độ trễ nhất quán, giới hạn tốc độ hoặc trả lỗi sau khi đã thực hiện một phần thay đổi. Vì vậy, cần đọc tài liệu provider và kiểm tra plan trên môi trường phù hợp trước khi áp dụng ở production.

### 4.2. State là bản ghi quản lý tài nguyên, không phải cơ sở dữ liệu nghiệp vụ

Terraform state liên kết địa chỉ resource trong cấu hình với định danh đối tượng thực tế và lưu các thuộc tính cần thiết để lập kế hoạch. State hỗ trợ Terraform biết tài nguyên nào do cấu hình quản lý, nhưng không phải kho dữ liệu giao dịch, nhật ký nghiệp vụ hoặc bản sao lưu đầy đủ của hệ thống.

State có thể chứa giá trị nhạy cảm do provider trả về hoặc do cấu hình cung cấp. Backend từ xa, mã hóa, phân quyền tối thiểu, versioning và state locking giúp bảo vệ và phối hợp thao tác. Khóa state ngăn nhiều lần ghi đồng thời vào cùng state trong những backend hỗ trợ locking; nó không khóa giao dịch của ứng dụng và không ngăn người dùng thay đổi dữ liệu trong cơ sở dữ liệu.

Không nên đưa danh sách bản ghi, nội dung khách hàng, số dư hoặc dữ liệu giao dịch vào Terraform output hay resource chỉ để lưu chúng trong state. Việc đó làm sai mục đích của state, mở rộng phạm vi dữ liệu nhạy cảm và khiến plan/apply trở nên khó dự đoán.

### 4.3. Plan/apply không phải giao dịch nguyên tử xuyên nhiều hệ thống

Terraform xây dựng đồ thị phụ thuộc để xác định thứ tự tạo, cập nhật và xóa tài nguyên. Đồ thị giúp sắp xếp các thao tác dựa trên tham chiếu giữa các resource; thuộc tính depends_on có thể bổ sung một quan hệ phụ thuộc khi cần.

Tuy nhiên, một lần apply có thể thực hiện nhiều lời gọi API độc lập. Nếu một thao tác thất bại sau khi các thao tác trước đã thành công, hệ thống có thể ở trạng thái đã thay đổi một phần. Terraform cập nhật state theo kết quả mà provider ghi nhận và lần chạy sau cần đọc lại, đánh giá plan mới. Quy trình này không cung cấp giao dịch ACID bao trùm nhiều dịch vụ, không bảo đảm rollback toàn bộ và không hiểu ý nghĩa nghiệp vụ của từng bước.

Do đó, không nên ghép một quy trình phát hành ứng dụng, migration dữ liệu và thay đổi hạ tầng thành một chuỗi lệnh Terraform duy nhất rồi giả định toàn bộ chuỗi có thể rollback như một giao dịch. Hãy chia quy trình thành các giai đoạn có điều kiện, kiểm tra và điểm khôi phục rõ ràng.

### 4.4. Drift detection không thay thế giám sát vận hành

Drift xảy ra khi trạng thái thực tế của tài nguyên khác với cấu hình hoặc state Terraform đang theo dõi, ví dụ người vận hành sửa security group trực tiếp trên console. Plan có thể phát hiện một số khác biệt khi refresh thông tin từ provider. Tuy nhiên, Terraform không tự phát hiện mọi vấn đề vận hành: lỗi request, dữ liệu sai, truy vấn chậm, hàng đợi tồn đọng hoặc ứng dụng trả lỗi có thể không làm thay đổi thuộc tính tài nguyên mà provider quản lý.

Hãy dùng Terraform plan định kỳ để kiểm tra drift của hạ tầng. Kết hợp với metrics, logs, traces, health checks, cảnh báo và kiểm tra dữ liệu để quan sát hoạt động của ứng dụng và nghiệp vụ. Mỗi loại trạng thái cần một cơ chế giám sát phù hợp.

## 5. Bảng quyết định: nên dùng Terraform ở đâu?

| Công việc | Mức độ phù hợp | Cách xử lý |
|---|---|---|
| Tạo mạng, máy ảo, load balancer và quyền truy cập | Phù hợp cao | Khai báo bằng resource và module; kiểm tra plan trước apply |
| Tạo dịch vụ cơ sở dữ liệu và cấu hình hạ tầng | Phù hợp cao | Dùng provider; quản lý backup, mã hóa và mạng theo khả năng dịch vụ |
| Tạo secret store, policy và danh tính workload | Phù hợp | Để secret manager quản lý giá trị và vòng đời bí mật |
| Khai báo một số đối tượng Kubernetes hoặc Helm | Phù hợp có điều kiện | Thống nhất một nguồn sự thật với pipeline triển khai; kiểm tra xung đột ownership |
| Build, test, đóng gói và phát hành ứng dụng | Không phải vai trò chính | Dùng CI/CD và hệ thống phát hành |
| Theo dõi sức khỏe, rollout runtime và xử lý sự cố | Không phù hợp | Dùng orchestrator, observability và quy trình vận hành |
| Migration lược đồ cơ sở dữ liệu | Thường không phù hợp | Dùng công cụ migration gắn với phiên bản ứng dụng |
| Nhập, sửa, xóa và đối soát bản ghi nghiệp vụ | Không phù hợp | Dùng ứng dụng hoặc pipeline dữ liệu có kiểm tra và audit |
| ETL/ELT, chất lượng và lưu giữ dữ liệu | Không phù hợp | Dùng nền tảng xử lý và quản trị dữ liệu |
| Sao lưu và khôi phục dữ liệu | Chỉ quản lý cấu hình nền tảng | Dùng dịch vụ backup và quy trình restore được kiểm thử |

“Phù hợp có điều kiện” nghĩa là provider có thể mô hình hóa đối tượng, nhưng nhóm phải xác định rõ công cụ nào sở hữu đối tượng và chịu trách nhiệm cho thay đổi tiếp theo. Nếu hai công cụ cùng quản lý một thuộc tính, thay đổi của công cụ này có thể bị công cụ kia ghi đè.

## 6. Ví dụ: triển khai một dịch vụ đơn hàng

Giả sử một hệ thống đơn hàng sử dụng API chạy trên Kubernetes và PostgreSQL được quản lý. Có thể chia công việc như sau:

1. **Terraform** tạo mạng, cụm Kubernetes, namespace, dịch vụ PostgreSQL, quy tắc truy cập, chính sách backup, secret store và quyền truy cập của workload.
2. **CI/CD ứng dụng** kiểm thử mã nguồn, build image, quét image, đẩy image lên registry và triển khai phiên bản API đã được phê duyệt.
3. **Công cụ migration** kiểm tra phiên bản schema hiện tại rồi áp dụng migration tương thích với phiên bản ứng dụng mới.
4. **Ứng dụng và pipeline dữ liệu** tạo, cập nhật, xác thực và đối soát đơn hàng theo quy tắc nghiệp vụ.
5. **Observability và vận hành dữ liệu** theo dõi độ trễ API, lỗi, dung lượng database, truy vấn chậm, backup và chất lượng dữ liệu.

Một cấu hình Terraform minh họa có thể quản lý lớp dịch vụ cơ sở dữ liệu như sau. Đây là ví dụ theo AWS provider, cần bổ sung các thuộc tính mạng, subnet group, phiên bản engine, chính sách và biến phù hợp với môi trường thực tế trước khi sử dụng:

~~~hcl
resource "aws_db_instance" "orders" {
  identifier                  = "orders-prod"
  engine                      = "postgres"
  instance_class              = "db.t4g.medium"
  allocated_storage           = 100
  storage_encrypted           = true
  manage_master_user_password = true
  username                    = "orders_admin"
}
~~~

Resource trên mô tả một dịch vụ cơ sở dữ liệu và một số cấu hình nền tảng. Nó không định nghĩa bảng orders, không chuyển dữ liệu đơn hàng, không xác minh một đơn hàng có hợp lệ hay không và không thay thế quy trình migration. Các bước đó cần công cụ và quyền truy cập được thiết kế riêng.

Nếu một lần apply cần thay đổi loại instance hoặc thuộc tính khiến database bị thay thế, người vận hành phải đọc kỹ plan. Với dữ liệu có giá trị, cần xác nhận chính sách backup, khả năng khôi phục, thời gian gián đoạn và kế hoạch chuyển đổi trước khi chấp thuận thay đổi. Không suy luận rằng Terraform sẽ tự bảo toàn mọi dữ liệu chỉ vì resource có tên hoặc identifier giống trước đó.

## 7. Cách thiết kế ranh giới an toàn trong quy trình CI/CD

Một quy trình thực tế có thể tổ chức thành các giai đoạn sau:

1. **Thay đổi hạ tầng:** chạy fmt và validate, tạo plan, lưu plan để review, kiểm tra quyền và tác động thay thế/xóa, sau đó apply theo phê duyệt.
2. **Chuẩn bị phát hành:** build và kiểm thử artifact; xác định phiên bản ứng dụng tương thích với hạ tầng và schema.
3. **Migration:** kiểm tra điều kiện trước khi chạy, xác nhận backup hoặc phương án phục hồi, áp dụng migration bằng công cụ chuyên dụng và lưu lịch sử thực thi.
4. **Triển khai ứng dụng:** phát hành theo chiến lược rollout, kiểm tra health/readiness và theo dõi lỗi sau triển khai.
5. **Xác minh dữ liệu và vận hành:** kiểm tra các chỉ số kỹ thuật, đối soát dữ liệu cần thiết và theo dõi cảnh báo.

Không phải hệ thống nào cũng cần đúng năm giai đoạn tách biệt, nhưng mỗi thay đổi cần có chủ sở hữu, điều kiện thực hiện và cách phục hồi phù hợp. Ví dụ, migration mở rộng schema có thể chạy trước khi phát hành ứng dụng mới để bảo đảm tương thích ngược; việc xóa cột cũ có thể phải chờ đến khi mọi phiên bản ứng dụng không còn sử dụng cột đó.

Trước khi đưa một đối tượng vào Terraform, hãy tự hỏi:

- Đối tượng này có phải tài nguyên nền tảng với vòng đời khai báo rõ ràng không?
- Provider có hỗ trợ đầy đủ thuộc tính và hành vi cần quản lý không?
- Thay đổi thuộc tính có thể gây thay thế, mất dữ liệu hoặc gián đoạn không?
- State có thể lưu bí mật hoặc dữ liệu nhạy cảm nào?
- Có công cụ chuyên trách phù hợp hơn cho vòng đời ứng dụng, schema hoặc dữ liệu không?
- Công cụ nào là nguồn sự thật duy nhất cho đối tượng và ai được phép thay đổi nó?

Nếu câu trả lời cho thấy đối tượng là bản ghi nghiệp vụ, trạng thái runtime hoặc một quy trình cần hiểu ngữ nghĩa dữ liệu, hãy giao trách nhiệm cho lớp ứng dụng hay nền tảng dữ liệu. Terraform vẫn có thể tạo hạ tầng và quyền mà các thành phần đó cần.

## 8. Kết luận

Terraform phát huy hiệu quả khi quản lý tài nguyên hạ tầng được provider mô hình hóa, với cấu hình khai báo, state, đồ thị phụ thuộc và quy trình plan/apply có kiểm soát. Khi phạm vi chuyển sang build và phát hành phần mềm, trạng thái runtime, migration schema hoặc dữ liệu nghiệp vụ, cần dùng công cụ chuyên trách có thể hiểu vòng đời và quy tắc của lớp đó.

Nhận diện đúng giới hạn giúp tránh đưa dữ liệu quan trọng vào state, tránh để nhiều công cụ cùng sở hữu một đối tượng và tránh xem một lần apply là giao dịch có thể rollback toàn bộ. Thiết kế tốt là dùng Terraform để cung cấp nền tảng ổn định, sau đó kết nối nền tảng ấy với pipeline ứng dụng, công cụ migration, hệ thống dữ liệu và cơ chế quan sát phù hợp.
