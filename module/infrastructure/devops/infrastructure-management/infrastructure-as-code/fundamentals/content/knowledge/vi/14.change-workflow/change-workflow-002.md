# Phân biệt kiểm tra cú pháp với đối chiếu hạ tầng thực tế

Một cấu hình Infrastructure as Code (IaC) có thể viết đúng cú pháp nhưng vẫn mô tả một thay đổi không phù hợp với hạ tầng đang chạy. Ngược lại, hạ tầng hiện tại có thể đang hoạt động bình thường nhưng mã IaC lại chứa lỗi khiến công cụ không thể phân tích hoặc tạo kế hoạch.

Đây là hai loại kiểm tra trả lời hai câu hỏi khác nhau:

- **Kiểm tra cú pháp và tính hợp lệ của cấu hình:** mã có được viết đúng cấu trúc, dùng đúng thuộc tính và thỏa các quy tắc tĩnh hay không?
- **Đối chiếu với hạ tầng thực tế:** tài nguyên hiện đang tồn tại như thế nào, khác gì với cấu hình mong muốn và công cụ dự kiến thay đổi những gì?

Trong quy trình thay đổi an toàn, cả hai đều cần thiết. Kiểm tra tĩnh giúp phát hiện lỗi trước khi truy cập hạ tầng; plan giúp hiểu tác động của cấu hình lên tài nguyên thực tế trước khi apply.

## 1. Hai câu hỏi khác nhau trong một quy trình IaC

Giả sử nhóm có cấu hình khai báo một máy chủ web, một subnet riêng và một quy tắc tường lửa chỉ cho phép HTTPS từ bộ cân bằng tải.

Kiểm tra cú pháp có thể xác nhận rằng:

- Các khối cấu hình được viết đúng định dạng.
- Tên resource, biến và thuộc tính được tham chiếu hợp lệ.
- Giá trị có kiểu dữ liệu phù hợp với schema của provider.
- Những trường bắt buộc đã được khai báo.
- Cấu hình có thể được phân tích và kiểm tra nội bộ.

Nhưng các kiểm tra này chưa trả lời được:

- Subnet được tham chiếu có thật trên cloud hay không?
- Nhóm bảo mật hiện có đang mở thêm cổng nào?
- Máy chủ đã bị người khác thay đổi kích thước hoặc image chưa?
- Một resource có bị xóa thủ công ngoài IaC không?
- Thay đổi cấu hình có buộc thay thế máy chủ đang chạy không?
- Một plan có xóa nhầm database hoặc volume chứa dữ liệu không?

Để trả lời những câu hỏi về tài nguyên thực tế, công cụ cần dùng provider để truy vấn nền tảng, kết hợp thông tin state và cấu hình mong muốn. Kết quả thường được thể hiện qua một kế hoạch thay đổi (plan).

## 2. Kiểm tra cú pháp và tính hợp lệ của cấu hình

Kiểm tra tĩnh là nhóm bước phân tích mã mà không thực hiện các thay đổi provisioning lên hạ tầng. Tùy công cụ, nhóm kiểm tra có thể gồm định dạng, phân tích cú pháp, kiểm tra schema, lint, kiểm tra chính sách và quét bảo mật.

### Định dạng mã

Định dạng giúp mã nhất quán và dễ review. Với Terraform, có thể chạy:

~~~bash
terraform fmt -check -recursive
~~~

Lệnh này kiểm tra các tệp Terraform có cần định dạng lại hay không. Nó không chứng minh cấu hình đúng về mặt nghiệp vụ, provider có thể thực hiện thay đổi hay hạ tầng thực tế đang ở trạng thái mong muốn.

Nếu muốn tự định dạng trong quá trình phát triển, có thể chạy:

~~~bash
terraform fmt -recursive
~~~

Trong CI, chế độ kiểm tra thường phù hợp hơn vì pipeline có thể báo lỗi khi người gửi thay đổi chưa định dạng mã.

### Khởi tạo môi trường làm việc

Terraform cần khởi tạo thư mục làm việc để tải provider và module cần thiết trước khi thực hiện một số bước kiểm tra. Với một bước kiểm tra cấu hình không cần truy cập backend từ xa, pipeline có thể dùng:

~~~bash
terraform init -backend=false
~~~

Tùy dự án, việc khởi tạo vẫn cần truy cập registry hoặc kho module để tải dependency. Vì vậy, đây không phải bước hoàn toàn không phụ thuộc mạng. Khóa phiên bản provider và module giúp quá trình khởi tạo nhất quán hơn.

