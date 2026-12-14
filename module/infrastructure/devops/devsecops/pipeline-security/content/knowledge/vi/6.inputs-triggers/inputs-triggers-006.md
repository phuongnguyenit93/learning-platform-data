# Giới hạn kiểu, độ dài và tập giá trị của tham số đầu vào

## Mục tiêu và phạm vi

Pipeline CI/CD nhận dữ liệu từ nhiều nguồn: tham số chạy thủ công, pull request, webhook, API dispatch, biến môi trường, tệp cấu hình, metadata của commit và output từ job khác. Những giá trị này có thể quyết định lệnh được thực thi, runner được chọn, dependency được tải, secret nào được yêu cầu, artifact được đặt ở đâu hoặc môi trường nào được triển khai. Nếu pipeline chỉ kiểm tra rằng một tham số “có giá trị”, dữ liệu sai định dạng hoặc dữ liệu do người dùng kiểm soát có thể dẫn tới lỗi logic, injection, truy cập tài nguyên ngoài phạm vi và tiêu thụ tài nguyên quá mức.

Bài học này thuộc module **DEVSECOPS_PIPELINE_SECURITY**, tập trung vào **giới hạn kiểu, độ dài và tập giá trị của tham số đầu vào**. Nội dung bao gồm xác định ranh giới đầu vào, thiết kế schema, kiểm tra kiểu dữ liệu, giới hạn độ dài và số lượng, allowlist, chuẩn hóa dữ liệu, xử lý đường dẫn và tham số lệnh, truyền dữ liệu qua workflow, cũng như kiểm chứng các trường hợp hợp lệ và không hợp lệ.

Mục tiêu là bảo đảm mỗi giá trị chỉ được sử dụng trong phạm vi và mục đích đã định. Kiểm tra đầu vào cần diễn ra tại ranh giới tiếp nhận và được lặp lại ở thành phần có quyền thực hiện hành động nhạy cảm. Việc một job đã xác thực dữ liệu không có nghĩa mọi service hoặc workflow phía sau đều được phép tin dữ liệu đó.

Sau khi học, người học có thể:

- Nhận diện các nguồn dữ liệu đi vào pipeline và xác định mức độ tin cậy.
- Thiết kế schema với kiểu, trường bắt buộc, giá trị mặc định và tập giá trị được phép.
- Đặt giới hạn độ dài, kích thước, số phần tử và miền giá trị cho từng tham số.
- Phân biệt kiểm tra cú pháp, kiểm tra ngữ nghĩa và kiểm tra quyền.
- Ngăn dữ liệu đầu vào gây shell injection, path traversal hoặc lựa chọn tài nguyên ngoài phạm vi.
- Truyền dữ liệu an toàn giữa workflow, job, action và dịch vụ.
- Xây dựng thông báo lỗi không tiết lộ secret hoặc dữ liệu nhạy cảm.
- Kiểm thử ranh giới, dữ liệu sai định dạng và các trường hợp vượt giới hạn trước khi cho phép pipeline tiếp tục.

## 1. Xác định ranh giới đầu vào

### 1.1. Những nơi pipeline nhận dữ liệu

Đầu vào không chỉ là các trường được khai báo trong giao diện chạy workflow. Một pipeline có thể nhận dữ liệu từ:

| Nguồn | Ví dụ | Rủi ro cần xem xét |
|---|---|---|
| Tham số chạy thủ công | Environment, version, build profile | Người dùng chọn ngoài phạm vi hoặc nhập giá trị quá lớn |
| Pull request | Branch, title, body, file thay đổi | Dữ liệu từ fork hoặc người ngoài kiểm soát |
| Push và tag | Ref, commit, tag name | Giá trị có thể chứa ký tự đặc biệt hoặc không thuộc nhánh phát hành |
| Webhook | Event type, repository, artifact metadata | Request giả mạo, gửi lặp hoặc payload lớn |
| API dispatch | JSON body, query parameter | Kiểu dữ liệu không đúng, trường thừa hoặc request quá lớn |
| Biến môi trường | Giá trị được truyền từ job trước | Nội dung có thể bị thay đổi hoặc chứa dữ liệu không tin cậy |
| Tệp cấu hình | YAML, JSON, manifest | Cấu trúc sâu, số phần tử lớn hoặc trường ngoài schema |
| Output của job | Artifact path, digest, version | Dữ liệu sinh từ bước trước nhưng chưa được xác minh |
| Hệ thống bên ngoài | Registry, package metadata, scan result | Nội dung thay đổi, không đầy đủ hoặc không đáng tin |

Hãy liệt kê từng nguồn và nơi đầu tiên dữ liệu được đọc. Với mỗi nguồn, xác định ai có thể tạo hoặc sửa dữ liệu, nền tảng đã xác thực phần nào, dữ liệu có thể được chuyển tiếp tới đâu và thành phần nào sẽ sử dụng nó để thực hiện hành động.

### 1.2. Không nhầm lẫn xác thực sự kiện với xác thực dữ liệu

Chữ ký webhook hợp lệ hoặc token API hợp lệ có thể chứng minh nguồn gửi request, nhưng không chứng minh mọi trường trong payload là hợp lệ. Một người dùng đã đăng nhập vẫn có thể nhập version không tồn tại, tên environment ngoài chính sách hoặc danh sách package quá lớn.

Phân biệt:

- **Xác thực nguồn:** request đến từ principal hoặc hệ thống nào.
- **Xác thực cấu trúc:** payload có đúng định dạng và schema không.
- **Xác thực ngữ nghĩa:** giá trị có hợp lý trong nghiệp vụ và trạng thái hiện tại không.
- **Ủy quyền:** principal có được phép thực hiện hành động trên tài nguyên được chọn không.

