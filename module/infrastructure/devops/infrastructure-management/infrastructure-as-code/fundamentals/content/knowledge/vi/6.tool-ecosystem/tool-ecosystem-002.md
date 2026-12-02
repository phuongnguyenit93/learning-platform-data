# Công cụ độc lập với nhà cung cấp và công cụ gắn với một nền tảng

Hệ sinh thái Infrastructure as Code (IaC) có nhiều nhóm công cụ. Một số công cụ được thiết kế để quản lý hạ tầng trên nhiều nhà cung cấp hoặc nhiều nền tảng; một số khác tập trung sâu vào dịch vụ của một nhà cung cấp cụ thể. Lựa chọn giữa hai hướng ảnh hưởng đến cách tổ chức mã, khả năng tái sử dụng, mức độ tận dụng dịch vụ nền tảng, kỹ năng đội ngũ và chi phí vận hành lâu dài.

**Công cụ độc lập với nhà cung cấp (vendor-neutral hoặc multi-provider)** thường cung cấp một quy trình và mô hình làm việc chung để kết nối nhiều nền tảng. **Công cụ gắn với một nền tảng (vendor-specific hoặc cloud-native)** được xây dựng để mô tả, triển khai hoặc vận hành tài nguyên theo mô hình và dịch vụ của một hệ sinh thái cụ thể. Hai nhóm đều có giá trị. Công cụ đa nền tảng có thể hỗ trợ tính nhất quán và lựa chọn kiến trúc; công cụ bản địa thường cung cấp khả năng tích hợp sâu và tiếp cận tính năng mới của nền tảng.

Không nên chỉ dựa vào tên sản phẩm để kết luận một công cụ có thể di chuyển cấu hình dễ dàng giữa các nhà cung cấp. Cần xem xét cả ngôn ngữ, provider, tài nguyên được hỗ trợ, state, dịch vụ đặc thù và quy trình vận hành.

## 1. Hai hướng tiếp cận trong hệ sinh thái IaC

### Công cụ độc lập với nhà cung cấp

Công cụ độc lập với nhà cung cấp hướng đến một giao diện, ngôn ngữ hoặc quy trình chung để quản lý nhiều nền tảng. Công cụ thường kết nối đến các API khác nhau thông qua provider, plugin, module hoặc bộ tích hợp.

Một số ví dụ tiêu biểu:

- **Terraform và OpenTofu:** sử dụng cấu hình khai báo và provider để quản lý nhiều loại nền tảng, dịch vụ đám mây và hệ thống bên ngoài.
- **Pulumi:** cho phép mô tả hạ tầng bằng các ngôn ngữ lập trình phổ biến và cung cấp hệ sinh thái provider cho nhiều nền tảng.
- **Ansible:** tự động hóa cấu hình và thao tác vận hành trên nhiều hệ điều hành, thiết bị mạng, dịch vụ đám mây và hệ thống khác. Ansible thường được dùng cùng IaC để cấu hình hệ thống sau khi tài nguyên được cấp phát.
- **Các công cụ quản lý cấu hình như Chef hoặc Puppet:** tập trung duy trì trạng thái cấu hình phần mềm và hệ điều hành trên nhiều máy hoặc môi trường.

Các công cụ này giúp đội ngũ có thể dùng chung một số quy trình, kỹ năng và cách tổ chức mã. Tuy nhiên, mức độ độc lập khác nhau. Một công cụ có thể hỗ trợ nhiều nền tảng nhưng một module cụ thể vẫn phụ thuộc vào dịch vụ của một nhà cung cấp.

### Công cụ gắn với một nền tảng

Công cụ gắn với một nền tảng được thiết kế để làm việc trực tiếp với mô hình tài nguyên, API, danh tính và dịch vụ của một hệ sinh thái. Ví dụ:

- **AWS CloudFormation:** mô tả và triển khai tài nguyên trong AWS bằng template.
- **AWS Cloud Development Kit (CDK):** cho phép định nghĩa hạ tầng AWS bằng ngôn ngữ lập trình; ứng dụng được tổng hợp thành template CloudFormation để triển khai.
- **Azure Resource Manager (ARM) và Bicep:** mô tả và triển khai tài nguyên trên Azure; Bicep cung cấp cú pháp khai báo cấp cao và được biên dịch thành template ARM.
- **Các công cụ cấu hình và quản trị bản địa của từng nền tảng:** có thể tích hợp sâu với danh tính, chính sách, giám sát, mạng và dịch vụ quản lý của hệ sinh thái đó.

