# Phân biệt chạy lại an toàn với không phát sinh thay đổi

Trong tự động hóa hạ tầng, một quy trình có thể được chạy nhiều lần vì pipeline retry, máy điều khiển bị gián đoạn hoặc người vận hành cần khôi phục sau lỗi. Để tránh tạo tài nguyên trùng lặp hay gây thay đổi ngoài ý muốn, quy trình cần có tính **idempotent** (chạy lặp an toàn). Tuy nhiên, chạy lặp an toàn và không phát sinh thay đổi là hai khái niệm khác nhau.

Một thao tác idempotent có thể được thực hiện nhiều lần mà trạng thái đích vẫn giữ nguyên sau lần đầu đạt yêu cầu. Một lần chạy không phát sinh thay đổi (no-op) có nghĩa là tại thời điểm kiểm tra, công cụ không tìm thấy thay đổi cần áp dụng đối với các đối tượng mà nó quản lý. Một quy trình có thể idempotent dù mỗi lần chạy vẫn thực hiện bước kiểm tra, đọc trạng thái hoặc ghi log. Ngược lại, một lần chạy no-op không chứng minh rằng lần chạy tiếp theo luôn an toàn.

Trong module **DEVOPS_IAC_FUNDAMENTALS**, hai khái niệm này gắn với mục tiêu mô tả trạng thái hạ tầng mong muốn, quản lý state và sai lệch cấu hình để môi trường có thể tái tạo nhất quán. Phân biệt đúng giúp thiết kế script, cấu hình IaC và pipeline có khả năng retry, hội tụ và kiểm soát tác động.

## Idempotency: chạy lại an toàn

**Idempotency** là tính chất của một thao tác mà khi áp dụng lặp lại với cùng mục tiêu, kết quả trạng thái không tiếp tục thay đổi sau lần đầu. Có thể mô tả trực quan bằng biểu thức:

\[
f(f(x)) = f(x)
\]

Trong đó, `x` là trạng thái ban đầu và `f` là thao tác. Sau khi `f` đưa trạng thái đến kết quả, áp dụng `f` lần nữa vẫn cho cùng kết quả đó.

Ví dụ, yêu cầu một máy chủ luôn có package `nginx` ở trạng thái đã cài đặt là thao tác có thể thiết kế theo hướng idempotent:

```yaml
- name: Ensure nginx is installed
  ansible.builtin.package:
    name: nginx
    state: present
```

Nếu package chưa có, công cụ cài đặt. Nếu package đã có, lần chạy sau xác nhận trạng thái và thường không cần cài lại. Ý định được diễn đạt là “package phải hiện diện”, thay vì “mỗi lần chạy hãy cài thêm một package”.

Ví dụ về thao tác không idempotent là gửi yêu cầu tạo một máy ảo mới mỗi lần script chạy mà không kiểm tra hoặc dùng cơ chế chống tạo trùng:

```bash
# Mỗi lần gọi có thể tạo thêm một instance mới
aws ec2 run-instances \
  --image-id ami-0123456789abcdef0 \
  --instance-type t3.small \
  --min-count 1 \
  --max-count 1
```

Nếu pipeline retry sau khi API đã tạo máy ảo nhưng phản hồi bị mất, lần gọi tiếp theo có thể tạo thêm một máy khác. Muốn chạy lại an toàn, quy trình phải xác định tài nguyên thuộc quyền quản lý của nó, kiểm tra trạng thái hiện tại hoặc sử dụng cơ chế idempotency token khi API hỗ trợ.

Idempotency nói về **kết quả trạng thái**, không nhất thiết nói rằng lần chạy lặp không thực hiện bất kỳ công việc nào. Một công cụ vẫn có thể kết nối API, đọc thuộc tính, kiểm tra package hoặc ghi log trong khi không thay đổi tài nguyên.

## No-op: lần kiểm tra không đề xuất thay đổi

**No-op** (no operation) là kết quả của một lần đánh giá cho thấy không cần thực hiện thay đổi đối với phạm vi được kiểm tra. Trong Terraform, khi cấu hình, state và các thuộc tính thực tế đã phù hợp, `terraform plan` thường hiển thị không có thay đổi cần áp dụng.

Ví dụ, cấu hình mong muốn một bucket có tag môi trường:

