# Thuộc tính đầu vào, thuộc tính được tính toán và giá trị chỉ biết khi chạy

Trong Infrastructure as Code (IaC), một tài nguyên được mô tả bằng các thuộc tính. Có thuộc tính do người viết cấu hình để thể hiện trạng thái mong muốn; có thuộc tính do công cụ hoặc nhà cung cấp hạ tầng tạo ra và trả về; cũng có giá trị chỉ xác định được khi tài nguyên thực sự được tạo hoặc cập nhật. Phân biệt đúng các loại giá trị này giúp đọc kế hoạch thay đổi, khai báo quan hệ giữa tài nguyên và thiết kế đầu ra đáng tin cậy.

Trong module `DEVOPS_IAC_FUNDAMENTALS`, mô hình thuộc tính là một phần của cách mô tả trạng thái hạ tầng mong muốn, quản lý phụ thuộc và state. Khi hiểu dữ liệu nào cần cung cấp, dữ liệu nào được hệ thống tính toán và dữ liệu nào chưa thể biết ở thời điểm lập kế hoạch, người vận hành có thể xây dựng cấu hình có thể tái tạo và kiểm tra qua quy trình CI/CD.

## 1. Tài nguyên và thuộc tính

**Tài nguyên (resource)** đại diện cho một thành phần hạ tầng hoặc một đối tượng được công cụ IaC quản lý, chẳng hạn mạng, mạng con, máy ảo, cơ sở dữ liệu, quy tắc tường lửa hay bản ghi DNS. Một tài nguyên thường có:

- **Loại tài nguyên:** xác định công cụ hoặc provider nào chịu trách nhiệm quản lý đối tượng đó.
- **Định danh trong mã:** tên logic để tham chiếu tài nguyên từ những phần cấu hình khác.
- **Thuộc tính:** mô tả cấu hình, trạng thái hoặc thông tin mà tài nguyên cung cấp.

Ví dụ, một tài nguyên máy ảo có thể có các thuộc tính như loại máy, vùng triển khai, kích thước đĩa, subnet, ID, địa chỉ IP và trạng thái vận hành. Một số thuộc tính là lựa chọn của người khai báo; một số được nền tảng quyết định sau khi cấp phát.

Tên gọi và cách phân loại thuộc tính phụ thuộc vào công cụ IaC và schema của provider. Dù cú pháp khác nhau, có thể bắt đầu bằng ba câu hỏi:

1. Giá trị này có phải do người khai báo cung cấp để mô tả cấu hình mong muốn không?
2. Giá trị này có được provider hoặc nền tảng tính toán, cấp phát hay trả về không?
3. Công cụ có thể biết giá trị này khi lập kế hoạch, hay chỉ biết sau khi thao tác với hạ tầng?

## 2. Thuộc tính đầu vào: giá trị người khai báo cung cấp

**Thuộc tính đầu vào** (input/configurable attribute, thường được gọi là argument trong một số công cụ) là giá trị được cấu hình để yêu cầu tài nguyên có hành vi hoặc trạng thái nhất định. Chúng thể hiện ý định của người vận hành.

Ví dụ về thuộc tính đầu vào:

- CIDR của mạng hoặc mạng con;
- vùng triển khai;
- loại máy ảo và dung lượng đĩa;
- số lượng bản sao;
- cổng và giao thức được phép trong quy tắc tường lửa;
- tên, nhãn và các tùy chọn cấu hình khác.

Giá trị đầu vào có thể được viết trực tiếp trong khối tài nguyên, lấy từ biến đầu vào, tệp cấu hình theo môi trường hoặc đầu ra của tài nguyên khác. Dùng biến giúp tách giá trị thay đổi theo môi trường khỏi cấu trúc tài nguyên. Ví dụ, cùng một định nghĩa có thể nhận CIDR khác nhau ở môi trường thử nghiệm và sản xuất.

Một schema tài nguyên có thể quy định thuộc tính đầu vào là:

- **Bắt buộc:** người khai báo phải cung cấp giá trị hợp lệ.
- **Tùy chọn:** người khai báo có thể bỏ qua; provider hoặc công cụ có thể sử dụng giá trị mặc định.
- **Tùy chọn có giá trị mặc định:** nếu không khai báo, hệ thống dùng một giá trị đã xác định theo schema hoặc chính sách của provider.

Không nên nhầm giá trị mặc định với giá trị được tính toán sau khi tạo tài nguyên. Giá trị mặc định thường có thể xác định từ schema hoặc cấu hình trước khi áp dụng; giá trị được cấp phát thường phụ thuộc vào kết quả từ nền tảng.

