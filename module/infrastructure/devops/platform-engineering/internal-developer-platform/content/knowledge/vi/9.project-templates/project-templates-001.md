# Thiết kế template tạo kho mã, cấu trúc ứng dụng và cấu hình ban đầu

Trong `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, nền tảng được thiết kế như một sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Template dự án là điểm khởi đầu của trải nghiệm đó: từ một lựa chọn và một bộ thông tin đầu vào, nền tảng tạo ra kho mã có cấu trúc, cấu hình và hướng dẫn đủ để nhóm phát triển bắt đầu làm việc.

Một template tốt không chỉ sao chép vài thư mục mẫu. Nó đóng gói những quyết định ban đầu mà tổ chức muốn chuẩn hóa, chẳng hạn cách đặt tên dịch vụ, cách chạy kiểm thử, cách xây dựng image, cách khai báo chủ sở hữu và cách kết nối với quy trình triển khai. Nhờ vậy, nhóm phát triển không phải tự tìm lại các quy ước ở mỗi dự án, còn đội nền tảng có thể duy trì một điểm khởi đầu nhất quán và có kiểm soát.

## 1. Template giải quyết vấn đề nào?

Khi tạo một dịch vụ mới, lập trình viên thường phải thực hiện nhiều việc lặp lại: tạo repository, chọn cấu trúc thư mục, thêm cấu hình ngôn ngữ, thiết lập kiểm thử, tạo pipeline, khai báo thông tin dịch vụ, bổ sung tài liệu vận hành và kết nối với hệ thống triển khai. Nếu mỗi nhóm tự làm theo cách riêng, các dự án dễ khác nhau ở những điểm không tạo ra giá trị sản phẩm. Một dự án có thể thiếu kiểm thử tự động, dự án khác không khai báo người phụ trách, dự án khác nữa dùng cấu hình triển khai đã lỗi thời.

Template giúp giảm công việc khởi tạo và đưa các tiêu chuẩn cần thiết vào dự án ngay từ đầu. Giá trị của nó thể hiện ở một số kết quả cụ thể:

- **Khởi tạo nhanh hơn:** lập trình viên cung cấp thông tin cần thiết và nhận được repository có thể tiếp tục phát triển.
- **Cấu trúc dễ nhận biết:** các dự án cùng loại có cách tổ chức mã nguồn, tài liệu, kiểm thử và cấu hình tương tự nhau.
- **Tiêu chuẩn có sẵn:** pipeline, kiểm tra chất lượng, khai báo chủ sở hữu và cấu hình bảo mật được đưa vào từ lúc tạo dự án.
- **Dễ hỗ trợ và vận hành:** đội nền tảng có thể hướng dẫn, chẩn đoán và cải tiến dựa trên một tập cấu trúc quen thuộc.
- **Có thể đo lường:** nền tảng biết template nào được sử dụng, thời gian khởi tạo và các bước nào thường thất bại.

Template nên tập trung vào một loại nhu cầu có ý nghĩa. Ví dụ, template cho dịch vụ HTTP, ứng dụng web và thư viện dùng chung có thể có cấu trúc khác nhau. Không nên gom mọi trường hợp vào một template khổng lồ với hàng chục nhánh điều kiện khó hiểu. Nếu hai nhóm dự án có vòng đời, cấu hình hoặc cách vận hành khác biệt đáng kể, hai template rõ ràng thường dễ duy trì hơn một template đa năng.

## 2. Phân biệt template với các thành phần khác của Internal Developer Platform

Các thành phần của nền tảng có liên hệ với nhau nhưng giải quyết những câu hỏi khác nhau:

| Thành phần | Câu hỏi mà thành phần trả lời | Vai trò |
|---|---|---|
| Service catalog | Tổ chức đang có những dịch vụ nào? | Giúp tìm kiếm dịch vụ, chủ sở hữu, quan hệ và trạng thái của chúng. |
| Project template | Tôi bắt đầu một dự án mới như thế nào? | Tạo repository, cấu trúc ứng dụng và cấu hình ban đầu. |
| Golden path | Tôi nên phát triển và đưa dịch vụ vào vận hành theo lộ trình nào? | Kết nối các bước phát triển, kiểm tra, cấp tài nguyên và triển khai đã được chuẩn hóa. |
| Thành phần dùng chung | Tôi có thể tái sử dụng năng lực nào? | Cung cấp thư viện, module, workflow hoặc dịch vụ nền tảng có thể dùng lại. |

Template thường tạo ra những thông tin cần thiết để đăng ký dịch vụ vào catalog và đặt nền móng cho golden path. Tuy nhiên, việc tạo repository chưa đồng nghĩa dịch vụ đã được cấp đầy đủ tài nguyên hoặc sẵn sàng chạy production. Các bước tiếp theo cần tuân theo quyền hạn, chính sách và trạng thái thực tế của nền tảng.

## 3. Mô hình của một template có thể bảo trì

Một template nên có hợp đồng đầu vào, bộ tệp khung, quy tắc kết xuất, các hành động sau khi tạo và tài liệu hướng dẫn. Những phần này cần được quản lý cùng phiên bản để người phát triển và đội nền tảng hiểu rõ template sẽ tạo ra điều gì.

| Thành phần | Nội dung cần xác định | Câu hỏi kiểm tra |
|---|---|---|
| Metadata | ID, tên hiển thị, mô tả, loại dự án, phiên bản, nhóm duy trì | Người dùng có hiểu template phù hợp với trường hợp nào không? |
| Input contract | Trường đầu vào, kiểu dữ liệu, giá trị mặc định, ràng buộc và mô tả | Nền tảng có thể kiểm tra dữ liệu trước khi tạo repository không? |
| Skeleton | Tệp và thư mục mẫu sẽ được sao chép hoặc kết xuất | Dự án mới có đủ những thành phần tối thiểu để bắt đầu không? |
| Rendering rules | Biến thay thế, tệp có điều kiện và quy tắc đặt tên | Kết quả có nhất quán và không làm hỏng cú pháp tệp không? |
| Post-generation actions | Tạo repository, thiết lập quyền, đăng ký catalog hoặc chạy kiểm tra | Hành động có được giới hạn quyền và có thể theo dõi không? |
| Documentation | Mục đích, đầu vào, kết quả, cách chạy và cách nhận hỗ trợ | Người dùng có thể tự hoàn thành mà không cần hỏi người tạo template không? |
| Lifecycle | Chủ sở hữu, phiên bản, trạng thái hỗ trợ và chính sách ngừng dùng | Ai chịu trách nhiệm cập nhật khi tiêu chuẩn thay đổi? |

Skeleton nên chứa những gì cần có ở mọi dự án thuộc loại đó. Quy tắc kết xuất chỉ nên xử lý những biến thể có lý do rõ ràng, chẳng hạn chọn runtime hoặc bật một tích hợp tùy chọn. Nếu logic điều kiện quá phức tạp, hãy tách thành template riêng hoặc đưa phần dùng chung thành thành phần tái sử dụng.

## 4. Thiết kế hợp đồng đầu vào

Đầu vào là giao diện giữa lập trình viên và template. Mỗi trường cần có tên dễ hiểu, kiểu dữ liệu, mô tả, tính bắt buộc, giá trị mặc định và quy tắc xác thực. Chỉ yêu cầu thông tin thật sự cần để tạo dự án hoặc áp dụng chính sách.

Một bộ đầu vào điển hình có thể gồm:

| Trường | Ví dụ | Cách sử dụng và xác thực |
|---|---|---|
| Tên dịch vụ | `invoice-api` | Dùng để đặt tên repository và định danh dịch vụ; kiểm tra định dạng, độ dài và tên đã được sử dụng. |
| Nhóm sở hữu | `team-finance` | Phải trỏ tới nhóm hợp lệ trong hệ thống danh tính hoặc danh mục nhóm. |
| Runtime | `node`, `java` hoặc `go` | Chỉ chấp nhận runtime mà nền tảng đang hỗ trợ cho template này. |
| Cổng ứng dụng | `8080` | Là số nguyên trong phạm vi cho phép; phải được dùng nhất quán trong cấu hình ứng dụng và triển khai. |
| Phân loại dữ liệu | `internal` | Dùng để chọn hoặc kiểm tra chính sách phù hợp; không để người dùng tự khai báo nhằm bỏ qua chính sách bắt buộc. |
| Mô tả ngắn | `API xử lý hóa đơn` | Dùng trong README và metadata dịch vụ; giới hạn độ dài và xử lý ký tự an toàn. |

Không yêu cầu người dùng nhập mật khẩu, token truy cập hoặc khóa riêng để ghi trực tiếp vào tệp được sinh. Template nên tạo tham chiếu tới secret hoặc hướng dẫn quy trình cấp secret qua hệ thống quản lý chuyên dụng. Giá trị mặc định cũng cần được xem xét như một quyết định có ảnh hưởng đến bảo mật và chi phí; không dùng mặc định rộng quyền chỉ để giảm số bước nhập liệu.

Xác thực cần diễn ra ở phía dịch vụ nền tảng, kể cả khi giao diện đã kiểm tra dữ liệu. Có thể chia thành ba lớp:

1. **Kiểm tra cú pháp:** kiểu dữ liệu, độ dài, biểu thức định dạng, giá trị trong danh sách cho phép và giới hạn số học.
2. **Kiểm tra tham chiếu:** nhóm sở hữu có tồn tại không, người yêu cầu có quyền tạo repository trong không gian đó không, runtime có đang được hỗ trợ không.
3. **Kiểm tra chính sách:** phân loại dữ liệu, mức độ phơi lộ mạng, vùng triển khai và các yêu cầu kiểm soát có phù hợp với lựa chọn hay không.

Thông báo lỗi nên chỉ rõ trường nào không hợp lệ, vì sao và cách sửa. Không nên chỉ trả về một thông báo chung như “không thể tạo dự án”, vì người dùng sẽ khó tự khắc phục và đội nền tảng khó xác định điểm gây lỗi.

Ví dụ dưới đây mô tả một hợp đồng đầu vào ở dạng YAML minh họa. Đây không phải cú pháp bắt buộc của một bộ máy template cụ thể; khi triển khai, cần ánh xạ nó sang định dạng mà công cụ của nền tảng hỗ trợ.

```yaml
template:
  id: backend-service
  version: 1.2.0
  inputs:
    service_name:
      type: string
      required: true
      pattern: "^[a-z][a-z0-9-]{2,39}$"
      description: Ten dinh danh cua dich vu
    owner:
      type: string
      required: true
      source: organization-teams
    runtime:
      type: enum
      required: true
      values: [node, java, go]
    port:
      type: integer
      required: true
      default: 8080
      minimum: 1
      maximum: 65535