```hcl
resource "aws_s3_bucket" "artifacts" {
  bucket = "company-build-artifacts-example"

  tags = {
    Environment = "production"
    ManagedBy   = "terraform"
  }
}
```

Sau khi bucket đã được tạo và các thuộc tính do Terraform quản lý khớp với cấu hình, chạy plan tiếp theo có thể cho kết quả no-op. Điều đó cho biết Terraform không dự kiến thay đổi tài nguyên được quản lý trong kế hoạch hiện tại.

No-op là kết quả gắn với **một lần đánh giá, một thời điểm, một workspace/state, bộ đầu vào và phạm vi quản lý cụ thể**. Nếu ai đó thay đổi tag ngoài Terraform, nếu biến đầu vào đổi hoặc nếu tài nguyên bên ngoài có sai lệch, lần plan tiếp theo có thể đề xuất thay đổi dù mã nguồn không đổi.

No-op cũng không có nghĩa là công cụ không thực hiện thao tác đọc. Terraform có thể refresh thông tin từ provider để so sánh trạng thái thực tế. Tương tự, script có thể gọi API để xác nhận tài nguyên đã đúng và sau đó kết luận không cần cập nhật.

## So sánh hai khái niệm

| Khía cạnh | Chạy lại an toàn (idempotency) | Không phát sinh thay đổi (no-op) |
| --- | --- | --- |
| Bản chất | Tính chất của thao tác hoặc quy trình khi được lặp lại | Kết quả của một lần đánh giá hoặc thực thi |
| Câu hỏi | Nếu chạy lại, có tạo ra thay đổi ngoài ý muốn không? | Lần này có thay đổi nào cần áp dụng không? |
| Phạm vi thời gian | Xem xét hành vi qua nhiều lần chạy trong điều kiện xác định | Phản ánh trạng thái tại thời điểm kiểm tra |
| Công việc vẫn có thể diễn ra | Đọc trạng thái, kiểm tra, ghi log, xác minh và đối chiếu | Đọc API, refresh, tính toán plan hoặc kiểm tra điều kiện |
| Điều kiện để đạt | Thiết kế thao tác đặt trạng thái mong muốn, xử lý retry và trạng thái trung gian | Trạng thái được kiểm tra đã phù hợp với mục tiêu trong phạm vi quản lý |
| Ví dụ | Chạy lại tác vụ bảo đảm package đã cài đặt không cài thêm bản sao | Terraform plan báo không có thay đổi cần áp dụng |

Hai khái niệm có liên hệ nhưng không thay thế nhau. Idempotency giúp một quy trình chịu được việc chạy lặp. No-op cho biết hiện tại không cần thay đổi. Một quy trình idempotent thường có thể dẫn đến no-op khi trạng thái đã đạt mục tiêu và không có sai lệch mới. Nhưng no-op của một lần chạy không đủ để chứng minh quy trình có thể retry an toàn trong mọi tình huống.

## Bốn tình huống để phân biệt

| Tình huống | Idempotent? | No-op? | Giải thích |
| --- | --- | --- | --- |
| Đặt số replica của Deployment thành 3; hiện tại đã là 3 | Có, nếu thao tác luôn đặt giá trị cố định | Có, nếu hệ thống không phát hiện khác biệt cần sửa | Chạy lại vẫn giữ số replica bằng 3 |
| Đặt số replica thành 3; hiện tại đang là 2 | Có | Không | Lần này cần thay đổi từ 2 lên 3; lần sau có thể không cần thay đổi |
| Gọi API tạo máy ảo mới mỗi lần | Không, nếu mỗi lần tạo thêm một máy | Không | Lặp lại làm tăng số tài nguyên |
| Chạy script kiểm tra cấu hình, ghi thêm một dòng log rồi kết thúc | Có thể idempotent đối với hạ tầng được kiểm tra | Có thể no-op đối với hạ tầng | Log thay đổi nhưng trạng thái hạ tầng không đổi |

Ví dụ thứ hai cho thấy một thao tác idempotent vẫn có thể tạo thay đổi ở lần đầu. Khi trạng thái ban đầu chưa đạt mục tiêu, thay đổi là cần thiết. Sau khi hội tụ, những lần chạy tiếp theo không cần sửa tài nguyên nếu không có đầu vào hoặc trạng thái bên ngoài thay đổi.