Ví dụ minh họa theo cú pháp gần HCL:

```hcl
variable "network_cidr" {
  type = string
}

resource "example_network" "main" {
  cidr_block = var.network_cidr # Thuộc tính đầu vào
  environment = "test"          # Thuộc tính đầu vào
}
```

Trong ví dụ, `cidr_block` và `environment` là những giá trị cấu hình mà người viết chủ động cung cấp. `var.network_cidr` lấy giá trị từ biến đầu vào, còn chuỗi `"test"` được khai báo trực tiếp. Tên tài nguyên và cú pháp cụ thể phụ thuộc vào công cụ và provider được sử dụng.

### Kiểm tra đầu vào

Đầu vào cần được kiểm tra trước khi áp dụng để tránh tạo ra hạ tầng không hợp lệ hoặc không an toàn. Các kiểm tra thường gặp gồm:

- kiểu dữ liệu và định dạng;
- miền giá trị, giới hạn số lượng và kích thước;
- CIDR không chồng lấn ngoài dự kiến;
- vùng triển khai có được hỗ trợ hay không;
- tên tài nguyên có tuân thủ quy ước hay không;
- giá trị có phù hợp với môi trường đích hay không.

Kiểm tra kiểu và miền giá trị có thể được thực hiện ở cấp biến hoặc schema. Các quy tắc phụ thuộc môi trường, chính sách tổ chức hay quan hệ giữa nhiều tài nguyên có thể cần bước kiểm tra bổ sung trong pipeline.

## 3. Thuộc tính được tính toán: giá trị do provider hoặc nền tảng trả về

**Thuộc tính được tính toán** (computed attribute) là thông tin mà công cụ IaC nhận được từ provider hoặc nền tảng trong quá trình đọc, tạo hay cập nhật tài nguyên. Người khai báo thường không thể tự quyết định chính xác giá trị cuối cùng của thuộc tính này.

Ví dụ:

- ID duy nhất của mạng hoặc máy ảo;
- địa chỉ IP công cộng được cấp phát động;
- tên DNS do nền tảng tạo;
- endpoint của cơ sở dữ liệu;
- thời điểm tạo hoặc thông tin trạng thái do API trả về;
- mã định danh của một phiên bản tài nguyên.

Giá trị được tính toán phản ánh kết quả thực tế của thao tác với nền tảng. Chẳng hạn, người khai báo có thể yêu cầu tạo một máy ảo trong subnet đã chọn, nhưng ID và địa chỉ IP cụ thể thường chỉ có sau khi nền tảng cấp phát máy ảo.

Trong schema của một số công cụ, thuộc tính có thể được phân loại thành:

| Kiểu thuộc tính | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Required | Phải có giá trị cấu hình | Người khai báo cung cấp giá trị |
| Optional | Có thể cấu hình hoặc bỏ qua | Provider có thể dùng mặc định nếu được hỗ trợ |
| Computed | Provider cung cấp giá trị | Đọc và tham chiếu kết quả do provider trả về |
| Optional + Computed | Người khai báo có thể đặt giá trị; nếu bỏ qua, provider có thể chọn hoặc tính giá trị | Kiểm tra tài liệu schema để biết quy tắc ưu tiên và giá trị mặc định |

Đây là các nhãn thường gặp trong schema kiểu Terraform provider. Công cụ khác có thể dùng thuật ngữ hoặc quy tắc hơi khác; cần dựa vào tài liệu của công cụ và provider thực tế.

### Thuộc tính được tính toán không nhất thiết luôn chưa biết

Từ “computed” mô tả nguồn hoặc cách xác định thuộc tính, không khẳng định rằng giá trị luôn chỉ xuất hiện sau khi áp dụng. Một số giá trị provider có thể suy ra ngay trong giai đoạn lập kế hoạch; một số chỉ có sau khi API tạo tài nguyên trả kết quả; một số khác thay đổi theo trạng thái hiện tại của đối tượng.

Vì vậy, cần phân biệt **loại thuộc tính** với **thời điểm biết giá trị**. Một thuộc tính được tính toán có thể đã biết ở thời điểm lập kế hoạch nếu provider có đủ thông tin, nhưng cũng có thể chưa biết cho đến khi thao tác hoàn tất.

## 4. Giá trị chỉ biết khi chạy