Do được thiết kế quanh một nền tảng, công cụ bản địa thường thể hiện dịch vụ và thuộc tính của nền tảng đó một cách trực tiếp. Nhóm có thể dùng các tính năng mới mà không phải chờ một provider bên ngoài bổ sung hỗ trợ. Đổi lại, mã và quy trình có thể gắn chặt với API, cấu trúc tài nguyên và mô hình quyền của nền tảng.

## 2. So sánh hai nhóm công cụ

| Tiêu chí | Độc lập với nhà cung cấp | Gắn với một nền tảng |
|---|---|---|
| Phạm vi | Nhiều provider hoặc nhiều môi trường | Một hệ sinh thái cụ thể |
| Mô hình làm việc | Quy trình và ngôn ngữ chung qua provider/plugin | Gắn với mô hình tài nguyên và API bản địa |
| Tính năng đặc thù | Phụ thuộc mức hỗ trợ của provider hoặc plugin | Thường tiếp cận trực tiếp tính năng của nền tảng |
| Khả năng tái sử dụng | Có thể chia sẻ module và quy trình giữa các nền tảng, nếu thiết kế phù hợp | Tái sử dụng tốt trong cùng hệ sinh thái |
| Tính di động | Có thể giảm phụ thuộc ở một số lớp; không tự động chuyển đổi mọi tài nguyên | Thường cần chuyển đổi mã và thiết kế khi đổi nền tảng |
| Tích hợp | Có thể cần cấu hình provider và tích hợp bổ sung | Thường tích hợp sâu với IAM, policy, log và dịch vụ quản trị bản địa |
| Kỹ năng | Có thể tập trung vào một công cụ chung và kiến thức provider | Cần hiểu sâu dịch vụ, công cụ và mô hình của nền tảng |
| Vận hành | Có thể cần quản lý provider, plugin, state và vòng đời phiên bản | Thường đi cùng dịch vụ quản lý và quy trình của nền tảng |

Không có nhóm nào luôn tốt hơn. Một tổ chức dùng duy nhất một cloud và tận dụng nhiều dịch vụ đặc thù có thể thu được lợi ích lớn từ công cụ bản địa. Một tổ chức có nhiều cloud, trung tâm dữ liệu riêng hoặc nhiều hệ thống bên ngoài có thể ưu tiên công cụ đa provider để thống nhất quy trình quản lý.

## 3. Độc lập với nhà cung cấp không đồng nghĩa với khả năng di chuyển tuyệt đối

Đây là điểm cần hiểu rõ khi đánh giá công cụ đa nền tảng. Công cụ có thể cung cấp cùng một ngôn ngữ và cách chạy lệnh, nhưng mỗi provider vẫn cần biểu diễn các API và đặc tính riêng.

Ví dụ, Terraform có thể quản lý tài nguyên AWS và Azure trong cùng hệ sinh thái công cụ. Tuy nhiên, loại tài nguyên và thuộc tính vẫn mang tên và ngữ nghĩa riêng của từng provider:

```hcl
resource "aws_s3_bucket" "artifacts" {
  bucket = "team-artifacts-example"
}
```

```hcl
resource "azurerm_storage_account" "artifacts" {
  name                     = "teamartifactsexample"
  resource_group_name      = var.resource_group_name
  location                 = var.location
  account_tier             = "Standard"
  account_replication_type = "LRS"
}
```

Hai đoạn mã là trích đoạn minh họa; cấu hình provider, xác thực và các biến đầu vào cần thiết được lược bỏ.

Hai đoạn mã dùng cùng ngôn ngữ cấu hình, nhưng mô hình lưu trữ, thuộc tính, định danh và hành vi của tài nguyên khác nhau. Việc chuyển một bucket S3 thành storage account không chỉ là đổi tên resource; nhóm cần đánh giá lại mã hóa, quyền, vòng đời, chính sách lưu trữ, khả năng truy cập và cách ứng dụng sử dụng dữ liệu.

Tính di động có nhiều lớp:

1. **Tính di động của quy trình:** các bước kiểm tra, rà soát, phê duyệt và triển khai có thể được dùng chung.
2. **Tính di động của cấu trúc mã:** module, quy ước đặt tên, biến đầu vào và cách tổ chức thư mục có thể được tái sử dụng.
3. **Tính di động của tài nguyên:** tài nguyên ở nền tảng này có thể được thay bằng dịch vụ tương đương ở nền tảng khác hay không.
4. **Tính di động của dữ liệu và trạng thái:** dữ liệu, định danh, state và quan hệ phụ thuộc có thể được chuyển đổi an toàn hay không.
5. **Tính di động về vận hành:** giám sát, sao lưu, IAM, mạng, xử lý sự cố và kỹ năng đội ngũ có thể chuyển theo hay cần thiết kế lại.