Ví dụ thứ tư cho thấy cần xác định phạm vi khi nói “no-op”. Nếu xét toàn bộ filesystem của máy chạy script, file log có thay đổi. Nếu xét các tài nguyên hạ tầng mà script đang kiểm tra, có thể không có thay đổi nào. Vì vậy, báo cáo tự động hóa cần nêu rõ phạm vi và loại thay đổi được theo dõi.

## Mối quan hệ với hội tụ

**Hội tụ (convergence)** là quá trình đưa trạng thái thực tế về gần hoặc đạt trạng thái mong muốn. Một quy trình hội tụ thường lặp lại chu trình:

1. Đọc trạng thái hiện tại của đối tượng.
2. So sánh trạng thái hiện tại với trạng thái mong muốn.
3. Xác định phần chênh lệch cần xử lý.
4. Thực hiện thao tác điều chỉnh.
5. Đọc lại và xác nhận kết quả.

```mermaid
flowchart TD
    A[Đọc trạng thái hiện tại] --> B[So sánh với trạng thái mong muốn]
    B --> C{Đã khớp?}
    C -- Có --> D[Không cần thay đổi: no-op]
    C -- Chưa --> E[Thực hiện điều chỉnh]
    E --> F[Đọc lại và xác minh]
    F --> B
```

Nếu các thao tác điều chỉnh được thiết kế idempotent, quy trình có thể được chạy lại sau lỗi hoặc theo lịch mà ít rủi ro tạo thêm tài nguyên ngoài ý muốn. Khi hệ thống đạt trạng thái mục tiêu, lần đánh giá tiếp theo thường dẫn đến no-op.

Tuy nhiên, hội tụ không đảm bảo luôn kết thúc. Nếu một hệ thống bên ngoài liên tục thay đổi thuộc tính, nếu cấu hình mong muốn không thể đạt được hoặc nếu hai bộ điều khiển liên tục ghi đè lẫn nhau, trạng thái có thể dao động. Cần xác định nguồn sở hữu cấu hình, giới hạn retry và phát hiện trường hợp không thể hội tụ.

## Áp dụng trong Infrastructure as Code

IaC theo mô hình khai báo giúp người vận hành mô tả trạng thái mong muốn thay vì tự viết từng lệnh tạo hoặc sửa tài nguyên. Công cụ đọc cấu hình, state và trạng thái từ nền tảng, sau đó tính toán thao tác cần thiết.

Với Terraform, một chu trình thông dụng là:

```bash
terraform init
terraform validate
terraform plan -out=tfplan
terraform show tfplan
terraform apply tfplan
```

`plan` cho biết các thay đổi dự kiến; người vận hành cần rà soát kế hoạch trước khi áp dụng. Khi cấu hình và tài nguyên đã đồng nhất, plan tiếp theo thường không có thay đổi cần áp dụng. Nếu có sai lệch do thao tác ngoài băng, plan có thể đề xuất cập nhật để đưa tài nguyên về cấu hình mong muốn.

Không nên suy luận rằng cứ dùng Terraform là mọi hành động đều idempotent hoặc mọi lần apply đều no-op. Kết quả còn phụ thuộc provider, API, thuộc tính tài nguyên, state, dữ liệu đầu vào và các hành động phụ trợ. Ví dụ, một thuộc tính thay đổi buộc thay thế tài nguyên có thể tạo đối tượng mới; một giá trị đầu vào biến đổi theo thời gian có thể làm plan tiếp tục khác nhau.

Một số nguyên tắc giúp duy trì hành vi ổn định:

- Dùng giá trị đầu vào ổn định cho các thuộc tính cần giữ nguyên; tránh tạo giá trị ngẫu nhiên hoặc timestamp mới ở mỗi lần đánh giá nếu không có chủ đích.
- Xác định rõ tài nguyên do state nào sở hữu; tránh để nhiều state hoặc công cụ cùng quản lý một đối tượng.
- Lưu state ở backend phù hợp, bật state locking khi hỗ trợ và hạn chế quyền ghi.
- Tạo plan, kiểm tra thao tác create/update/replace/destroy và yêu cầu phê duyệt theo mức độ ảnh hưởng.
- Theo dõi drift và quyết định có đưa thay đổi ngoài băng vào mã hay khôi phục tài nguyên theo cấu hình.
- Kiểm tra kết quả sau apply, đặc biệt với tài nguyên có dữ liệu hoặc ảnh hưởng đến nhiều dịch vụ.