Ví dụ, webhook từ registry đã xác thực có thể chứa tên package hợp lệ về cú pháp nhưng package đó không thuộc namespace được pipeline cho phép. Pipeline vẫn phải kiểm tra phạm vi resource trước khi tải hoặc publish.

### 1.3. Theo dõi dữ liệu qua các ranh giới

Một giá trị có thể đi qua nhiều thành phần:

```mermaid
flowchart LR
    A["Người dùng / Event / API"] --> B["Tiếp nhận và xác thực nguồn"]
    B --> C["Kiểm tra schema và giới hạn"]
    C --> D["Workflow điều phối"]
    D --> E["Job / Action / Script"]
    E --> F["Service có quyền"]
    F --> G["Registry / Cloud / Environment"]
    C --> H["Audit và kết quả kiểm tra"]
    F --> H
```

Tại mỗi lần chuyển tiếp, ghi rõ:

- Giá trị ban đầu đến từ đâu.
- Có được chuyển đổi hoặc chuẩn hóa không.
- Kiểu và giới hạn nào đã được kiểm tra.
- Có trường nào được thêm từ metadata đáng tin cậy không.
- Thành phần nhận tiếp theo có kiểm tra lại không.
- Dữ liệu có thể ảnh hưởng tới lệnh, đường dẫn, resource hoặc quyền không.

Không dựa vào tên biến như `validated_input` hoặc `trusted_ref` để kết luận dữ liệu an toàn. Cần có bằng chứng về kiểm tra thực tế và nguồn dữ liệu.

## 2. Thiết kế schema đầu vào

### 2.1. Khai báo rõ từng trường

Mỗi tham số cần có định nghĩa rõ ràng:

- Tên và mục đích.
- Kiểu dữ liệu.
- Bắt buộc hay tùy chọn.
- Giá trị mặc định.
- Tập giá trị hoặc miền giá trị.
- Độ dài tối thiểu và tối đa.
- Số phần tử tối thiểu và tối đa nếu là danh sách.
- Quy tắc định dạng.
- Nguồn được phép cung cấp.
- Mức độ nhạy cảm.
- Hành động có thể bị ảnh hưởng.
- Cách xử lý khi không hợp lệ.

Ví dụ, tham số `deploy_environment` không nên chỉ là chuỗi tùy ý. Nếu hệ thống chỉ có `staging` và `production`, hãy khai báo enum hoặc allowlist đúng hai giá trị. Nếu người dùng được chọn phiên bản ứng dụng, hãy xác định format version được hỗ trợ và kiểm tra version đó có tồn tại trong nguồn phát hành tin cậy.

### 2.2. Chọn kiểu dữ liệu cụ thể

Không dùng chuỗi cho mọi thứ. Kiểu dữ liệu giúp loại bỏ nhiều trường hợp sai ngay ở lớp tiếp nhận.

| Kiểu | Ví dụ | Kiểm tra cần có |
|---|---|---|
| Boolean | `run_scan` | Chỉ chấp nhận true hoặc false theo schema |
| Integer | `retry_count` | Miền giá trị và giới hạn tối đa |
| Number | `coverage_threshold` | Miền số, độ chính xác và xử lý NaN/Infinity |
| Enum | `environment` | Chỉ các giá trị đã định nghĩa |
| String | `release_note` | Độ dài, encoding và quy tắc nội dung |
| Version | `2.4.1` | Parser version và policy phiên bản |
| Identifier | `service_api` | Pattern và allowlist |
| Array | Danh sách package | Số phần tử, kiểu từng phần tử, trùng lặp |
| Object | Thông tin release | Schema trường, độ sâu và trường không được phép |
| Secret reference | Tên tham chiếu secret | Phạm vi được phép và quyền truy cập |

Nếu nền tảng chỉ cung cấp kiểu string cho một trường, cần parse thành kiểu mong muốn một cách nghiêm ngặt. Không dùng phép chuyển đổi tự động có thể biến giá trị sai thành giá trị mặc định mà không báo lỗi.

### 2.3. Bắt buộc, tùy chọn và giá trị mặc định

Với từng trường, quyết định:

- Có bắt buộc không?
- Nếu thiếu, có thể dùng default an toàn không?
- Giá trị rỗng có tương đương với thiếu không?
- Có cho phép `null` không?
- Giá trị mặc định có làm thay đổi quyền hoặc môi trường không?

Không dùng default ngầm để chọn production, cấp quyền ghi, bật publish hoặc bỏ qua security gate. Những hành động nhạy cảm nên yêu cầu lựa chọn tường minh và kiểm tra ủy quyền độc lập.

Tránh dùng cùng một cách xử lý cho ba trạng thái: trường không xuất hiện, trường có giá trị rỗng và trường có giá trị null. Chúng có thể mang ý nghĩa khác nhau. Schema cần định nghĩa rõ để tránh bypass do logic fallback.

### 2.4. Từ chối trường không được khai báo

Đối với API và tệp cấu hình, cân nhắc chế độ strict schema: từ chối trường không được khai báo thay vì âm thầm bỏ qua. Trường thừa có thể cho thấy client gửi sai phiên bản, lỗi chính tả hoặc cố đưa dữ liệu vào một nhánh xử lý không được dự kiến.

Nếu cần khả năng mở rộng, dùng namespace hoặc version schema có quy tắc rõ ràng. Không chấp nhận mọi trường tùy ý rồi để từng thành phần tự quyết định có sử dụng hay không.

### 2.5. Ví dụ schema JSON