Giá trị chỉ biết khi chạy (value known after apply/run) là giá trị mà công cụ chưa thể xác định cụ thể khi lập kế hoạch, nhưng dự kiến sẽ nhận được khi thực hiện thao tác với tài nguyên hoặc truy vấn nền tảng. Nhiều giá trị như ID, IP động và endpoint thuộc nhóm này.

Ví dụ, khi tạo một mạng mới, công cụ có thể biết trước CIDR được yêu cầu nhưng chưa biết ID do nền tảng cấp. Nếu tài nguyên mạng con tham chiếu ID đó, kế hoạch vẫn có thể thể hiện mối quan hệ phụ thuộc, dù giá trị ID chưa được hiển thị cụ thể.

```hcl
resource "example_network" "main" {
  cidr_block = "10.20.0.0/16"
}

resource "example_subnet" "app" {
  network_id = example_network.main.id # Chưa biết cụ thể trước khi tạo mạng
  cidr_block = "10.20.1.0/24"
}

output "network_id" {
  value = example_network.main.id
}
```

Trong ví dụ minh họa này:

- `cidr_block` là đầu vào đã biết ngay từ cấu hình;
- `example_network.main.id` là thuộc tính do provider trả về và có thể chỉ biết sau khi tạo mạng;
- `network_id` là đầu ra tham chiếu thuộc tính đó, nên cũng có thể chưa có giá trị cụ thể trong kế hoạch;
- việc tham chiếu ID tạo ra quan hệ phụ thuộc: mạng phải được tạo trước khi mạng con có thể sử dụng ID của nó.

### Phân biệt giá trị chưa biết, null và chuỗi rỗng

Ba trạng thái sau có ý nghĩa khác nhau:

| Trạng thái | Ý nghĩa | Ví dụ tình huống |
|---|---|---|
| Chưa biết (unknown) | Công cụ chưa thể xác định giá trị ở thời điểm hiện tại | ID sẽ do API cấp khi tạo tài nguyên |
| `null` | Không có giá trị được cung cấp hoặc giá trị được biểu diễn là không có, theo quy tắc của công cụ | Người dùng bỏ qua một thuộc tính tùy chọn |
| Chuỗi rỗng (`""`) | Một giá trị chuỗi có độ dài bằng không | Cấu hình tên có chủ ý truyền chuỗi rỗng, nếu schema cho phép |

Không nên thay giá trị chưa biết bằng `null`, chuỗi rỗng hay một giá trị giả chỉ để làm kế hoạch trông có vẻ đầy đủ. Làm như vậy có thể thay đổi ý nghĩa cấu hình, che giấu quan hệ phụ thuộc hoặc khiến provider nhận đầu vào sai.

## 5. Giá trị đi qua các giai đoạn của vòng đời IaC

Giá trị thuộc tính được xử lý qua nhiều giai đoạn. Tên giai đoạn có thể khác nhau giữa các công cụ, nhưng luồng phổ biến gồm:

1. **Đọc cấu hình và đầu vào:** công cụ nạp mã, biến, giá trị mặc định và thông tin môi trường.
2. **Kiểm tra và lập kế hoạch:** công cụ xác thực schema, phân tích biểu thức, xây dựng đồ thị phụ thuộc và tính toán thay đổi dự kiến. Giá trị nào có thể xác định từ cấu hình sẽ được hiển thị; giá trị phụ thuộc vào thao tác trong tương lai được đánh dấu chưa biết.
3. **Áp dụng:** công cụ gọi provider theo thứ tự phụ thuộc. Provider tạo hoặc cập nhật tài nguyên và trả về các thuộc tính do nền tảng xác định.
4. **Ghi state:** công cụ lưu mối liên hệ giữa tài nguyên trong mã và đối tượng thực tế, cùng các giá trị thuộc tính đã quan sát được.
5. **Đọc lại hoặc lập kế hoạch lần sau:** công cụ so sánh cấu hình với state và thông tin từ provider để xác định liệu có thay đổi cần thực hiện.

| Giai đoạn | Thuộc tính đầu vào | Thuộc tính được tính toán |
|---|---|---|
| Cấu hình | Được khai báo trực tiếp hoặc lấy từ biến | Thường được tham chiếu, chưa cần gán giá trị |
| Lập kế hoạch | Được kiểm tra và thường đã có giá trị | Có thể đã biết hoặc được đánh dấu chưa biết |
| Áp dụng | Được gửi đến provider theo schema | Provider trả về khi có đủ thông tin |
| State | Lưu thông tin về tài nguyên được quản lý theo cơ chế công cụ; cấu hình tiếp tục là căn cứ để đối chiếu | Lưu các giá trị thực tế được quan sát để tham chiếu về sau |