## Thiết kế script và API có thể chạy lại

Nếu phải dùng script để tự động hóa, hãy thiết kế theo mục tiêu trạng thái. Ví dụ, thay vì luôn tạo một người dùng mới, script nên tìm người dùng theo khóa định danh đã quy ước, sau đó tạo nếu chưa có hoặc cập nhật các thuộc tính được quản lý nếu đã có.

Một mẫu logic tổng quát:

```text
Đọc khóa định danh và trạng thái mong muốn
Truy vấn đối tượng hiện tại
Nếu chưa tồn tại:
    Tạo đối tượng
Nếu đã tồn tại:
    So sánh các thuộc tính được quản lý
    Chỉ cập nhật thuộc tính khác mục tiêu
Đọc lại đối tượng
Xác nhận trạng thái đạt yêu cầu
```

Khi gọi API, cần xem tài liệu của API để biết thao tác có hỗ trợ idempotency key hay không. Một idempotency key cho phép máy chủ nhận diện các yêu cầu lặp thuộc cùng một ý định trong phạm vi và thời hạn do API quy định. Nó hữu ích khi client không biết yêu cầu trước đã thành công hay chưa do timeout. Tuy nhiên, key không thay thế việc kiểm tra trạng thái cuối cùng, và không phải API nào cũng hỗ trợ cơ chế này.

Với script chạy trên nhiều máy hoặc nhiều pipeline đồng thời, chỉ kiểm tra rồi tạo có thể vẫn gặp race condition: hai tiến trình cùng thấy tài nguyên chưa tồn tại và cùng tạo. Cần dùng khóa, thao tác tạo có điều kiện, unique constraint hoặc cơ chế đồng bộ phù hợp. Idempotency phải được xem xét trong bối cảnh đồng thời, không chỉ khi chạy tuần tự.

## Retry, lỗi giữa chừng và thao tác không thể đảo ngược

Retry là một trong những lý do quan trọng cần idempotency. Ví dụ, client gửi yêu cầu tạo tài nguyên, server thực hiện thành công nhưng kết nối bị ngắt trước khi client nhận phản hồi. Client không biết thao tác đã hoàn tất hay chưa. Nếu gửi lại một yêu cầu không idempotent, có thể tạo trùng tài nguyên.

Quy trình an toàn nên:

1. Đặt timeout rõ ràng và giới hạn số lần retry.
2. Phân loại lỗi có thể retry, chẳng hạn lỗi mạng tạm thời, với lỗi không thể retry như đầu vào không hợp lệ hoặc thiếu quyền.
3. Dùng idempotency key hoặc khóa định danh ổn định khi API hỗ trợ.
4. Sau timeout, truy vấn trạng thái trước khi quyết định gửi lại thao tác tạo hoặc xóa.
5. Lưu checkpoint và log đủ để xác định bước nào đã hoàn thành.
6. Với thao tác không thể đảo ngược hoặc có nguy cơ mất dữ liệu, yêu cầu phê duyệt và có phương án khôi phục phù hợp.

Không nên tự động retry vô hạn một thao tác thất bại. Nếu lỗi xuất phát từ cấu hình sai, quyền thiếu hoặc trạng thái không hợp lệ, retry liên tục chỉ lặp lại thất bại và có thể gây tải thêm cho hệ thống.

## Kiểm thử tính idempotent và kiểm tra no-op

Hai mục tiêu cần cách kiểm tra riêng.

**Để kiểm tra idempotency:**

- Chạy quy trình trên môi trường thử nghiệm từ trạng thái ban đầu đã biết.
- Chạy lại cùng đầu vào ít nhất một lần và xác nhận không tạo tài nguyên trùng hoặc thay đổi ngoài ý muốn.
- Mô phỏng timeout sau khi server đã thực hiện thao tác nhưng trước khi client nhận kết quả.
- Mô phỏng lỗi giữa chừng rồi chạy lại để xác nhận quy trình tiếp tục an toàn.
- Kiểm tra hai lần chạy đồng thời nếu quy trình có thể được kích hoạt song song.