Ví dụ sau mô tả một yêu cầu build có giới hạn rõ ràng. Đây là schema tham khảo theo JSON Schema Draft 2020-12; pipeline cần dùng validator tương thích và bổ sung kiểm tra nghiệp vụ ở bước xử lý.

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["environment", "release_version"],
  "properties": {
    "environment": {
      "type": "string",
      "enum": ["staging", "production"]
    },
    "release_version": {
      "type": "string",
      "minLength": 5,
      "maxLength": 64,
      "pattern": "^[0-9]+\\.[0-9]+\\.[0-9]+(?:-[A-Za-z0-9.-]+)?$"
    },
    "run_security_scan": {
      "type": "boolean",
      "default": true
    },
    "retry_count": {
      "type": "integer",
      "minimum": 0,
      "maximum": 2,
      "default": 0
    }
  }
}
```

Schema giới hạn cấu trúc và một số đặc tính của giá trị. Default trong JSON Schema thường là annotation; không phải validator nào cũng tự điền giá trị mặc định. Nếu cần áp dụng default, thực hiện ở bước xử lý riêng và ghi rõ giá trị hiệu lực. Việc `environment` thuộc enum cũng không thay thế bước kiểm tra người gọi có quyền deploy vào environment đó hay không.

Pattern phiên bản trong ví dụ chỉ minh họa dạng số `major.minor.patch` với hậu tố đơn giản; nó không triển khai toàn bộ quy tắc Semantic Versioning. Nếu hợp đồng yêu cầu SemVer đầy đủ, dùng parser chuyên dụng và kiểm tra chính sách phiên bản thay vì mở rộng regex theo cách khó bảo trì.

## 3. Giới hạn kiểu, độ dài và kích thước

### 3.1. Độ dài chuỗi

Mỗi chuỗi cần có giới hạn tối thiểu và tối đa phù hợp với mục đích. Ví dụ:

- Tên environment: độ dài nhỏ, enum hoặc allowlist.
- Release note: có thể dài hơn nhưng vẫn cần giới hạn.
- Identifier: pattern chặt và độ dài cố định hoặc khoảng hẹp.
- URL: giới hạn độ dài và scheme/host.
- Commit reference: độ dài và format theo hệ thống quản lý mã.
- Tên package: quy tắc của hệ sinh thái package và namespace nội bộ.

Độ dài cần được xem xét theo số ký tự và số byte. Unicode có thể dùng nhiều byte cho một ký tự; một số biểu diễn có thể có dạng kết hợp. Khi giới hạn được áp dụng ở nhiều tầng, hãy thống nhất đơn vị đo để tránh gateway chấp nhận nhưng service phía sau từ chối hoặc ngược lại.

Không cắt ngắn chuỗi tùy tiện để làm nó vừa giới hạn. Cắt ngắn có thể biến hai giá trị khác nhau thành cùng một identifier hoặc làm thay đổi tên tài nguyên. Hãy từ chối giá trị vượt giới hạn và trả lỗi rõ ràng.

### 3.2. Giới hạn kích thước payload

Ngoài từng trường, cần giới hạn toàn bộ request hoặc tệp:

- Tổng số byte của payload.
- Số trường trong object.
- Số phần tử trong array.
- Độ sâu object lồng nhau.
- Kích thước từng phần tử.
- Số tệp đính kèm hoặc artifact.
- Kích thước giải nén nếu nhận archive.
- Tổng số job có thể được tạo từ payload.

Một request nhỏ có thể chứa cấu trúc lồng sâu hoặc nhiều phần tử gây tiêu thụ CPU và bộ nhớ. Giới hạn kích thước ở reverse proxy hoặc API gateway giúp bảo vệ trước khi parser xử lý; validator ở ứng dụng vẫn cần kiểm tra cấu trúc và cardinality.

### 3.3. Giới hạn số lượng và cardinality

Với danh sách, định nghĩa:

- Số phần tử tối thiểu và tối đa.
- Kiểu của từng phần tử.
- Có cho phép trùng lặp không.
- Có cần giữ thứ tự không.
- Tổng kích thước sau khi chuẩn hóa.
- Tài nguyên tối đa mà danh sách có thể tạo ra.

Ví dụ, một tham số chọn package có thể cho phép tối đa 20 package từ allowlist. Nếu mỗi package tạo một job, giới hạn danh sách cũng chính là giới hạn fan-out. Không chỉ giới hạn số phần tử; kiểm tra cả tổng chi phí dự kiến và quyền truy cập của từng phần tử.

### 3.4. Số nguyên và số thực

Với số nguyên:

- Parse theo cơ số được xác định, thường là cơ số 10.
- Từ chối chuỗi có ký tự thừa hoặc định dạng không mong muốn.
- Đặt minimum và maximum.
- Kiểm tra overflow theo kiểu số của runtime.
- Không tự động làm tròn hoặc cắt phần thập phân.

Với số thực:

- Xác định đơn vị và độ chính xác.
- Từ chối NaN, positive infinity và negative infinity.
- Đặt miền giá trị.
- Quy định cách làm tròn nếu cần.
- Tránh so sánh số thực trực tiếp khi yêu cầu chính xác tuyệt đối.

Ví dụ, `retry_count` nên là integer trong khoảng 0–2; không chấp nhận `2.7`, `-1`, `999999999999999999999` hoặc chuỗi rỗng rồi âm thầm chuyển thành 0.

### 3.5. Boolean và enum

Boolean cần có đúng hai trạng thái theo schema. Tránh kiểm tra kiểu truthy/falsy của ngôn ngữ vì các giá trị như chuỗi `"false"` có thể vẫn được coi là true trong một số ngữ cảnh.

Enum nên dùng tập giá trị đóng và phân biệt chữ hoa/chữ thường theo quy tắc đã công bố. Không tự động chuyển `Production`, `prod`, `PROD` thành `production` trừ khi quy tắc alias được định nghĩa rõ và được kiểm tra trước.

Nếu giá trị ảnh hưởng tới quyền, không dùng enum do client tự gửi làm bằng chứng ủy quyền. Enum chỉ giới hạn lựa chọn; quyền truy cập vẫn phải dựa trên danh tính và policy.

## 4. Allowlist và kiểm tra ngữ nghĩa

### 4.1. Ưu tiên allowlist cho lựa chọn hữu hạn

Nếu hệ thống chỉ hỗ trợ một số lựa chọn, khai báo tập giá trị được phép. Ví dụ:

- Environment: `staging`, `production`.
- Build profile: `debug`, `release`.
- Region: danh sách region đã triển khai.
- Registry: endpoint nội bộ được phê duyệt.
- Runtime: các phiên bản còn được hỗ trợ.
- Action mode: các hành động đã định nghĩa.

Allowlist giúp giảm bề mặt tấn công và tránh phụ thuộc vào regex quá rộng. Khi danh sách thay đổi, quản lý nó như policy có owner và review.

### 4.2. Regex không thay thế kiểm tra nghiệp vụ

Regex phù hợp để kiểm tra cấu trúc, ví dụ identifier chỉ gồm chữ thường, số và dấu gạch ngang. Tuy nhiên, chuỗi đúng pattern vẫn có thể không tồn tại hoặc không được phép.

Ví dụ:

- `prod-eu-1` có thể đúng pattern nhưng region đó chưa được tổ chức phê duyệt.
- `v9.9.9` có thể đúng format SemVer nhưng không có release tương ứng.
- `service-admin` có thể đúng format service name nhưng caller không được truy cập service đó.

Sau khi kiểm tra cú pháp, xác minh giá trị với nguồn chuẩn hoặc policy đáng tin cậy. Tránh regex phức tạp có thể gây tiêu thụ CPU lớn khi xử lý chuỗi dài; đặt giới hạn độ dài trước khi áp dụng regex.

### 4.3. Kiểm tra tên branch, tag và commit

Không tự xây dựng danh tính commit hoặc branch từ chuỗi tùy ý. Ưu tiên lấy metadata do nền tảng quản lý mã cung cấp và xác minh:

- Repository nguồn.
- Event type.
- Ref và loại ref.
- Commit SHA.
- Trạng thái review hoặc bảo vệ nhánh.
- Principal khởi tạo.
- Quan hệ giữa pull request và head/base repository.

Nếu workflow nhận một ref do người dùng nhập, chỉ chấp nhận ref trong danh sách được phép và resolve tới commit cụ thể trước khi build. Không dùng chuỗi branch làm bằng chứng rằng mã đã được review hoặc thuộc nhánh production.

### 4.4. Kiểm tra resource và environment

Một tham số như `target_project`, `cluster`, `namespace` hoặc `registry` có thể quyết định nơi pipeline ghi dữ liệu. Không để caller chọn tùy ý resource chỉ vì giá trị hợp lệ về cú pháp.

Sử dụng mapping hoặc allowlist phía server:

- Principal được phép chọn những resource nào.
- Resource thuộc environment nào.
- Hành động nào được phép trên resource.
- Có cần approval bổ sung không.
- Resource có đang ở trạng thái cho phép thao tác không.

Không tin một trường `environment=production` do caller tự khai. Xác minh caller có quyền production và yêu cầu phát hành có đầy đủ phê duyệt.

### 4.5. Chuẩn hóa dữ liệu có chủ đích

Chuẩn hóa có thể cần cho khoảng trắng, Unicode, chữ hoa/thường, dấu phân cách hoặc đường dẫn. Tuy nhiên, chuẩn hóa không được làm thay đổi ý nghĩa hoặc mở rộng quyền.

Quy tắc nên nêu rõ:

- Có trim khoảng trắng ở đầu/cuối không?
- Có phân biệt chữ hoa/chữ thường không?
- Có chuẩn hóa Unicode không?
- Có chấp nhận nhiều dạng biểu diễn của cùng giá trị không?
- Có từ chối ký tự điều khiển hoặc ký tự không in được không?
- Có chuẩn hóa dấu phân cách hoặc encoding không?

Thực hiện chuẩn hóa một lần ở ranh giới được xác định, sau đó kiểm tra lại kết quả. Không kiểm tra một biểu diễn rồi sử dụng một biểu diễn khác sau khi chuyển đổi. Với identifier và tên resource, cách an toàn thường là dùng format hẹp, chuẩn hóa nhất quán và so sánh theo quy tắc chính thức của hệ thống đích.

## 5. Ngăn injection khi sử dụng tham số

### 5.1. Shell injection

Một chuỗi đầu vào có thể trở thành mã nếu được ghép trực tiếp vào lệnh shell. Ví dụ không an toàn:

```yaml
- name: Build selected target
  run: ./build.sh ${{ inputs.target }}