Một công cụ đa provider có thể giúp hai lớp đầu dễ tái sử dụng hơn. Các lớp còn lại vẫn cần đánh giá và thiết kế riêng. Không nên hứa hẹn khả năng chuyển đổi cloud chỉ vì cả hai môi trường đều được quản lý bằng một công cụ.

## 4. Provider, module và phần phụ thuộc nền tảng

Trong công cụ đa provider, **provider** là thành phần kết nối công cụ với API và mô hình tài nguyên của một nền tảng. Provider xác định những loại tài nguyên, data source, thuộc tính và thao tác mà công cụ có thể sử dụng.

**Module** đóng gói một nhóm cấu hình và giao diện đầu vào/đầu ra. Module có thể ở các mức trừu tượng khác nhau:

- Module dùng chung chỉ xử lý các khái niệm tương đối phổ biến, chẳng hạn quy ước nhãn, tên môi trường hoặc cấu trúc đầu vào.
- Module dành cho một provider quản lý tài nguyên cụ thể, chẳng hạn mạng, máy ảo hoặc kho lưu trữ của nền tảng đó.
- Module cấp cao có thể kết hợp nhiều module provider để triển khai một dịch vụ ứng dụng hoàn chỉnh.

Không nên che giấu khác biệt giữa các nền tảng chỉ để tạo một giao diện giống nhau. Ví dụ, mô hình mạng, chính sách danh tính, cân bằng tải và lưu trữ có thể khác nhau đáng kể. Nếu module chung có hàng chục cờ để xử lý ngoại lệ của từng provider, abstraction có thể đã trở nên khó sử dụng hơn việc gọi module riêng của từng nền tảng.

Một cấu trúc thực tế có thể giữ phần dùng chung ở lớp giao diện và quy trình, còn phần triển khai tài nguyên nằm trong module theo provider:

```text
infrastructure/
  modules/
    naming-and-tags/
    aws-network/
    aws-application/
    azure-network/
    azure-application/
  environments/
    aws-production/
    azure-production/
```

Đây chỉ là một cách tổ chức minh họa. Cấu trúc thực tế nên phản ánh ranh giới quyền sở hữu, vòng đời tài nguyên và cách nhóm triển khai. Một module có thể được tái sử dụng trong cùng provider mà không cần ép nó thành module đa cloud.

## 5. Ưu điểm và giới hạn của công cụ độc lập với nhà cung cấp

### Lợi ích

- **Quy trình thống nhất:** nhóm có thể chuẩn hóa cách định dạng, xác thực, tạo plan, rà soát, áp dụng và theo dõi thay đổi.
- **Giảm trùng lặp kiến thức công cụ:** kỹ sư có thể học một mô hình cấu hình và áp dụng cho nhiều provider, đồng thời vẫn cần hiểu dịch vụ cụ thể.
- **Tái sử dụng có chọn lọc:** module, quy ước và pipeline có thể được chia sẻ giữa các môi trường tương tự.
- **Linh hoạt kiến trúc:** tổ chức có thể quản lý cloud, hạ tầng tại chỗ và một số dịch vụ bên ngoài trong cùng một quy trình.
- **Tách biệt quy trình khỏi nền tảng:** chính sách review, kiểm thử và quản lý thay đổi có thể giữ nhất quán ngay cả khi một số tài nguyên được triển khai trên nền tảng khác.

### Giới hạn

- **Độ trễ hỗ trợ tính năng:** provider hoặc plugin có thể chưa hỗ trợ ngay một API hay thuộc tính mới.
- **Khác biệt ngữ nghĩa:** cùng một thuộc tính có tên tương tự ở hai provider chưa chắc có hành vi giống nhau.
- **State gắn với provider:** state có thể lưu định danh và dữ liệu riêng của tài nguyên. Đổi provider hoặc công cụ thường cần quy trình import, di chuyển hoặc tạo lại có kiểm soát.
- **Abstraction bị rò rỉ:** người dùng vẫn phải hiểu quota, vùng, IAM, mạng, mã hóa và giới hạn của từng nền tảng.
- **Quản lý phiên bản:** cần theo dõi phiên bản công cụ, provider, module và tương thích giữa chúng.
- **Phụ thuộc vào hệ sinh thái:** provider cộng đồng hoặc bên thứ ba có thể có mức độ bảo trì, chất lượng và hỗ trợ khác nhau.

## 6. Ưu điểm và giới hạn của công cụ gắn với một nền tảng