**Để kiểm tra no-op:**

- Đưa môi trường về trạng thái mong muốn và xác minh các thuộc tính được quản lý.
- Chạy lại bước plan hoặc kiểm tra trạng thái.
- Xác nhận không có thao tác thay đổi nào được đề xuất trong phạm vi mong đợi.
- Ghi nhận thời điểm, workspace, phiên bản công cụ/provider và đầu vào để kết quả có thể giải thích.
- Tạo một sai lệch có kiểm soát rồi chạy lại để xác nhận công cụ phát hiện được thay đổi cần xử lý.

Không nên chỉ dựa vào mã thoát thành công hoặc dòng log “success”. Một script có thể kết thúc thành công nhưng tạo trùng tài nguyên; một plan no-op có thể không phản ánh tài nguyên ngoài phạm vi state. Hãy kiểm tra trạng thái thực tế và đối tượng mà quy trình chịu trách nhiệm.

## Những nhầm lẫn thường gặp

- **Idempotent không có nghĩa lần chạy đầu tiên không thay đổi gì.** Lần đầu có thể cần tạo hoặc sửa tài nguyên; tính chất quan trọng là chạy lặp sau đó không tiếp tục tạo thay đổi ngoài ý muốn.
- **No-op không chứng minh quy trình chạy lặp an toàn.** Một lần đánh giá không thấy thay đổi không cho biết điều gì xảy ra nếu gửi lại yêu cầu tạo tài nguyên.
- **Không có thay đổi hạ tầng không có nghĩa không có thao tác nào được thực hiện.** Công cụ vẫn có thể đọc API, refresh state, kiểm tra điều kiện và ghi log.
- **Cùng mã nguồn không đảm bảo cùng plan.** Đầu vào, workspace, provider, state và trạng thái từ xa có thể thay đổi.
- **Retry không tự động an toàn.** Cần phân loại lỗi, kiểm tra trạng thái sau timeout và giới hạn số lần thử.
- **Idempotency không tự giải quyết xung đột giữa nhiều nguồn quản lý.** Hai controller cùng áp đặt cấu hình khác nhau có thể khiến hệ thống liên tục thay đổi.

## Tình huống tự kiểm tra

Một pipeline quản lý cụm ứng dụng có ba bước: bảo đảm namespace tồn tại, đặt số replica bằng 4 và ghi một bản ghi vào hệ thống kiểm toán. Hãy phân tích từng bước:

| Bước | Có thể thiết kế idempotent? | Có thể no-op? | Điều cần kiểm tra |
| --- | --- | --- | --- |
| Bảo đảm namespace tồn tại | Có | Có nếu namespace đã tồn tại đúng cấu hình | Không tạo namespace trùng; kiểm tra nhãn và quyền sở hữu |
| Đặt replica bằng 4 | Có | Có nếu số replica mong muốn đã là 4 | Phân biệt thao tác đặt giá trị với thao tác tăng thêm 1 |
| Ghi bản ghi kiểm toán mới | Không mặc nhiên | Không nếu mỗi lần đều tạo bản ghi mới | Dùng mã sự kiện duy nhất hoặc cơ chế chống ghi trùng nếu retry |

Trong tình huống này, hai bước đầu có thể được thiết kế theo trạng thái mong muốn. Bước ghi kiểm toán có thể cần tạo một sự kiện mới cho mỗi lần phát hành; khi đó, cần phân biệt một sự kiện phát hành mới với việc retry cùng một sự kiện. Dùng event ID ổn định cho cùng một lần phát hành giúp hệ thống nhận diện bản ghi trùng khi client gửi lại yêu cầu.

Khi đánh giá một quy trình IaC hoặc pipeline, hãy hỏi riêng hai câu: **“Chạy lại cùng ý định có an toàn không?”** và **“Với trạng thái hiện tại, lần đánh giá này có cần thay đổi gì không?”** Câu trả lời thứ nhất đánh giá idempotency; câu trả lời thứ hai xác định no-op. Kết hợp cả hai với kiểm tra hội tụ, state và drift giúp quy trình tự động hóa hạ tầng có thể retry và duy trì trạng thái nhất quán.