```

Nếu `target` chứa ký tự điều khiển shell, biểu thức có thể làm thay đổi câu lệnh được thực thi.

Mẫu an toàn hơn là truyền giá trị qua biến môi trường, kiểm tra allowlist và quote khi sử dụng:

```yaml
- name: Build selected target
  env:
    TARGET: ${{ inputs.target }}
  run: |
    case "$TARGET" in
      api|worker|web)
        ./build.sh "$TARGET"
        ;;
      *)
        echo "Invalid target" >&2
        exit 1
        ;;
    esac
```

Ví dụ trên minh họa một mẫu cho shell kiểu POSIX. Cần điều chỉnh theo shell và nền tảng thực tế. Quote biến giúp giữ giá trị như một đối số; allowlist bảo đảm chỉ các target đã định nghĩa được sử dụng. Không dùng `eval`, lệnh shell được tạo động hoặc nội suy trực tiếp dữ liệu không tin cậy vào script.

### 5.2. Command option injection

Ngay cả khi đã quote shell, giá trị bắt đầu bằng dấu gạch ngang có thể bị chương trình đích hiểu là option. Ví dụ, một tên file `--config` có thể bị diễn giải thành cờ lệnh thay vì tên file.

Biện pháp:

- Kiểm tra format và tập giá trị trước khi gọi chương trình.
- Dùng API hoặc thư viện thay vì shell khi có thể.
- Dùng dấu phân cách `--` nếu chương trình hỗ trợ để kết thúc phần option.
- Truyền đối số theo mảng thay vì nối chuỗi lệnh.
- Không để input chọn tùy ý executable hoặc option có quyền cao.

Quote shell không thay thế kiểm tra cách chương trình đích diễn giải đối số.

### 5.3. Path traversal và kiểm tra đường dẫn

Nếu pipeline nhận tên file, thư mục hoặc đường dẫn artifact, dữ liệu như `../` hoặc đường dẫn tuyệt đối có thể khiến thao tác thoát khỏi thư mục dự kiến.

Biện pháp:

- Ưu tiên nhận identifier thay vì đường dẫn đầy đủ.
- Nối đường dẫn với một thư mục gốc cố định.
- Chuẩn hóa đường dẫn và xác minh kết quả vẫn nằm bên trong thư mục gốc.
- Xử lý symlink theo policy; không chỉ kiểm tra chuỗi trước khi resolve.
- Từ chối đường dẫn tuyệt đối, ký tự phân cách ngoài dự kiến và đường dẫn rỗng.
- Không dùng tên file đầu vào trực tiếp làm đích ghi có quyền cao.
- Giới hạn kích thước và số lượng file được xử lý.

Kiểm tra chuỗi `../` đơn thuần không đủ vì separator, encoding, symlink và cách chuẩn hóa khác nhau giữa hệ điều hành. Dùng thư viện path của nền tảng và kiểm tra đường dẫn sau khi resolve.

### 5.4. URL, registry và endpoint

Một URL do caller cung cấp có thể khiến job truy cập dịch vụ ngoài ý muốn hoặc mạng nội bộ. Nếu pipeline cần nhận endpoint:

- Chỉ cho phép scheme cần thiết, thường là HTTPS.
- Dùng allowlist hostname hoặc registry.
- Hạn chế port và redirect theo policy.
- Không chấp nhận credential nhúng trong URL.
- Kiểm tra DNS và địa chỉ đích theo chính sách mạng.
- Hạn chế truy cập địa chỉ loopback, link-local hoặc mạng nội bộ nếu không cần.
- Giới hạn response size và timeout.
- Ghi log hostname và request ID phù hợp, không ghi token hoặc query chứa secret.

Không dùng URL từ pull request hoặc webhook để tải script, action hoặc dependency rồi thực thi ngay. Nguồn tải cần được xác minh và nội dung cần được pin bằng digest hoặc định danh bất biến.

### 5.5. Injection vào YAML, JSON và template

Khi tạo cấu hình từ dữ liệu đầu vào, tránh ghép chuỗi thủ công. Dùng serializer phù hợp để escape đúng cú pháp và giữ đúng kiểu dữ liệu.

- Không nối trực tiếp input vào YAML hoặc JSON text.
- Không cho dữ liệu đầu vào tạo key hoặc cấu trúc tùy ý.
- Giới hạn độ sâu, số trường và kích thước tài liệu.
- Từ chối alias hoặc tính năng parser không cần thiết nếu có nguy cơ tiêu thụ tài nguyên.
- Không dùng template engine có khả năng thực thi biểu thức với dữ liệu không tin cậy.
- Kiểm tra schema sau khi deserialize.
- Không dùng cấu hình do PR kiểm soát để quyết định quyền cao mà không có review.

Serializer giúp tránh lỗi cú pháp và injection cấu trúc; nó không quyết định giá trị có được phép trong nghiệp vụ hay không.

## 6. Xử lý tham số trong workflow và giữa các job

### 6.1. Dùng kiểu đầu vào do nền tảng hỗ trợ

Một số nền tảng CI cho phép khai báo boolean, number, choice, environment hoặc string. Hãy sử dụng kiểu cụ thể khi có thể và kiểm tra hành vi của từng trigger.

Với GitHub Actions, `workflow_dispatch` hỗ trợ các kiểu input như boolean, choice, number, environment và string; reusable workflow dùng `workflow_call` khai báo kiểu boolean, number hoặc string. Cần chú ý rằng context `inputs` giữ kiểu boolean, trong khi `github.event.inputs` biểu diễn giá trị dưới dạng chuỗi. Không so sánh chuỗi `"false"` bằng truthiness hoặc dùng conversion mơ hồ.

Ví dụ khai báo input thủ công:

```yaml
on:
  workflow_dispatch:
    inputs:
      deploy_environment:
        description: Deployment environment
        required: true
        type: choice
        options:
          - staging
          - production
      run_scan:
        description: Run security scan
        required: true
        type: boolean
        default: true