### Lợi ích

- **Tích hợp sâu:** thường làm việc trực tiếp với dịch vụ, danh tính, chính sách và hệ thống giám sát của nền tảng.
- **Tiếp cận tính năng bản địa:** có thể hỗ trợ dịch vụ hoặc thuộc tính mới mà không cần chờ provider bên ngoài.
- **Tài liệu và hỗ trợ tập trung:** nhà cung cấp thường cung cấp hướng dẫn, ví dụ và kênh hỗ trợ cho công cụ trong hệ sinh thái của họ.
- **Thể hiện ngữ nghĩa chính xác:** cấu hình có thể dùng trực tiếp khái niệm của nền tảng, giảm lớp ánh xạ trung gian.
- **Tích hợp vận hành:** thuận tiện khi danh tính triển khai, kiểm toán, policy và quy trình phát hành đã dựa trên nền tảng đó.

### Giới hạn

- **Phụ thuộc nền tảng:** mã và kỹ năng có thể khó chuyển sang nhà cung cấp khác.
- **Quy trình không đồng nhất:** nếu tổ chức dùng nhiều cloud, mỗi nhóm có thể phải duy trì cách viết, kiểm tra và triển khai khác nhau.
- **Khó chia sẻ module:** module dùng dịch vụ đặc thù thường không thể dùng nguyên trạng ở nền tảng khác.
- **Rủi ro tập trung:** thay đổi về giá, chính sách, dịch vụ hoặc chiến lược của nhà cung cấp có thể ảnh hưởng rộng đến hệ thống.
- **Phân mảnh công cụ:** tổ chức có thể phải quản lý nhiều ngôn ngữ, pipeline và mô hình state nếu dùng công cụ bản địa ở nhiều nền tảng.

## 7. Kết hợp hai nhóm trong một kiến trúc

Nhiều tổ chức không cần chọn duy nhất một nhóm công cụ. Một kiến trúc kết hợp có thể dùng công cụ đa provider cho quy trình và tài nguyên chung, đồng thời dùng công cụ bản địa cho những dịch vụ cần tích hợp sâu.

Ví dụ, một doanh nghiệp vận hành ứng dụng trên AWS và Azure có thể:

1. Dùng một công cụ đa provider để quản lý một số tài nguyên nền tảng, nhãn, quy ước và quy trình plan/apply.
2. Dùng module AWS riêng cho dịch vụ AWS và module Azure riêng cho dịch vụ Azure.
3. Dùng công cụ bản địa khi cần cấu hình một tính năng mới hoặc dịch vụ có mô hình đặc thù.
4. Dùng pipeline chung để kiểm tra, quét bảo mật, yêu cầu review và lưu nhật ký triển khai.
5. Dùng state backend và danh tính triển khai tách biệt theo môi trường hoặc phạm vi quản lý để giới hạn tác động.

```mermaid
flowchart TD
    A[Mã nguồn IaC và cấu hình] --> B[Pipeline chung]
    B --> C[Kiểm tra, policy và plan]
    C --> D{Chọn phạm vi triển khai}
    D --> E[Module đa provider]
    D --> F[Công cụ bản địa AWS]
    D --> G[Công cụ bản địa Azure]
    E --> H[Hạ tầng đích]
    F --> H
    G --> H
    H --> I[Xác minh, log và giám sát]
```

Điều quan trọng là xác định rõ công cụ nào sở hữu vòng đời của từng tài nguyên. Không nên để hai công cụ cùng quản lý một tài nguyên theo hai định nghĩa độc lập vì có thể gây xung đột, drift hoặc ghi đè thay đổi của nhau. Nếu cần chuyển quyền quản lý từ công cụ này sang công cụ khác, phải lập kế hoạch về state, import, định danh, quyền và thời điểm bàn giao.

## 8. Tiêu chí lựa chọn công cụ

Trước khi chọn công cụ, hãy xác định yêu cầu của tổ chức và đặc điểm của hạ tầng.

| Tiêu chí | Câu hỏi cần trả lời |
|---|---|
| Phạm vi nền tảng | Hạ tầng nằm trên một cloud, nhiều cloud, on-premises hay kết hợp? |
| Dịch vụ cần quản lý | Có cần dịch vụ đặc thù, API mới hoặc tài nguyên ít phổ biến không? |
| Tính di động | Cần chia sẻ quy trình, module hay thực sự cần khả năng thay thế nền tảng? |
| State và vòng đời | State được lưu ở đâu, khóa ra sao, sao lưu và khôi phục thế nào? |
| Bảo mật và quản trị | Công cụ tích hợp thế nào với IAM, secrets, policy, kiểm toán và phê duyệt? |
| Hệ sinh thái | Provider/module có được duy trì, có tài liệu, hỗ trợ và cộng đồng phù hợp không? |
| Kỹ năng đội ngũ | Nhóm đã biết ngôn ngữ, công cụ và mô hình vận hành nào? |
| CI/CD | Có thể tích hợp vào pipeline hiện tại và kiểm soát quyền triển khai không? |
| Chi phí vòng đời | Chi phí đào tạo, vận hành, hỗ trợ, nâng cấp và chuyển đổi là bao nhiêu? |