```

Ví dụ này cho thấy template khai báo rõ lựa chọn được hỗ trợ và ràng buộc của chúng. Trong một triển khai thực tế, danh sách nhóm sở hữu nên được lấy từ nguồn danh tính đáng tin cậy thay vì cho phép nhập một chuỗi tùy ý.

## 5. Tổ chức cấu trúc repository được sinh

Một cấu trúc tốt giúp lập trình viên biết mã nguồn nằm ở đâu, cách chạy kiểm thử và nơi tìm cấu hình vận hành. Cấu trúc phải phù hợp với hệ sinh thái của runtime, đồng thời giữ những điểm chung mà đội nền tảng cần để hỗ trợ dự án.

Ví dụ cấu trúc ban đầu cho một dịch vụ API:

```text
invoice-api/
├── README.md
├── service.yaml
├── src/
│   └── ...
├── tests/
│   └── ...
├── docs/
│   └── operations.md
├── deploy/
│   ├── base/
│   └── environments/
├── .ci/
│   └── pipeline.yml
├── Dockerfile
├── .gitignore
├── .editorconfig
└── CODEOWNERS
```

Ý nghĩa của các thành phần:

- `README.md` giải thích mục đích, yêu cầu môi trường, cách cài đặt, chạy ứng dụng, kiểm thử và liên hệ hỗ trợ.
- `service.yaml` lưu metadata có cấu trúc như tên dịch vụ, nhóm sở hữu, loại dịch vụ và runtime. Nền tảng có thể dùng tệp này để đồng bộ thông tin với service catalog.
- `src/` chứa mã nguồn ứng dụng; `tests/` chứa kiểm thử và ví dụ về cách chạy chúng.
- `docs/operations.md` ghi lại cách kiểm tra tình trạng dịch vụ, xem log, xử lý lỗi thường gặp và quy trình hỗ trợ.
- `deploy/` chứa cấu hình triển khai theo cấu trúc được nền tảng hỗ trợ. Cấu hình môi trường cần tách biệt để tránh nhúng giá trị riêng của production vào mã nguồn dùng chung.
- `.ci/pipeline.yml` mô tả các bước tự động như cài dependency, lint, test, build và kiểm tra bảo mật.
- `Dockerfile` hoặc cấu hình đóng gói tương đương mô tả cách tạo artifact có thể triển khai.
- `.gitignore` và `.editorconfig` giúp các thành viên làm việc nhất quán.
- `CODEOWNERS` hoặc cơ chế tương đương thể hiện trách nhiệm xem xét thay đổi theo nhóm.

Không phải mọi template đều cần toàn bộ các tệp trên. Một thư viện có thể không cần cấu hình triển khai; một ứng dụng giao diện có thể cần thư mục tài nguyên tĩnh và kiểm thử trình duyệt. Cấu trúc phải phản ánh cách dự án thực sự được phát triển và vận hành, không phải danh sách tệp được thêm vào chỉ để trông đầy đủ.

Metadata cần được giữ đồng bộ. Nếu tên dịch vụ xuất hiện trong repository, tệp khai báo, tên artifact và cấu hình triển khai, template nên dùng cùng một biến đầu vào hoặc một quy tắc sinh tên thống nhất. Tránh yêu cầu người dùng nhập lại cùng một giá trị ở nhiều nơi vì điều đó dễ tạo ra cấu hình lệch nhau.

## 6. Những cấu hình ban đầu nên có

Template cần giúp dự án đi qua vòng lặp phát triển đầu tiên một cách rõ ràng. Các cấu hình sau thường có giá trị cao:

**Môi trường phát triển.** README cần nêu phiên bản runtime, cách cài dependency, lệnh chạy ứng dụng và cách chạy kiểm thử. Nếu dự án dùng container phát triển hoặc công cụ quản lý phiên bản, hãy khai báo phiên bản cụ thể và giải thích cách sử dụng. Người mới nên có thể chạy một lệnh được tài liệu hóa để khởi động ứng dụng mẫu.

**Kiểm tra và tích hợp liên tục.** Pipeline tối thiểu thường gồm cài dependency, kiểm tra định dạng hoặc lint, chạy unit test và build artifact. Các bước cần có thứ tự rõ ràng, trả kết quả dễ hiểu và dừng khi kiểm tra bắt buộc thất bại. Nếu nền tảng có workflow dùng chung, template nên tham chiếu tới workflow được quản lý tập trung thay vì sao chép một bản dài vào từng repository.

**Đóng gói và triển khai.** Cấu hình cần xác định cách build artifact, cách đặt tag phiên bản và cách chuyển artifact sang môi trường tiếp theo. Nếu sinh Dockerfile, hãy dùng base image được tổ chức hỗ trợ, ghim phiên bản phù hợp và chạy ứng dụng với quyền tối thiểu. Cấu hình triển khai nên có giới hạn tài nguyên, health check và tham số môi trường cần thiết. Giá trị cụ thể cần phù hợp với runtime và chính sách của nền tảng.

**Bảo mật chuỗi cung ứng.** Có thể bật kiểm tra dependency, quét mã nguồn hoặc image, kiểm tra secret bị đưa nhầm vào repository và xác minh nguồn artifact. Template nên tạo cấu hình an toàn mặc định và tài liệu giải thích cách xử lý cảnh báo. Việc thêm một bước quét nhưng để pipeline bỏ qua kết quả của nó sẽ không tạo ra kiểm soát thực chất.

**Quan sát và vận hành.** Ứng dụng mẫu nên thể hiện cách ghi log có cấu trúc, cung cấp health endpoint phù hợp và xuất các tín hiệu cần thiết cho hệ thống quan sát của tổ chức. Tài liệu vận hành cần nói rõ cách kiểm tra log, metric, trace hoặc dashboard khi các tích hợp đó được hỗ trợ. Không nên tạo URL dashboard giả hoặc khai báo tích hợp chưa được cấp.

**Quyền sở hữu và cộng tác.** Repository nên có nhóm sở hữu, quy tắc review và hướng dẫn báo lỗi. Nếu nền tảng hỗ trợ bảo vệ nhánh hoặc yêu cầu review, bước tạo repository cần thiết lập chúng qua API có kiểm soát và báo rõ trạng thái nếu thao tác chưa hoàn tất.

## 7. Luồng tạo dự án từ template

Luồng tự phục vụ thường gồm các bước sau:

```mermaid
flowchart TD
    A[Chọn loại dự án] --> B[Nhập thông tin]
    B --> C[Xác thực đầu vào và quyền]
    C -->|Không hợp lệ| D[Hiển thị lỗi có thể khắc phục]
    D --> B
    C -->|Hợp lệ| E[Kết xuất skeleton]
    E --> F[Tạo repository và cấu hình quyền]
    F --> G[Đăng ký metadata dịch vụ]
    G --> H[Chạy kiểm tra khởi tạo]
    H --> I[Trả kết quả và hướng dẫn bước tiếp theo]