### Kiểm tra cấu hình

Sau khi khởi tạo, chạy:

~~~bash
terraform validate
~~~

Lệnh validate kiểm tra cấu hình Terraform về cú pháp, cấu trúc và tính nhất quán nội bộ dựa trên schema của provider và module đã khởi tạo. Nó có thể phát hiện tham chiếu không hợp lệ, thuộc tính không tồn tại hoặc kiểu dữ liệu không phù hợp.

Validate không truy vấn toàn bộ hạ tầng đang chạy để xác định drift. Nó cũng không chứng minh một ID subnet, AMI hoặc database endpoint đang tồn tại và có thể truy cập trên tài khoản cloud đích.

### Lint và kiểm tra chính sách

Các công cụ lint và policy có thể kiểm tra những quy tắc rộng hơn cú pháp, chẳng hạn:

- Tên resource và quy ước tag.
- Cấu hình mã hóa lưu trữ.
- Quy tắc mạng không được mở cổng quản trị ra Internet.
- Database production phải bật backup.
- Resource phải có owner và environment tag.
- Không được sử dụng image hoặc module không nằm trong danh sách cho phép.

Các kiểm tra này thường phân tích mã và giá trị cấu hình. Chúng có thể phát hiện một cấu hình nguy hiểm trước khi gọi API cloud, nhưng không tự xác nhận rằng nền tảng thực tế đang tuân thủ chính sách đó. Muốn biết tài nguyên đang chạy có bị sửa thủ công hay không, cần một bước quan sát hoặc kiểm tra trạng thái thực tế.

## 3. Đối chiếu hạ tầng thực tế là gì?

Đối chiếu hạ tầng thực tế là quá trình so sánh cấu hình mong muốn với thông tin về resource mà công cụ IaC đang quản lý và quan sát được từ nền tảng đích.

Có ba loại thông tin cần phân biệt:

| Thành phần | Vai trò |
|---|---|
| Cấu hình mong muốn | Mô tả resource và thuộc tính mà nhóm yêu cầu |
| State của IaC | Theo dõi resource, định danh và thuộc tính mà công cụ ghi nhận |
| Hạ tầng thực tế | Tài nguyên và thuộc tính hiện tồn tại trên cloud hoặc nền tảng đích |

State không phải bản sao tức thời và đầy đủ của hạ tầng. Một người vận hành có thể sửa resource trực tiếp trên cloud mà không cập nhật state. Vì vậy, công cụ cần dùng provider để đọc thông tin thực tế trong phạm vi hỗ trợ trước khi tính toán thay đổi.

Ví dụ:

- Mã IaC khai báo một security group chỉ nhận HTTPS từ load balancer.
- State ghi nhận security group có ID cụ thể.
- Một người vận hành đã thêm rule cho phép SSH từ mọi địa chỉ IP trực tiếp trên cloud.

Nếu chỉ kiểm tra cú pháp, mã vẫn hợp lệ. Khi công cụ truy vấn hạ tầng thực tế và lập plan, nó có thể phát hiện rule đang tồn tại nhưng không được khai báo trong cấu hình. Plan có thể đề xuất xóa rule đó để đưa resource về cấu hình mong muốn.

## 4. Plan kết nối cấu hình với hạ tầng thực tế như thế nào?

Trong Terraform, plan là bước tính toán những thay đổi cần thiết để đưa resource được quản lý tiến gần cấu hình mong muốn.

Một lần plan thông thường gồm các hoạt động khái quát:

1. Đọc cấu hình và các giá trị đầu vào.
2. Đọc state hiện có.
3. Dùng provider truy vấn thông tin resource trên nền tảng.
4. So sánh thông tin quan sát được với cấu hình mong muốn.
5. Xác định hành động tạo, cập nhật, thay thế hoặc xóa.
6. Hiển thị kế hoạch để người vận hành review.

~~~mermaid
flowchart TD
    A["Mã IaC và đầu vào"] --> D["Công cụ IaC"]
    B["State hiện có"] --> D
    C["Hạ tầng thực tế qua provider/API"] --> D
    D --> E["So sánh và tính toán"]
    E --> F["Plan: create / update / replace / destroy"]
    F --> G["Review tác động"]
    G --> H["Apply sau khi được chấp thuận"]
~~~

Plan giúp trả lời những câu hỏi mang tính vận hành:

- Resource nào cần tạo mới?
- Thuộc tính nào có thể cập nhật tại chỗ?
- Resource nào buộc phải thay thế?
- Có resource nào sẽ bị xóa?
- Một thay đổi có kéo theo các resource phụ thuộc không?
- Có drift do thao tác ngoài IaC không?
- Hành động nào có thể ảnh hưởng dữ liệu hoặc gây gián đoạn?

Plan thông thường không thực hiện các thay đổi provisioning được đề xuất. Tuy nhiên, nó có thể truy vấn provider và data source để lấy thông tin. Việc truy vấn này cần quyền đọc và kết nối tới nền tảng.

## 5. Phân biệt validate, plan và apply

Ba bước này có mục đích khác nhau:

| Bước | Mục tiêu | Có truy vấn hạ tầng thực tế? | Có thay đổi resource? |
|---|---|---|---|
| fmt | Kiểm tra hoặc chuẩn hóa định dạng | Không | Không |
| validate | Kiểm tra cấu trúc và tính hợp lệ nội bộ | Không thực hiện đối chiếu resource thực tế | Không |
| plan | Tính toán thay đổi dựa trên cấu hình, state và thông tin provider quan sát được | Có, trong phạm vi refresh và data source | Không thực hiện các thay đổi provisioning được đề xuất |
| apply | Thực hiện kế hoạch đã tính toán | Có thể tiếp tục đọc/kiểm tra qua provider | Có |

Một cấu hình vượt qua fmt và validate vẫn có thể tạo plan nguy hiểm. Ví dụ, thuộc tính image hợp lệ về schema nhưng đổi image có thể buộc thay thế máy chủ production. Một ID resource có đúng kiểu chuỗi nhưng không tồn tại trên cloud cũng có thể khiến plan hoặc apply thất bại khi provider truy vấn.

Ngược lại, plan có thể phát hiện drift nhưng không thể sửa lỗi cú pháp. Nếu cấu hình không parse được, công cụ không thể tạo một kế hoạch đáng tin cậy từ cấu hình đó.

## 6. Phân biệt lỗi cấu hình với lỗi khi truy cập nền tảng

Một pipeline IaC có thể thất bại ở nhiều giai đoạn. Phân loại đúng lỗi giúp nhóm biết cần sửa mã, quyền, kết nối hay trạng thái tài nguyên.

| Nhóm lỗi | Ví dụ | Nơi thường phát hiện |
|---|---|---|
| Định dạng | Tệp chưa được format theo quy ước | fmt check |
| Cú pháp | Thiếu dấu ngoặc, sai cấu trúc khối | Parser / validate |
| Schema và kiểu dữ liệu | Thuộc tính không tồn tại, truyền sai kiểu | validate |
| Dependency | Tham chiếu module hoặc output không hợp lệ | init / validate |
| Xác thực | Credential hết hạn hoặc thiếu quyền đọc resource | plan |
| Kết nối | Runner không truy cập được API cloud | plan |
| Resource không tồn tại | ID được tham chiếu đã bị xóa | plan hoặc apply |
| Drift | Thuộc tính thực tế khác cấu hình mong muốn | plan / drift check |
| Thay thế ngoài dự kiến | Đổi thuộc tính buộc resource phải tạo lại | plan |
| Lỗi thực thi | API từ chối thao tác hoặc quota bị vượt | apply |
| Sẵn sàng dịch vụ | Resource tạo xong nhưng ứng dụng chưa hoạt động | Kiểm tra sau apply |

Không nên gộp mọi lỗi plan thành lỗi cú pháp. Plan cần thông tin thực tế và quyền truy cập, nên một lỗi xác thực cloud có thể xảy ra dù mã hoàn toàn hợp lệ.

## 7. Ví dụ: cú pháp hợp lệ nhưng hạ tầng có drift

Giả sử mã Terraform khai báo một security group:

~~~hcl
resource "aws_security_group" "web" {
  name        = "web-ingress"
  description = "HTTPS from load balancer"
  vpc_id      = var.vpc_id

  ingress {
    description     = "HTTPS from load balancer"
    from_port       = 443
    to_port         = 443
    protocol        = "tcp"
    security_groups = [var.load_balancer_security_group_id]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}
~~~

Cấu hình có thể vượt qua fmt và validate nếu biến và provider schema hợp lệ.

Sau đó, người vận hành thêm một rule SSH từ Internet trực tiếp trên cloud. Mã nguồn không đổi, nhưng actual state đã khác desired state.

Khi chạy plan, provider đọc security group hiện tại và công cụ có thể đề xuất loại bỏ rule SSH ngoài cấu hình. Người review cần xác minh:

- Rule được thêm do thao tác nhầm hay là biện pháp ứng phó sự cố?
- Có đường truy cập quản trị thay thế an toàn không?
- Việc xóa rule có làm gián đoạn phiên quản trị đang hoạt động không?
- Mã IaC có cần được cập nhật để phản ánh một quyết định mới không?

Plan cho biết hành động dự kiến. Người vận hành vẫn cần hiểu ngữ cảnh trước khi apply.

## 8. Ví dụ: mã hợp lệ nhưng plan phát hiện thay thế resource

Giả sử máy chủ production đang dùng image phiên bản v1. Nhóm thay đổi biến đầu vào sang image v2:

~~~hcl
variable "web_image_id" {
  type = string
}

resource "aws_instance" "web" {
  ami           = var.web_image_id
  instance_type = "t3.small"
}
~~~

Mã vẫn đúng cú pháp và kiểu dữ liệu. Nhưng provider có thể yêu cầu thay thế instance khi AMI thay đổi. Plan sẽ thể hiện hành động replace.

Trước khi apply, cần đánh giá:

- Máy chủ có lưu dữ liệu cục bộ không?
- Có đủ quota để tạo máy mới trước khi xóa máy cũ không?
- Địa chỉ IP hoặc ID có được hệ thống khác tham chiếu trực tiếp không?
- Load balancer có thể chuyển lưu lượng sang máy mới không?
- Có health check và phương án quay lui không?

Ví dụ cho thấy kiểm tra tĩnh không thể thay thế việc đọc plan. Plan cung cấp thông tin về hành vi vòng đời mà schema và cú pháp đơn thuần không thể hiện đầy đủ.

## 9. Drift detection và chế độ refresh-only

Drift detection là việc phát hiện những khác biệt giữa cấu hình được chấp nhận và tài nguyên thực tế. Trong Terraform, một lần plan thông thường có thể làm mới thông tin resource qua provider rồi đề xuất thay đổi để đưa hạ tầng về cấu hình khai báo.

Trong một số tình huống, nhóm muốn cập nhật state để phản ánh thay đổi đã xảy ra ngoài Terraform mà không thay đổi hạ tầng. Có thể dùng chế độ refresh-only:

~~~bash
terraform plan -refresh-only
~~~

Chế độ này lập kế hoạch cập nhật state và output theo thông tin quan sát được từ resource hiện tại. Nếu muốn ghi nhận kết quả vào state, cần review và thực hiện apply cho plan refresh-only tương ứng.

Refresh-only không tự đưa hạ tầng trở về cấu hình trong mã. Nó ghi nhận trạng thái thực tế vào state. Nếu mã vẫn khai báo giá trị cũ, một plan thông thường tiếp theo có thể tiếp tục đề xuất thay đổi để đưa hạ tầng về cấu hình đó.

Trước khi chấp nhận drift vào state, cần xác định thay đổi ngoài mã có được phê duyệt hay không. Nếu đó là thay đổi có chủ đích, nhóm nên cập nhật mã để cấu hình mong muốn và hạ tầng cùng phản ánh quyết định mới. Nếu đó là thay đổi không mong muốn, nhóm có thể review plan bình thường để khôi phục cấu hình đã thống nhất.

## 10. Giới hạn của plan khi đối chiếu hạ tầng

Plan là dự đoán dựa trên cấu hình, state, thông tin provider đọc được và dữ liệu có thể truy vấn tại thời điểm chạy. Nó không phải bản cam kết rằng hạ tầng sẽ giữ nguyên đến lúc apply.

Một số giới hạn cần hiểu:

**Thông tin có thể thay đổi sau plan.** Người vận hành hoặc pipeline khác có thể sửa resource sau khi plan được tạo. Khi đó, plan đã lưu có thể không còn phù hợp với state hoặc actual state mới.

**Quyền đọc có thể không đầy đủ.** Nếu credential không có quyền mô tả một số resource hoặc thuộc tính, công cụ có thể không quan sát được đầy đủ trạng thái thực tế hoặc báo lỗi khi truy vấn.

**API có thể có độ trễ nhất quán.** Sau khi một thay đổi xảy ra, một số API có thể chưa phản ánh ngay kết quả mới. Plan chạy quá sớm có thể đọc dữ liệu chưa đồng bộ.

**Một số giá trị chỉ biết khi apply.** Data source hoặc thuộc tính phụ thuộc vào resource vừa tạo có thể mang giá trị chưa xác định khi lập plan. Plan có thể hiển thị giá trị unknown cho tới khi thực thi.

**Plan không kiểm tra toàn bộ hành vi ứng dụng.** Resource có thể tồn tại đúng cấu hình nhưng database không nhận kết nối, DNS chưa phân giải hoặc ứng dụng không vượt health check. Cần kiểm thử runtime sau apply.

**Provider và API có hành vi riêng.** Việc một thuộc tính có thể cập nhật tại chỗ hay buộc thay thế phụ thuộc loại resource, provider và nền tảng. Cần đọc plan cụ thể thay vì suy luận chỉ từ tên thuộc tính.

## 11. Quy trình kiểm tra trong CI/CD

Một pipeline an toàn nên chia kiểm tra thành các giai đoạn phù hợp với quyền hạn và rủi ro.

~~~mermaid
flowchart TD
    A["Pull request / thay đổi mã"] --> B["Format check"]
    B --> C["Init dependency"]
    C --> D["Validate, lint, policy, security checks"]
    D --> E{"Static checks pass?"}
    E -- "Không" --> F["Trả lỗi để sửa mã"]
    E -- "Có" --> G["Plan với quyền đọc nền tảng"]
    G --> H{"Plan và drift review"}
    H -- "Cần sửa" --> A
    H -- "Chấp thuận" --> I["Approval theo môi trường"]
    I --> J["Apply bằng danh tính có quyền thay đổi"]
    J --> K["Runtime checks và observability"]
~~~

Một trình tự thực tế:

1. **Pull request:** kiểm tra diff mã và người review.
2. **Format:** chạy fmt check để giữ mã nhất quán.
3. **Init:** khởi tạo provider và module theo phiên bản đã khóa.
4. **Validate:** kiểm tra cấu trúc và schema.
5. **Lint/policy/security:** phát hiện quy tắc đặt tên, cấu hình nguy hiểm và vi phạm chính sách.
6. **Plan:** dùng credential có quyền đọc để quan sát hạ tầng và tính toán thay đổi.
7. **Review:** kiểm tra create, update, replace, destroy, drift và các tác động dữ liệu.
8. **Approval:** yêu cầu phê duyệt theo mức độ rủi ro và môi trường.
9. **Apply:** dùng danh tính có quyền thay đổi, áp dụng kế hoạch đã được chấp thuận.
10. **Verify:** kiểm tra trạng thái resource, kết nối, health check và chỉ số vận hành.

Có thể tách credential đọc và credential ghi để giới hạn quyền. Một pipeline cho pull request từ nhánh chưa tin cậy không nên tự động nhận credential có quyền thay đổi hạ tầng production.

### Lưu và sử dụng saved plan

Terraform có thể lưu kế hoạch ra file:

~~~bash
terraform plan -out=tfplan
terraform apply tfplan
~~~

Cách này giúp apply đúng kế hoạch đã được review. Tuy nhiên, file plan có thể chứa dữ liệu nhạy cảm hoặc giá trị cấu hình nội bộ. Cần lưu nó như artifact nhạy cảm: giới hạn quyền truy cập, thời gian lưu và cách tải xuống.

Nếu mã, state, đầu vào hoặc hạ tầng thay đổi khiến plan không còn phù hợp, cần tạo plan mới và review lại. Không nên áp dụng một plan cũ chỉ vì nó từng được phê duyệt.

## 12. Quyền hạn cần thiết cho từng bước

Các bước tĩnh thường không cần quyền truy cập cloud. Plan cần credential để đọc state backend, truy vấn resource và data source. Apply cần thêm quyền tạo, cập nhật hoặc xóa tài nguyên.

| Giai đoạn | Quyền thường cần | Mục tiêu bảo mật |
|---|---|---|
| Format | Quyền đọc mã | Kiểm tra định dạng |
| Validate | Đọc mã và dependency cần tải | Kiểm tra cấu hình |
| Lint/policy | Đọc mã và policy | Phát hiện vi phạm |
| Plan | Đọc state và đọc resource/API cần thiết | Quan sát và dự đoán thay đổi |
| Apply | Quyền thay đổi resource và cập nhật state | Thực hiện thay đổi đã duyệt |
| Runtime verification | Quyền đọc endpoint, health và metrics | Xác nhận dịch vụ hoạt động |

Không nên cấp quyền ghi rộng cho mọi bước chỉ vì pipeline cần chạy plan. Dùng danh tính workload hoặc credential ngắn hạn, giới hạn theo môi trường và phạm vi resource giúp giảm rủi ro nếu một bước kiểm tra hoặc mã pipeline bị khai thác.

## 13. Đọc kết quả plan và quyết định có nên apply

Khi review plan, không chỉ kiểm tra số lượng resource sẽ thay đổi. Cần xem bản chất hành động và phạm vi ảnh hưởng.

- **Create:** có tạo đúng tài nguyên và đúng môi trường không?
- **Update in-place:** có gây restart, thay đổi kết nối hoặc gián đoạn không?
- **Replace:** thuộc tính nào buộc thay thế? Có dữ liệu hoặc dependency bị ảnh hưởng không?
- **Destroy:** resource có chứa dữ liệu, đang phục vụ traffic hoặc được hệ thống khác sử dụng không?
- **Drift:** thay đổi ngoài mã có được phê duyệt không?
- **Unknown values:** giá trị nào chỉ xác định được trong quá trình apply?
- **Dependency:** thứ tự thao tác có phù hợp không?
- **Policy:** thay đổi có làm mở rộng quyền hoặc bề mặt tấn công không?

Một plan không có lỗi kỹ thuật vẫn có thể không phù hợp với mục tiêu vận hành. Quyết định apply cần dựa trên nội dung thay đổi, chính sách và ngữ cảnh hệ thống.

## 14. Những hiểu lầm thường gặp

**“Validate thành công nghĩa là triển khai sẽ thành công.”** Validate kiểm tra cấu hình nội bộ. API cloud, quyền truy cập, quota và trạng thái resource chỉ được kiểm tra ở những bước có truy vấn hoặc thực thi tương ứng.

**“Plan chỉ kiểm tra cú pháp nâng cao.”** Plan còn đọc state và truy vấn provider để đối chiếu tài nguyên thực tế, sau đó tính toán hành động dự kiến.

**“Plan không có thay đổi nghĩa là ứng dụng khỏe mạnh.”** Plan không thay thế health check, kiểm thử kết nối hoặc kiểm tra nghiệp vụ.

**“Drift luôn là lỗi.”** Drift là khác biệt cần được đánh giá. Có thể đó là thay đổi khẩn cấp hoặc quyết định vận hành hợp lệ chưa được cập nhật vào mã.

**“Refresh-only sửa drift.”** Refresh-only cập nhật state theo actual state; nó không tự sửa tài nguyên trên cloud để khớp mã.

**“Plan đã review có thể dùng mãi.”** State, input và hạ tầng có thể thay đổi sau khi plan được tạo. Plan cần còn phù hợp với trạng thái tại thời điểm apply.

**“Mọi pipeline đều cần quyền ghi cloud.”** Format, validate và nhiều kiểm tra tĩnh có thể chạy mà không cần credential có quyền thay đổi tài nguyên.

## 15. Câu hỏi tự kiểm tra

Khi xem một pipeline hoặc một thay đổi IaC, hãy thử trả lời:

- Format check và validate kiểm tra những gì?
- Vì sao validate không thể phát hiện mọi drift trên cloud?
- Plan sử dụng cấu hình, state và thông tin provider như thế nào?
- Những quyền nào cần thiết để chạy plan?
- Resource nào có thể bị create, update, replace hoặc destroy?
- Drift nào là thay đổi ngoài ý muốn và drift nào đã được phê duyệt?
- Refresh-only thay đổi state hay thay đổi hạ tầng?
- Plan có thể trở nên cũ trong những trường hợp nào?
- Vì sao cần review saved plan trước khi apply?
- Những kiểm tra runtime nào cần chạy sau khi apply?
- Có thể tách quyền đọc và quyền ghi giữa các giai đoạn CI/CD ra sao?

Kiểm tra cú pháp xác nhận cấu hình có thể được phân tích và kiểm tra theo schema; đối chiếu hạ tầng thực tế cho biết công cụ dự kiến làm gì với các resource đang tồn tại. Kết hợp kiểm tra tĩnh, plan, review, apply và xác minh runtime giúp nhóm phát hiện lỗi sớm, hiểu tác động trước khi thay đổi và duy trì hạ tầng nhất quán theo cấu hình đã được chấp nhận.