Một cách đánh giá thực tế là chọn một workload đại diện và thử triển khai trên môi trường không quan trọng. Hãy kiểm tra từ lúc viết mã đến khi xóa hoặc bàn giao tài nguyên: độ rõ ràng của cấu hình, chất lượng plan, thời gian triển khai, cách xử lý lỗi, state, quyền truy cập và khả năng khôi phục. Thử nghiệm cần bao gồm cả trường hợp thay đổi thuộc tính và phát hiện drift, không chỉ một lần tạo mới thành công.

## 9. Ví dụ lựa chọn theo tình huống

**Tình huống A: tổ chức chỉ dùng một cloud.** Nếu hạ tầng chủ yếu dùng dịch vụ bản địa và đội ngũ cần khai thác nhanh tính năng mới, công cụ native có thể là lựa chọn phù hợp. Công cụ đa provider vẫn có giá trị nếu tổ chức muốn chuẩn hóa quy trình hoặc quản lý thêm các hệ thống bên ngoài.

**Tình huống B: tổ chức có nhiều cloud.** Công cụ đa provider có thể tạo một cách làm chung cho các bước quản lý thay đổi. Tuy nhiên, nên giữ module theo từng provider khi mô hình mạng, IAM, lưu trữ hoặc dịch vụ khác nhau. Chỉ trừu tượng hóa các khái niệm thật sự tương đồng.

**Tình huống C: cần cấu hình hệ điều hành sau khi cấp phát.** Công cụ IaC cấp phát máy ảo, mạng và lưu trữ; công cụ quản lý cấu hình như Ansible thiết lập gói phần mềm, dịch vụ và tệp cấu hình. Pipeline điều phối thứ tự, quyền và kiểm tra sau triển khai. Đây là ví dụ phối hợp công cụ theo trách nhiệm, không phải chọn một công cụ thay thế tất cả.

**Tình huống D: cần dùng dịch vụ đặc thù mới ra mắt.** Nếu provider đa nền tảng chưa hỗ trợ đầy đủ, công cụ bản địa hoặc API trực tiếp có thể đáp ứng sớm hơn. Nhóm cần đánh giá cách quản lý vòng đời và tránh để tài nguyên bị quản lý song song bởi nhiều công cụ. Khi provider bổ sung hỗ trợ, có thể xem xét chuyển đổi qua một kế hoạch riêng.

## 10. Nguyên tắc quản lý hệ sinh thái công cụ

- Chọn công cụ dựa trên yêu cầu hạ tầng, vận hành và năng lực đội ngũ, không chỉ dựa vào mức độ phổ biến.
- Phân biệt tính di động của quy trình với khả năng di chuyển tài nguyên và dữ liệu.
- Kiểm tra mức hỗ trợ thực tế của provider cho các thuộc tính và API cần dùng.
- Khóa và rà soát phiên bản công cụ, provider, plugin và module.
- Quản lý state, quyền truy cập và bí mật như các thành phần quan trọng của hệ thống.
- Xác định một chủ thể quản lý vòng đời cho mỗi tài nguyên để tránh xung đột giữa công cụ.
- Dùng công cụ bản địa khi cần khả năng tích hợp hoặc tính năng đặc thù; dùng công cụ đa provider khi lợi ích chuẩn hóa và phạm vi quản lý thực sự rõ ràng.
- Thử nghiệm quy trình đầy đủ, gồm plan, apply, thay đổi, drift, khôi phục và bàn giao.

Hệ sinh thái IaC hiệu quả thường gồm nhiều thành phần có trách nhiệm rõ ràng. Công cụ độc lập với nhà cung cấp giúp chuẩn hóa một số cách làm và kết nối nhiều nền tảng; công cụ bản địa giúp khai thác sâu dịch vụ của một hệ sinh thái. Khi lựa chọn có chủ đích, tổ chức có thể cân bằng giữa tính nhất quán, khả năng mở rộng, mức độ tích hợp và chi phí phụ thuộc nền tảng.