State rất quan trọng vì nó giúp công cụ liên kết định nghĩa logic trong mã với tài nguyên thật và các giá trị provider trả về. State có thể chứa thông tin nhạy cảm; cần lưu trữ, phân quyền, mã hóa và khóa thao tác đồng thời theo hướng dẫn của công cụ. Không chỉnh sửa thủ công các giá trị computed trong state để ép kết quả triển khai.

## 6. Giá trị chưa biết và đồ thị phụ thuộc

Khi một tài nguyên sử dụng thuộc tính của tài nguyên khác, công cụ có thể suy ra quan hệ phụ thuộc từ tham chiếu đó. Ví dụ, mạng con dùng ID của mạng; máy ảo dùng ID của mạng con; bộ cân bằng tải tham chiếu nhóm máy chủ.

Giá trị chưa biết không làm mất đi quan hệ phụ thuộc. Công cụ có thể biết rằng tài nguyên B cần kết quả từ tài nguyên A, dù chưa biết giá trị cụ thể sẽ được trả về. Khi áp dụng, công cụ thực hiện A trước, nhận giá trị đầu ra rồi chuyển giá trị đó cho B.

Một chuỗi phụ thuộc đơn giản:

```mermaid
flowchart TD
    A[Định nghĩa mạng] --> B[Provider tạo mạng và trả network ID]
    B --> C[Tạo mạng con bằng network ID]
    C --> D[Tạo máy ảo trong mạng con]
    D --> E[Provider trả ID và địa chỉ máy ảo]
    E --> F[Đầu ra hoặc cấu hình dịch vụ sử dụng địa chỉ]
```

Khai báo tham chiếu trực tiếp thường giúp công cụ tạo phụ thuộc ngầm. Chỉ nên khai báo phụ thuộc tường minh khi có quan hệ thứ tự thực sự nhưng không được biểu đạt qua một giá trị tham chiếu. Thêm phụ thuộc không cần thiết có thể làm giảm khả năng thực thi song song và khiến kế hoạch khó hiểu.

Nếu một giá trị chưa biết được truyền đến thuộc tính bắt buộc của tài nguyên khác, công cụ thường có thể giữ giá trị đó ở trạng thái chưa biết và hoàn thiện khi áp dụng. Tuy nhiên, một số thao tác hoặc provider cần giá trị cụ thể ngay trong giai đoạn lập kế hoạch, chẳng hạn để xác định tập đối tượng cần tạo hoặc truy vấn. Khi đó, kế hoạch có thể cần đầu vào bổ sung hoặc phải được chia thành các giai đoạn. Hãy đọc thông báo lỗi và tài liệu provider thay vì tự điền giá trị phỏng đoán.

## 7. Đầu ra và cách tái sử dụng thuộc tính

Đầu ra (output) công bố một giá trị từ cấu hình IaC để người vận hành, pipeline hoặc module khác sử dụng. Output thường tham chiếu đến thuộc tính của tài nguyên hoặc biểu thức được tính từ nhiều thuộc tính.

Ví dụ, sau khi tạo một dịch vụ, cấu hình có thể xuất endpoint để bước kiểm thử tích hợp sử dụng. Nếu endpoint chỉ có sau khi triển khai, output tương ứng cũng chỉ có giá trị cụ thể sau khi thao tác hoàn tất.

Khi sử dụng output, cần lưu ý:

- chỉ xuất những thông tin thật sự cần cho người dùng hoặc bước tiếp theo;
- đánh dấu và xử lý giá trị nhạy cảm theo khả năng của công cụ;
- không giả định mọi output đều có sẵn trước khi áp dụng;
- không đưa bí mật vào log, thông báo CI/CD hoặc đầu ra công khai;
- xác định hợp đồng rõ ràng nếu module khác hoặc hệ thống ngoài phụ thuộc vào output.

Output không phải một cách thay thế cho state. Output là giao diện công bố một phần kết quả; state phục vụ việc công cụ theo dõi và quản lý tài nguyên. Quyền truy cập output và state cần được kiểm soát theo mức nhạy cảm của dữ liệu chứa trong đó.

## 8. Thực hành tốt khi thiết kế thuộc tính

Khi viết cấu hình IaC, nên áp dụng các nguyên tắc sau:

1. **Tách cấu hình khỏi giá trị do nền tảng cấp.** Chỉ cung cấp thuộc tính đầu vào mà người vận hành có quyền và nhu cầu quyết định; tham chiếu thuộc tính computed theo schema.
2. **Đặt tên biến và output theo ý nghĩa.** Tên rõ ràng giúp người đọc nhận biết giá trị là CIDR mong muốn, ID tài nguyên hay endpoint thực tế.
3. **Xác thực đầu vào sớm.** Kiểm tra kiểu, định dạng, miền giá trị và ràng buộc môi trường trước khi áp dụng.
4. **Hiểu thời điểm giá trị có thể được biết.** Khi đọc kế hoạch, phân biệt giá trị đã xác định với giá trị sẽ được provider trả về sau khi chạy.
5. **Dùng tham chiếu để biểu đạt phụ thuộc.** Cho phép công cụ suy ra thứ tự thực thi từ quan hệ dữ liệu; tránh hard-code ID do nền tảng cấp.
6. **Không giả lập giá trị runtime.** Không đặt ID hoặc địa chỉ IP giả chỉ để vượt qua bước lập kế hoạch.
7. **Bảo vệ state và đầu ra.** Kiểm soát quyền truy cập, mã hóa dữ liệu lưu trữ và tránh đưa thông tin nhạy cảm vào log.
8. **Kiểm tra thay đổi trước khi áp dụng.** Đọc kế hoạch để phát hiện thay đổi ngoài dự kiến, đặc biệt khi thay đổi thuộc tính đầu vào có thể dẫn đến thay thế hoặc xóa tài nguyên theo quy tắc của provider.
9. **Kiểm tra sau khi áp dụng.** Xác nhận giá trị provider trả về hợp lệ và dịch vụ hoạt động như mong đợi; ghi nhận kết quả trong quy trình CI/CD.

## 9. Lỗi thường gặp và cách xử lý

| Lỗi hoặc nhầm lẫn | Hệ quả | Cách xử lý |
|---|---|---|
| Gán thủ công ID do provider cấp | Giá trị có thể sai, hết hiệu lực hoặc không khớp tài nguyên thực tế | Tham chiếu thuộc tính computed từ tài nguyên nguồn |
| Xem giá trị chưa biết như `null` | Làm sai ý nghĩa cấu hình hoặc xử lý điều kiện | Giữ nguyên trạng thái unknown và để công cụ giải quyết ở giai đoạn áp dụng |
| Giả định computed luôn có ở bước plan | Pipeline hoặc biểu thức có thể thất bại khi giá trị chưa được tạo | Thiết kế bước sau chấp nhận giá trị runtime hoặc tách quy trình khi cần |
| Hard-code giá trị thay đổi theo môi trường | Cấu hình khó tái sử dụng và dễ lệch giữa các môi trường | Dùng biến đầu vào, tệp môi trường hoặc cơ chế cấu hình được kiểm soát |
| Công bố toàn bộ thuộc tính thành output | Tăng nguy cơ lộ dữ liệu và tạo giao diện khó bảo trì | Chỉ xuất các giá trị cần thiết, áp dụng phân loại nhạy cảm |
| Sửa state để thay đổi thuộc tính computed | State có thể không còn khớp với hạ tầng thực tế | Thay đổi cấu hình qua mã và quy trình IaC; chỉ thao tác state theo hướng dẫn chính thức |

## 10. Tự kiểm tra

Với một tài nguyên hạ tầng bất kỳ, hãy chọn một vài thuộc tính và trả lời:

- Thuộc tính nào người khai báo phải cung cấp? Thuộc tính nào có thể bỏ qua hoặc dùng mặc định?
- Thuộc tính nào do provider trả về sau khi đọc, tạo hoặc cập nhật tài nguyên?
- Giá trị nào đã biết khi lập kế hoạch và giá trị nào chỉ biết sau khi áp dụng?
- Nếu tài nguyên khác cần một giá trị chưa biết, tham chiếu đó tạo ra quan hệ phụ thuộc nào?
- Giá trị nào cần được công bố qua output, và giá trị nào cần được bảo vệ như dữ liệu nhạy cảm?
- State cần được bảo vệ và quản lý ra sao để các giá trị đã quan sát tiếp tục đáng tin cậy?

Khi trả lời được những câu hỏi này, bạn có thể đọc schema tài nguyên và kế hoạch IaC chính xác hơn, thiết kế tham chiếu giữa các tài nguyên hợp lý hơn, đồng thời xây dựng pipeline có khả năng xử lý các giá trị chỉ xuất hiện trong lúc triển khai.