```

Mỗi bước cần có trạng thái và kết quả có thể quan sát. Ví dụ, tạo repository có thể thành công nhưng đăng ký catalog thất bại. Trong trường hợp đó, giao diện cần chỉ ra repository đã được tạo, bước đăng ký còn thiếu và cách thử lại. Một thông báo thất bại chung có thể khiến người dùng bấm tạo lại và sinh thêm repository trùng lặp.

Các hành động sau khi kết xuất nên dùng API hoặc workflow được cho phép, với danh tính thực hiện và phạm vi quyền tối thiểu. Nếu một hành động có thể được thử lại, cần xác định cách xử lý lặp an toàn: kiểm tra tài nguyên đã tồn tại, cập nhật trạng thái phù hợp hoặc trả về kết quả trước đó. Với các thao tác không thể tự động hoàn tác, nền tảng cần lưu dấu tiến trình và cung cấp hướng xử lý khi luồng bị gián đoạn.

## 8. Ví dụ: tạo template cho dịch vụ `invoice-api`

Giả sử một lập trình viên cần tạo API xử lý hóa đơn cho nhóm tài chính. Họ chọn template `backend-service` và cung cấp các giá trị minh họa:

```yaml
service_name: invoice-api
owner: team-finance
runtime: node
port: 8080
data_classification: internal
description: API xu ly hoa don
```

Nền tảng kiểm tra tên dịch vụ chưa bị sử dụng, nhóm `team-finance` hợp lệ và người yêu cầu có quyền tạo repository cho nhóm đó. Nó xác minh runtime `node` được template hỗ trợ, sau đó kết xuất skeleton với tên và metadata tương ứng.

Một tệp metadata được sinh có thể trông như sau:

```yaml
name: invoice-api
owner: team-finance
type: service
runtime: node
port: 8080
classification: internal
```

Repository mới có mã nguồn khởi tạo, một kiểm thử mẫu, lệnh chạy trong README, pipeline kiểm tra và cấu hình đóng gói. Nền tảng tiếp tục tạo repository, áp dụng quyền theo nhóm, đăng ký metadata vào catalog và chạy các kiểm tra khởi tạo. Nếu tất cả thành công, người dùng nhận được liên kết repository cùng các bước tiếp theo để chạy ứng dụng, bổ sung logic nghiệp vụ và yêu cầu cấp tài nguyên theo golden path.

Ví dụ này cũng cho thấy ranh giới trách nhiệm: template tạo ra cấu trúc và cấu hình ban đầu; quyền truy cập được quyết định bởi hệ thống danh tính và chính sách; tài nguyên chạy dịch vụ được cấp qua quy trình provisioning; việc triển khai tuân theo pipeline và môi trường mà nền tảng hỗ trợ.

## 9. Bảo mật và chính sách khi kết xuất template

Template có thể nhận dữ liệu do người dùng nhập và thực hiện hành động tạo tài nguyên, vì vậy cần được xem như một phần của bề mặt điều khiển nền tảng.

- **Xác thực ở máy chủ:** không tin rằng dữ liệu đã hợp lệ chỉ vì giao diện đã kiểm tra.
- **Giới hạn quyền:** token dùng để tạo repository hoặc đăng ký dịch vụ chỉ nên có quyền trên tài nguyên và thao tác cần thiết.
- **Không ghi secret vào skeleton:** chỉ sinh tên tham chiếu hoặc hướng dẫn lấy secret từ hệ thống được phê duyệt.
- **Chống chèn nội dung không an toàn:** xử lý đầu vào khi đưa vào YAML, JSON, shell, đường dẫn hoặc tệp cấu hình; không ghép chuỗi tùy tiện để tạo lệnh thực thi.
- **Chặn đường dẫn ngoài phạm vi:** tên tệp và biến đầu vào không được phép ghi đè tệp bên ngoài thư mục đích hoặc tạo đường dẫn traversal.
- **Kiểm soát dependency:** dùng nguồn dependency được tin cậy, ghim phiên bản khi cần và đưa bước kiểm tra vào pipeline.
- **Ghi nhận hoạt động:** lưu người yêu cầu, template và phiên bản đã chọn, các hành động đã chạy cùng kết quả; tránh ghi token hoặc dữ liệu nhạy cảm vào log.
- **Áp dụng chính sách bắt buộc:** người dùng không thể bỏ qua yêu cầu về chủ sở hữu, phân loại dữ liệu hoặc kiểm soát bảo mật chỉ bằng cách thay đổi đầu vào template.

Template cũng cần được review như mã nguồn có ảnh hưởng tới nhiều repository. Thay đổi Dockerfile, workflow, quyền mặc định hoặc cấu hình mạng có thể tác động đến mọi dự án được tạo sau đó. Nên yêu cầu người chịu trách nhiệm xem xét các thay đổi nhạy cảm và lưu lại phiên bản đã phát hành.

## 10. Phiên bản và vòng đời template

Template sẽ thay đổi khi runtime được nâng cấp, tiêu chuẩn bảo mật được cập nhật hoặc nền tảng bổ sung năng lực mới. Cần có chủ sở hữu rõ ràng, lịch xem xét và cách thông báo thay đổi cho người dùng.

Một cách quản lý thực tế là gắn phiên bản cho template và giữ lại thông tin phiên bản đã dùng khi tạo từng repository. Khi template được cập nhật, repository mới sử dụng phiên bản mới theo chính sách phát hành. Repository cũ không nên âm thầm bị thay đổi vì một lần phát hành template; thay đổi sau khởi tạo cần đi qua quy trình nâng cấp có chủ đích, có hướng dẫn migration và kiểm tra tương thích.

Có thể phân biệt các trạng thái vòng đời:

- **Đang thử nghiệm:** phù hợp để nhóm giới hạn đánh giá, có thông báo rõ về phạm vi hỗ trợ.
- **Được hỗ trợ:** đã qua kiểm tra cần thiết và có nhóm chịu trách nhiệm.
- **Ngừng khuyến nghị:** vẫn có thể tồn tại để hỗ trợ dự án cũ nhưng người dùng mới được hướng dẫn sang template thay thế.
- **Đã ngừng cung cấp:** không còn dùng để tạo dự án mới; tài liệu cần nêu lựa chọn thay thế và cách hỗ trợ repository hiện có.

Khi phát hành phiên bản mới, nên kiểm tra ít nhất việc kết xuất thành công, cấu trúc tệp, khả năng chạy kiểm thử mẫu và các hành động tích hợp. Với thay đổi ảnh hưởng đến đầu vào hoặc cấu trúc repository, cần mô tả rõ tác động để nhóm phát triển biết liệu họ có cần điều chỉnh quy trình hay không.

## 11. Đo lường chất lượng template

Số lượt tạo repository chỉ cho biết mức sử dụng, chưa cho biết template có giúp lập trình viên thành công hay không. Nên kết hợp các chỉ số vận hành với phản hồi của người dùng:

| Chỉ số | Cách hiểu | Cách sử dụng |
|---|---|---|
| Tỷ lệ tạo thành công | Số lượt hoàn thành trên tổng lượt bắt đầu | Tìm bước có lỗi hoặc đầu vào khó hiểu. |
| Thời gian khởi tạo | Thời gian từ lúc gửi yêu cầu đến khi có repository dùng được | Xác định điểm chờ ở bước kết xuất, API hoặc tích hợp. |
| Tỷ lệ pipeline đầu tiên thành công | Repository mới chạy qua pipeline ban đầu thành công | Đánh giá cấu hình mẫu và tài liệu có hoạt động không. |
| Thời gian đến lần chạy đầu tiên | Thời gian từ khi tạo repository đến khi ứng dụng chạy được | Đánh giá trải nghiệm bắt đầu phát triển. |
| Tỷ lệ cần hỗ trợ thủ công | Số lượt phải nhờ đội nền tảng can thiệp | Tìm các bước tự phục vụ chưa rõ hoặc chưa tự động hóa tốt. |
| Mức độ sử dụng theo template và phiên bản | Template nào được chọn, phiên bản nào đang tạo dự án | Quyết định đầu tư, cải tiến hoặc ngừng hỗ trợ. |

Khi tính các chỉ số, cần định nghĩa rõ mẫu số, khoảng thời gian và điều kiện được xem là thành công. Ví dụ, “tạo repository thành công” khác với “dịch vụ đã chạy được trong môi trường mục tiêu”. Không gộp hai trạng thái này thành một số liệu vì sẽ che khuất điểm nghẽn thực tế.

Phản hồi định tính cũng quan trọng. Hỏi người dùng bước nào khó hiểu, họ phải sửa những gì ngay sau khi tạo và phần nào của template không được sử dụng. Nếu nhiều nhóm luôn xóa cùng một tệp hoặc thêm cùng một cấu hình sau khi khởi tạo, đó là tín hiệu để xem xét lại skeleton.

## 12. Những lỗi thiết kế thường gặp

**Template sao chép cấu hình đã lỗi thời.** Một template không có chủ sở hữu hoặc lịch cập nhật sẽ nhanh chóng tạo ra repository dùng runtime, action hoặc image cũ. Hãy gắn trách nhiệm duy trì và quy trình phát hành cho từng template.

**Quá nhiều tùy chọn.** Biểu mẫu dài khiến người dùng khó quyết định và làm tăng số nhánh phải kiểm thử. Chỉ đưa vào những lựa chọn làm thay đổi đáng kể kết quả; dùng giá trị mặc định đã được kiểm chứng cho phần còn lại.

**Đầu vào không được kiểm tra theo chính sách.** Một giá trị đúng cú pháp vẫn có thể không hợp lệ về mặt tổ chức, chẳng hạn nhóm sở hữu không tồn tại hoặc lựa chọn triển khai vượt quyền. Cần kiểm tra tham chiếu và quyền ở phía máy chủ.

**Sinh repository nhưng bỏ dở tích hợp.** Nếu tạo repository thành công nhưng catalog hoặc quyền truy cập thất bại, người dùng cần thấy trạng thái từng bước và cách tiếp tục. Luồng tự phục vụ phải có cách xử lý trạng thái một phần.

**Nhúng thông tin môi trường vào mã nguồn.** Giá trị riêng của một môi trường hoặc secret được ghi trực tiếp vào skeleton sẽ tạo rủi ro rò rỉ và khó tái sử dụng. Dùng cấu hình theo môi trường và tham chiếu secret.

**Không kiểm thử kết quả được sinh.** Template có thể hợp lệ về mặt cú pháp nhưng tạo ra dự án không build được. Hãy tạo một dự án thử từ mỗi template và chạy các kiểm tra khởi tạo như một phần của quy trình phát hành.

**Cập nhật template nhưng không quản lý repository đã tạo.** Người dùng cần biết template nào đã tạo dự án của họ và cách nhận thay đổi quan trọng. Cần có phiên bản, hướng dẫn migration và quy trình nâng cấp rõ ràng.

## 13. Danh sách kiểm tra trước khi phát hành

- [ ] Mục đích, đối tượng sử dụng và loại dự án của template được mô tả rõ.
- [ ] Có nhóm sở hữu và phiên bản template.
- [ ] Mọi trường đầu vào có kiểu, mô tả, mặc định và quy tắc xác thực phù hợp.
- [ ] Quyền của người yêu cầu và các tham chiếu như nhóm sở hữu được kiểm tra ở phía máy chủ.
- [ ] Skeleton tạo ra cấu trúc dễ hiểu, không chứa secret hoặc cấu hình môi trường giả định.
- [ ] README hướng dẫn cài đặt, chạy, kiểm thử và nhận hỗ trợ.
- [ ] Pipeline ban đầu có thể chạy và phản hồi lỗi đủ rõ.
- [ ] Cấu hình đóng gói, triển khai, quan sát và bảo mật phù hợp với loại dự án.
- [ ] Hành động sau khi tạo có quyền tối thiểu, trạng thái rõ ràng và cách xử lý khi chạy lại.
- [ ] Có kiểm thử tạo repository mẫu và xác minh kết quả sau kết xuất.
- [ ] Có chính sách phát hành, ngừng hỗ trợ và nâng cấp cho dự án đã được tạo.
- [ ] Có chỉ số để theo dõi tỷ lệ thành công, thời gian khởi tạo và nhu cầu hỗ trợ thủ công.

## Kết luận

Template dự án là hợp đồng khởi tạo giữa Internal Developer Platform và nhóm phát triển. Khi hợp đồng đầu vào rõ ràng, skeleton phản ánh cách làm việc thực tế, cấu hình mặc định an toàn và các bước tích hợp có thể quan sát, lập trình viên có thể bắt đầu dự án nhanh hơn trong khi đội nền tảng duy trì được tiêu chuẩn chung. Chất lượng của template cần được đánh giá qua kết quả mà repository được sinh ra có thể thực hiện, trải nghiệm của người dùng và khả năng duy trì template theo thời gian.