```

Danh sách lựa chọn trong giao diện giúp giới hạn thao tác thông thường, nhưng không thay thế kiểm tra ở runtime. Request API, workflow caller hoặc cấu hình khác vẫn cần được xác minh theo hợp đồng và policy.

### 6.2. Kiểm tra lại ở job có quyền thực hiện hành động

Job tiếp nhận dữ liệu có thể ít quyền, nhưng job publish hoặc deploy có quyền cao hơn. Trước khi thực hiện hành động nhạy cảm, job hoặc service đích phải xác minh lại:

- Giá trị thuộc tập được phép.
- Dữ liệu không bị thay đổi ngoài dự kiến giữa các job.
- Caller và workflow nguồn được phép.
- Artifact digest hoặc commit được xác minh.
- Environment và resource nằm trong scope.
- Required approval và security gate đã đạt.

Một output từ job trước không tự động trở thành dữ liệu đáng tin. Nếu truyền qua artifact, environment hoặc output variable, hãy xác minh nguồn, digest và schema trước khi sử dụng.

### 6.3. Truyền dữ liệu có cấu trúc

Tránh ghép nhiều giá trị vào một chuỗi phân cách bằng dấu phẩy hoặc dấu chấm phẩy nếu giá trị có thể chứa chính dấu phân cách đó. Dùng JSON hoặc định dạng có schema để biểu diễn object và array.

Khi truyền qua output:

- Đặt tên output rõ ràng.
- Giới hạn kích thước.
- Không truyền secret qua output thông thường.
- Không đưa dữ liệu không tin cậy vào biến môi trường của job có quyền cao nếu không cần.
- Kiểm tra schema ở nơi tiêu thụ.
- Dùng artifact có digest cho dữ liệu lớn.
- Không coi output của workflow là bằng chứng provenance nếu chưa có attestation.

### 6.4. Không trộn tham số điều khiển với secret

Secret là dữ liệu xác thực nhạy cảm, không phải tham số cấu hình thông thường. Không yêu cầu người dùng nhập token hoặc mật khẩu vào trường tự do rồi đưa vào log hoặc artifact.

Dùng secret manager hoặc cơ chế credential của nền tảng. Tham số đầu vào chỉ nên chỉ ra secret reference đã được policy cho phép, và service phải kiểm tra caller có quyền đọc secret đó. Không cho người dùng chọn tùy ý tên secret rồi dùng service account rộng để đọc.

## 7. Kiểm tra ở từng lớp

### 7.1. Lớp giao diện và trigger

Lớp này giúp người dùng nhập đúng và giảm dữ liệu sai:

- Kiểu trường rõ ràng.
- Choice list cho lựa chọn hữu hạn.
- Giới hạn độ dài và mô tả format.
- Giá trị mặc định an toàn.
- Thông báo lỗi dễ hiểu.
- Không hiển thị hoặc ghi lại secret.

Giao diện chỉ là lớp hỗ trợ. Không coi nó là ranh giới bảo mật duy nhất.

### 7.2. Lớp API hoặc event receiver

Lớp tiếp nhận cần:

- Xác thực nguồn.
- Giới hạn request body.
- Kiểm tra content type và encoding.
- Parse an toàn.
- Xác thực schema nghiêm ngặt.
- Giới hạn độ sâu, số trường và số phần tử.
- Từ chối trường không được khai báo khi phù hợp.
- Deduplicate event nếu thao tác có thể bị gửi lặp.
- Ghi nhận quyết định validation và event ID.

Không đưa payload lớn hoặc chưa được kiểm tra vào hàng đợi công việc có quyền cao.

### 7.3. Lớp workflow điều phối

Workflow cần xác minh các giá trị sẽ quyết định:

- Job nào được tạo.
- Matrix hoặc fan-out bao nhiêu phần tử.
- Runner nào được chọn.
- Secret hoặc permission nào được cấp.
- Artifact nào được tải.
- Environment nào được chọn.

Giới hạn fan-out trước khi tạo job để tránh payload hợp lệ về cú pháp nhưng gây tiêu thụ tài nguyên quá mức. Dữ liệu không tin cậy không được chọn runner đặc quyền hoặc mở rộng permission.

### 7.4. Lớp script và action

Script/action cần xác minh dữ liệu trước khi dùng với shell, filesystem, parser hoặc API:

- Parse đúng kiểu.
- Kiểm tra length và allowlist.
- Quote hoặc truyền đối số theo API.
- Chuẩn hóa path theo nền tảng.
- Giới hạn thời gian, kích thước và số lần gọi.
- Trả lỗi an toàn.
- Không in secret hoặc toàn bộ payload nhạy cảm.

Không dựa vào việc workflow đã validate nếu script có thể được gọi từ một caller khác.

### 7.5. Lớp service đích

Dịch vụ có quyền ghi registry, ký artifact hoặc triển khai cần tự kiểm tra:

- Danh tính caller.
- Hành động và tài nguyên.
- Scope và environment.
- Digest và provenance.
- Approval.
- Policy hiện hành.

Đây là nơi quyết định cuối cùng. Không để service account có quyền rộng thực hiện bất kỳ yêu cầu nào chỉ vì request đến từ một pipeline nội bộ.

## 8. Thông báo lỗi và ghi log an toàn

### 8.1. Lỗi phải rõ nhưng không tiết lộ dữ liệu

Một lỗi validation tốt cho biết trường nào sai và điều kiện mong đợi. Ví dụ:

- `retry_count` phải là số nguyên từ 0 đến 2.
- `environment` phải thuộc một trong các lựa chọn đã công bố.
- `release_version` không đúng định dạng được hỗ trợ.
- `targets` vượt quá số phần tử tối đa.
- `registry` không nằm trong danh sách endpoint được phê duyệt.

Không đưa nguyên payload, token, secret, URL có credential hoặc nội dung file nhạy cảm vào lỗi. Nếu cần điều tra, lưu request ID và mã lỗi có thể tương quan với log được bảo vệ.

### 8.2. Log quyết định validation

Có thể ghi:

- Event ID hoặc request ID.
- Principal đã xác thực.
- Tên trường bị từ chối.
- Loại lỗi và giới hạn policy.
- Phiên bản schema.
- Workflow run ID.
- Thời điểm và kết quả.

Không ghi giá trị secret. Với dữ liệu cá nhân hoặc nội dung nhạy cảm, cân nhắc ghi fingerprint hoặc metadata tối thiểu theo chính sách lưu trữ.

### 8.3. Phân biệt lỗi đầu vào và lỗi hệ thống

Không chuyển mọi lỗi thành “invalid input”. Phân loại rõ:

- Schema invalid.
- Value out of range.
- Value not allowed.
- Unauthorized resource.
- Unsupported version.
- Dependency unavailable.
- Policy service error.
- Internal processing error.

Phân loại đúng giúp người dùng sửa dữ liệu khi cần và giúp đội vận hành nhận biết sự cố hệ thống. Không retry lỗi validation hoặc authorization như lỗi mạng tạm thời.

## 9. Kiểm thử giới hạn và các trường hợp biên

### 9.1. Kiểm thử theo từng trường

Với mỗi tham số, kiểm tra:

- Thiếu trường bắt buộc.
- Trường null.
- Chuỗi rỗng.
- Chỉ có khoảng trắng.
- Kiểu sai.
- Giá trị tối thiểu.
- Giá trị tối đa.
- Nhỏ hơn minimum hoặc lớn hơn maximum.
- Độ dài đúng ngưỡng và vượt ngưỡng.
- Ký tự Unicode và ký tự điều khiển.
- Dữ liệu có dấu phân cách hoặc escape.
- Trường không được khai báo.
- Giá trị trùng lặp.
- Giá trị có định dạng hợp lệ nhưng không tồn tại.
- Giá trị tồn tại nhưng caller không có quyền.

Kiểm thử cần bao gồm cả ranh giới byte và ký tự nếu hệ thống có giới hạn ở cả hai tầng.

### 9.2. Ma trận rủi ro – kiểm soát – bằng chứng

| Rủi ro | Kiểm soát | Cách kiểm tra | Bằng chứng đạt |
|---|---|---|---|
| Chuỗi quá dài gây quá tải | Max length và request size limit | Gửi chuỗi vượt ngưỡng | Bị từ chối trước xử lý tốn tài nguyên |
| Sai kiểu dữ liệu | Strict schema | Gửi string thay cho boolean hoặc integer | Validator từ chối, không ép kiểu ngầm |
| Giá trị ngoài allowlist | Enum và resource policy | Chọn environment hoặc registry lạ | Bị từ chối và ghi policy decision |
| Fan-out quá lớn | Array cardinality và job limit | Gửi danh sách vượt số phần tử | Không tạo job ngoài giới hạn |
| Shell injection | Truyền qua biến/argument và allowlist | Gửi ký tự shell trong sandbox | Không thực thi lệnh phụ; request bị từ chối |
| Path traversal | Resolve path và kiểm tra root | Gửi đường dẫn thoát thư mục | Không đọc hoặc ghi ngoài root |
| URL không được phép | Host/scheme allowlist và egress policy | Gửi endpoint ngoài danh sách | Request bị chặn |
| Trường thừa | Strict schema | Thêm field không khai báo | Request bị từ chối hoặc xử lý theo version rõ ràng |
| Dữ liệu thay đổi giữa job | Kiểm tra schema và digest | Thay artifact/output thử nghiệm | Job tiêu thụ từ chối dữ liệu sai |
| Caller không có quyền | Authorization tại service đích | Dùng giá trị hợp lệ nhưng principal không được phép | Hành động bị từ chối |

### 9.3. Fuzzing và property-based testing

Fuzzing có thể tạo nhiều biến thể đầu vào để tìm lỗi parser, validator và logic chuyển đổi. Property-based testing kiểm tra các thuộc tính phải luôn đúng, ví dụ:

- Giá trị được chấp nhận luôn nằm trong miền cho phép.
- Giá trị vượt giới hạn không tạo job.
- Chuẩn hóa không làm hai resource khác nhau bị nhập làm một ngoài chủ đích.
- Parse rồi serialize không làm thay đổi ý nghĩa.
- Input không thể thay đổi executable hoặc option ngoài allowlist.
- Validation không làm lộ secret trong log.

Giới hạn thời gian và kích thước của test. Fuzzing chỉ chạy trên môi trường kiểm thử, không tạo tải lên runner hoặc API production.

### 9.4. Kiểm thử tích hợp qua toàn chuỗi

Unit test của validator chưa đủ. Thử một request từ đầu đến cuối:

1. Gửi event hoặc tham số thử nghiệm.
2. Xác thực nguồn.
3. Kiểm tra schema và giới hạn.
4. Xác minh workflow nhận đúng kiểu.
5. Xác minh job con không nhận dữ liệu ngoài hợp đồng.
6. Kiểm tra script hoặc action dùng giá trị an toàn.
7. Xác minh service đích kiểm tra quyền và resource.
8. Kiểm tra log và audit.
9. Xác nhận dữ liệu không hợp lệ không tạo artifact hoặc deployment.

Thực hiện trong sandbox với token có quyền tối thiểu và dữ liệu giả. Đặt trần số job, request và thời gian.

## 10. Quy trình triển khai kiểm soát đầu vào

Có thể áp dụng theo các bước sau:

| Bước | Công việc | Đầu ra |
|---|---|---|
| 1. Khảo sát | Liệt kê nguồn input và nơi tiêu thụ | Input inventory và data flow |
| 2. Phân loại | Xác định mức tin cậy và tác động | Threat notes cho từng trường |
| 3. Thiết kế | Chọn kiểu, length, cardinality và allowlist | Schema có version |
| 4. Thực thi | Đặt validator ở receiver, workflow và service | Validation logic và policy |
| 5. Tích hợp | Truyền dữ liệu có cấu trúc, tránh injection | Workflow và script an toàn |
| 6. Kiểm thử | Boundary test, negative test và integration test | Kết quả kiểm chứng |
| 7. Quan sát | Log quyết định, theo dõi lỗi và drift | Audit evidence và metric |
| 8. Duy trì | Rà soát schema, alias và consumer | Version và migration policy |

### 10.1. Quản lý phiên bản schema

Khi schema thay đổi:

- Gắn version cho hợp đồng nếu consumer có thể phát hành độc lập.
- Phân loại thay đổi tương thích và breaking.
- Không âm thầm đổi kiểu hoặc miền giá trị.
- Công bố default và alias được hỗ trợ.
- Kiểm thử consumer đại diện.
- Có thời hạn loại bỏ trường cũ.
- Ghi lại schema version trong log hoặc metadata run.

Thay đổi giới hạn cũng có thể phá vỡ consumer. Ví dụ, giảm max length có thể khiến release note hợp lệ trước đây bị từ chối. Thay đổi allowlist có thể làm pipeline của một nhóm không chạy được. Cần đánh giá tác động và thông báo trước khi enforce.

### 10.2. Xử lý ngoại lệ

Nếu một consumer cần giá trị ngoài giới hạn chung, không nới rộng schema toàn tổ chức mà không đánh giá. Ngoại lệ cần:

- Trường và consumer cụ thể.
- Lý do.
- Giới hạn thay thế.
- Rủi ro và biện pháp bù trừ.
- Người phê duyệt.
- Ngày hết hạn.
- Bằng chứng audit.

Ngoại lệ không được mở rộng quyền hoặc resource scope ngoài nhu cầu. Tự động kiểm tra thời hạn để tránh ngoại lệ trở thành hành vi mặc định.

## 11. Những sai lầm thường gặp

**Chỉ kiểm tra tham số có tồn tại.** Trường có giá trị vẫn có thể sai kiểu, quá dài hoặc ngoài phạm vi. Dùng schema và giới hạn cụ thể.

**Dùng chuỗi cho mọi trường.** Chuỗi làm mất thông tin kiểu và dễ tạo conversion mơ hồ. Dùng boolean, integer, enum, array và object khi phù hợp.

**Tin vào choice list của giao diện.** Request API hoặc caller khác có thể gửi giá trị khác. Validate lại tại receiver và service đích.

**Chỉ dùng regex.** Chuỗi đúng pattern chưa chắc tồn tại hoặc được phép. Kết hợp kiểm tra cú pháp, nghiệp vụ và authorization.

**Cắt ngắn dữ liệu vượt giới hạn.** Có thể gây collision hoặc thay đổi ý nghĩa. Từ chối và yêu cầu gửi lại giá trị đúng.

**Quote shell nhưng không kiểm tra option.** Chương trình đích vẫn có thể diễn giải chuỗi bắt đầu bằng dấu gạch ngang thành option. Dùng allowlist và API đối số an toàn.

**Kiểm tra path bằng cách tìm chuỗi `../`.** Không xử lý được mọi dạng encoding, separator và symlink. Resolve path bằng thư viện nền tảng rồi kiểm tra root.

**Tin output của job trước.** Output có thể bị ảnh hưởng bởi mã không tin cậy hoặc artifact bị thay đổi. Xác minh schema, nguồn và digest tại nơi tiêu thụ.

**Dùng default nhạy cảm.** Default production hoặc quyền ghi có thể khiến thiếu input dẫn tới hành động nguy hiểm. Yêu cầu lựa chọn tường minh và authorization.

**Ghi toàn bộ payload để debug.** Payload có thể chứa secret hoặc dữ liệu nhạy cảm. Log request ID, tên trường và loại lỗi thay vì giá trị bí mật.

**Validate một lần ở đầu pipeline.** Dữ liệu có thể bị chuyển đổi hoặc thay đổi qua các job. Kiểm tra tại ranh giới sử dụng và tại service có quyền.

## 12. Danh sách tự kiểm tra

Trước khi cho pipeline sử dụng một tham số đầu vào, hãy xác nhận:

- [ ] Đã xác định nguồn tạo dữ liệu và principal có thể kiểm soát nó.
- [ ] Đã phân biệt xác thực nguồn, schema, ngữ nghĩa và authorization.
- [ ] Mỗi trường có kiểu, required/optional, default và mục đích rõ ràng.
- [ ] Chuỗi có giới hạn độ dài theo ký tự và/hoặc byte phù hợp.
- [ ] Payload có giới hạn tổng kích thước, độ sâu và số trường.
- [ ] Array có giới hạn cardinality, kiểu phần tử và quy tắc trùng lặp.
- [ ] Số có miền giá trị, kiểm tra overflow và từ chối NaN/Infinity khi phù hợp.
- [ ] Lựa chọn hữu hạn dùng enum hoặc allowlist.
- [ ] Giá trị đúng cú pháp được kiểm tra thêm với nguồn chuẩn và policy.
- [ ] Trường không khai báo được xử lý theo schema version rõ ràng.
- [ ] Chuẩn hóa dữ liệu được định nghĩa và thực hiện nhất quán.
- [ ] Input không được ghép trực tiếp vào shell, YAML, JSON hoặc template.
- [ ] Path được resolve và xác minh nằm trong thư mục gốc được phép.
- [ ] URL và endpoint bị giới hạn theo scheme, host và network policy.
- [ ] Secret được lấy qua secret manager và authorization riêng.
- [ ] Job có quyền cao và service đích kiểm tra lại caller, resource và scope.
- [ ] Output giữa các job được xác minh schema và digest khi cần.
- [ ] Có boundary test, negative test và integration test.
- [ ] Log ghi quyết định validation nhưng không tiết lộ secret.
- [ ] Schema có version, owner và quy trình thay đổi hoặc ngoại lệ.

## Kết luận

Giới hạn kiểu, độ dài và tập giá trị biến dữ liệu đầu vào thành một hợp đồng có thể kiểm tra. Kiểu dữ liệu ngăn conversion mơ hồ; giới hạn kích thước và cardinality bảo vệ tài nguyên; enum và allowlist thu hẹp lựa chọn; kiểm tra ngữ nghĩa và authorization bảo đảm giá trị phù hợp với resource và caller. Dữ liệu cần được truyền an toàn qua workflow, job và service, sau đó xác minh lại tại nơi thực hiện hành động nhạy cảm. Khi schema, boundary test và audit được duy trì theo phiên bản, pipeline có thể xử lý đầu vào một cách dự đoán được và giảm nguy cơ injection, vượt quyền hoặc gián đoạn do dữ liệu không hợp lệ.

