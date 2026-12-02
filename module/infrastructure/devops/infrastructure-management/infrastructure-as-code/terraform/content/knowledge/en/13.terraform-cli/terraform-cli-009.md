# Sử dụng -detailed-exitcode để phân biệt lỗi, không đổi và có thay đổi

## 1. Vì sao cần phân biệt kết quả của terraform plan?

Trong quy trình quản lý hạ tầng bằng Terraform, `terraform plan` được dùng để xem trước các thao tác Terraform dự định thực hiện. Kết quả có thể là cấu hình đã khớp với hạ tầng, có thay đổi cần áp dụng, hoặc quá trình lập kế hoạch gặp lỗi. Với người vận hành, ba tình huống này mang ý nghĩa khác nhau:

- Không có thay đổi: môi trường đang ở trạng thái phù hợp với cấu hình mà Terraform vừa đánh giá.
- Có thay đổi: Terraform đã lập được kế hoạch hợp lệ và phát hiện thao tác cần thực hiện.
- Có lỗi: Terraform không thể tạo kế hoạch hợp lệ, chẳng hạn do cấu hình sai, provider không truy cập được hoặc state/backend gặp vấn đề.

Mặc định, mã thoát của `terraform plan` không phân biệt trường hợp có thay đổi với trường hợp không có thay đổi. Cả hai đều có thể trả về mã `0` nếu quá trình lập kế hoạch thành công. Điều này gây khó khăn cho CI/CD hoặc script cần quyết định có bước review/apply tiếp theo hay không.

Tùy chọn `-detailed-exitcode` giải quyết vấn đề đó bằng cách cung cấp ba mã thoát riêng: `0`, `1` và `2`. Nhờ vậy, pipeline có thể phân loại kết quả dựa trên mã thoát thay vì cố phân tích văn bản hiển thị trong terminal.

## 2. Ý nghĩa của ba mã thoát

Chạy:

```bash
terraform plan -detailed-exitcode
```

Terraform trả về một trong ba mã sau:

| Mã thoát | Ý nghĩa | Diễn giải |
| ---: | --- | --- |
| `0` | Thành công, không có thay đổi | Plan hoàn tất và không có thay đổi cần thực hiện |
| `1` | Có lỗi | Terraform không tạo được kế hoạch hợp lệ |
| `2` | Thành công, có thay đổi | Plan hoàn tất và có một hoặc nhiều thao tác cần xem xét |

Điểm quan trọng là mã `2` không có nghĩa lệnh thất bại. Đây là kết quả thành công có phát hiện thay đổi. Nếu một pipeline coi mọi mã khác `0` là lỗi, nó có thể đánh dấu nhầm một kế hoạch hợp lệ thành thất bại.

Ngược lại, mã `1` biểu thị lỗi thực sự. Cần đọc thông báo lỗi để tìm nguyên nhân và dừng quy trình apply cho đến khi vấn đề được xử lý.

## 3. So sánh với hành vi mặc định

Không có `-detailed-exitcode`, Terraform dùng mã thoát để biểu thị thành công hoặc thất bại:

| Tình huống | `terraform plan` mặc định | `terraform plan -detailed-exitcode` |
| --- | ---: | ---: |
| Không có thay đổi | `0` | `0` |
| Có thay đổi | `0` | `2` |
| Có lỗi | `1` | `1` |

Tùy chọn này không thay đổi nội dung kế hoạch và không làm thay đổi tài nguyên. Nó chỉ làm rõ trạng thái kết thúc của lệnh. Terraform vẫn thực hiện quá trình đọc cấu hình, làm mới thông tin từ provider theo hành vi mặc định, đối chiếu state và tính toán các thao tác dự kiến.

Do đó, `-detailed-exitcode` hữu ích khi cần tự động hóa quyết định tiếp theo. Người vận hành vẫn phải đọc plan để biết tài nguyên nào được tạo, cập nhật, thay thế hoặc xóa.

## 4. Kiểm tra mã thoát trong Bash

Trong Bash, `$?` chứa mã thoát của lệnh vừa thực hiện. Cần lấy giá trị này ngay sau `terraform plan`, trước khi chạy lệnh khác vì lệnh tiếp theo sẽ thay đổi `$?`.

Ví dụ:

```bash
terraform plan -detailed-exitcode
plan_exit_code=$?

case "$plan_exit_code" in
  0)
    echo "Không có thay đổi."
    ;;
  1)
    echo "Terraform plan gặp lỗi."
    exit 1
    ;;
  2)
    echo "Có thay đổi cần review."
    ;;
  *)
    echo "Mã thoát không xác định: $plan_exit_code"
    exit 1
    ;;
esac
```

Nhánh `2` được xử lý như một kết quả plan hợp lệ. Pipeline có thể chuyển sang bước lưu artifact, review hoặc phê duyệt. Nhánh `0` cho biết không cần apply vì không có thay đổi. Nhánh `1` và các mã ngoài dự kiến cần được xem là lỗi.

### 4.1. Kết hợp với set -e

Nhiều script Bash bật `set -e` để dừng khi lệnh trả mã khác `0`. Khi dùng `-detailed-exitcode`, mã `2` cũng khác `0`, nên script có thể dừng ngay sau `terraform plan` trước khi xử lý nhánh có thay đổi.

Đặt lệnh trong điều kiện `if` giúp bắt mã thoát và phân loại rõ ràng:

```bash
if terraform plan -detailed-exitcode; then
  plan_exit_code=0
else
  plan_exit_code=$?
fi

case "$plan_exit_code" in
  0)
    echo "Không có thay đổi."
    ;;
  1)
    echo "Plan thất bại."
    exit 1
    ;;
  2)
    echo "Plan thành công và có thay đổi."
    ;;
  *)
    echo "Mã thoát không xác định: $plan_exit_code"
    exit 1
    ;;
esac
```

Trong Bash, lệnh được dùng làm điều kiện của `if` không kích hoạt hành vi dừng tức thời của `set -e` theo cách một lệnh độc lập có thể kích hoạt. Script có thể nhận mã `2` trong nhánh `else` và xử lý có chủ đích.

### 4.2. Không làm mất mã thoát qua pipeline

Tránh viết dạng:

```bash
terraform plan -detailed-exitcode | tee plan.log
```

Trong pipeline shell, mã thoát mặc định thường là mã của lệnh cuối cùng (`tee`), không phải mã của Terraform. Nếu cần lưu log, hãy hiểu rõ quy tắc `pipefail` và cách lấy `PIPESTATUS` của Bash. Với logic quyết định triển khai, cách đơn giản và dễ kiểm soát hơn là chạy Terraform trực tiếp, lưu mã thoát ngay lập tức rồi xử lý đầu ra riêng.

Không chạy thêm `echo`, `grep` hoặc lệnh khác trước khi lưu `$?`; nếu làm vậy, mã thoát cần kiểm tra sẽ bị thay thế.

## 5. Kiểm tra mã thoát trong PowerShell

Trong PowerShell, mã thoát của chương trình native như Terraform được lưu trong biến `$LASTEXITCODE`. Hãy đọc biến này ngay sau lệnh Terraform:

```powershell
terraform plan -detailed-exitcode
$planExitCode = $LASTEXITCODE

switch ($planExitCode) {
    0 {
        Write-Output "Không có thay đổi."
    }
    1 {
        throw "Terraform plan gặp lỗi."
    }
    2 {
        Write-Output "Có thay đổi cần review."
    }
    default {
        throw "Mã thoát không xác định: $planExitCode"
    }
}
```

PowerShell không dùng `$?` thay cho `$LASTEXITCODE` khi cần lấy chính xác mã thoát số của Terraform. `$?` chỉ cho biết lệnh trước đó được xem là thành công hay thất bại theo ngữ cảnh PowerShell; nó không giữ đầy đủ ba trạng thái `0`, `1`, `2`.

Đừng chạy lệnh native khác trước khi gán `$LASTEXITCODE` vào biến riêng, vì mã thoát có thể bị thay đổi bởi lệnh native tiếp theo.

## 6. Dùng detailed-exitcode trong CI/CD

Một pipeline thường cần phân biệt ba nhánh:

1. **Không có thay đổi (`0`):** đánh dấu bước plan hoàn tất; có thể bỏ qua bước phê duyệt và apply.
2. **Có thay đổi (`2`):** lưu hoặc xuất kế hoạch, yêu cầu review theo chính sách và chỉ apply sau khi được phê duyệt.
3. **Có lỗi (`1`):** đánh dấu bước plan thất bại, lưu log phục vụ điều tra và không tiếp tục apply.

Sơ đồ quyết định:

```mermaid
flowchart TD
  A[Chạy terraform plan -detailed-exitcode] --> B{Mã thoát?}
  B -->|0| C[Không có thay đổi]
  B -->|1| D[Plan lỗi - dừng pipeline]
  B -->|2| E[Có thay đổi - lưu plan và review]
  B -->|Khác| F[Mã không xác định - dừng]
  E --> G{Được phê duyệt?}
  G -->|Có| H[Apply saved plan]
  G -->|Không| I[Không apply]
```

Không nên cấu hình pipeline để coi mã `2` là thất bại mặc định. Thay vào đó, bước chạy cần chuyển mã thoát thành trạng thái nghiệp vụ mà pipeline hiểu được: `no_changes`, `changes` hoặc `error`. Cách biểu diễn cụ thể phụ thuộc hệ thống CI/CD.

Một pipeline có thể kết thúc thành công khi plan trả `0` hoặc `2`, bởi cả hai đều là kết quả lập kế hoạch hợp lệ. Tuy nhiên, chỉ nhánh `2` mới cần review và có thể đi tiếp tới apply. Việc phê duyệt cần dựa trên nội dung plan, không chỉ dựa vào con số `2`.

## 7. Kết hợp với saved plan

Trong quy trình triển khai có phê duyệt, nên lưu kế hoạch bằng `-out`:

```bash
terraform plan \
  -detailed-exitcode \
  -out=tfplan
```

Nếu mã thoát là `2`, Terraform đã lập được kế hoạch có thay đổi. Có thể xem nội dung tệp kế hoạch:

```bash
terraform show tfplan
```

Sau khi người có thẩm quyền review và phê duyệt, áp dụng đúng kế hoạch đã lưu:

```bash
terraform apply tfplan
```

Không tạo một plan mới giữa bước review và apply nếu mục tiêu là triển khai chính xác kế hoạch đã duyệt. Saved plan gắn với trạng thái và đầu vào tại thời điểm lập kế hoạch; nếu state hoặc môi trường thay đổi khiến kế hoạch không còn hợp lệ, Terraform có thể từ chối áp dụng. Khi đó cần tạo plan mới, review lại và xin phê duyệt theo quy trình.

Nếu mã thoát là `0`, không có thay đổi cần áp dụng. Nếu là `1`, không được dùng tệp kế hoạch như một kết quả hợp lệ để triển khai; cần xử lý lỗi trước.

Tệp saved plan có thể chứa giá trị đầu vào nhạy cảm và thông tin hạ tầng. Bảo vệ tệp như một artifact triển khai: giới hạn quyền đọc, không commit vào repository, không đưa vào log công khai và xóa theo chính sách lưu giữ.

## 8. Mã thoát 2 không cho biết loại thay đổi

Mã `2` chỉ thông báo rằng plan thành công và có thay đổi. Nó không nói thay đổi là tạo mới, cập nhật tại chỗ, thay thế hay xóa tài nguyên. Nó cũng không cho biết thay đổi có an toàn hay đã được phê duyệt.

Ví dụ một plan có thể gồm:

- Tạo một subnet mới.
- Cập nhật thẻ của máy ảo.
- Thay thế một máy chủ do thay đổi thuộc tính không thể cập nhật tại chỗ.
- Xóa một bucket hoặc một quy tắc mạng.
- Phát hiện drift do tài nguyên bị sửa trực tiếp ngoài Terraform và đề xuất đưa nó về cấu hình khai báo.

Những trường hợp trên đều có thể tạo mã thoát `2`. Vì vậy, không được tự động apply chỉ vì nhận được mã `2` nếu chưa có cơ chế review phù hợp. Đặc biệt cần chú ý thao tác replacement hoặc destroy, thay đổi quyền truy cập, cấu hình mạng và tài nguyên chứa dữ liệu.

## 9. Phân biệt thay đổi cấu hình và drift

`terraform plan -detailed-exitcode` có thể trả `2` khi phát hiện thay đổi dự kiến từ cấu hình hoặc khi refresh phát hiện trạng thái thực tế lệch với state/cấu hình. Mã thoát không phân loại nguyên nhân.

Khi plan có thay đổi, hãy đọc phần mô tả của Terraform để xác định:

- Thay đổi có đến từ commit hoặc chỉnh sửa cấu hình mới không.
- Có tài nguyên bị thay đổi trực tiếp ngoài Terraform không.
- Có provider hoặc API trả về giá trị khác với state trước đó không.
- Có thuộc tính nào được cập nhật hoặc thay thế do khác biệt giữa cấu hình và thực tế không.

Nếu thay đổi ngoài Terraform là có chủ đích, cập nhật mã nguồn để phản ánh trạng thái mong muốn rồi plan lại. Nếu đó là sai lệch không mong muốn, đánh giá kế hoạch đưa tài nguyên về cấu hình chuẩn. Không dùng mã `2` như một chỉ báo drift riêng biệt; cần đọc nội dung plan và đối chiếu với thay đổi mã nguồn, state cùng hệ thống cloud.

## 10. Các trường hợp dễ xử lý sai

| Cách xử lý sai | Vấn đề | Cách làm đúng |
| --- | --- | --- |
| Coi mã `2` là lỗi | Pipeline dừng dù plan thành công và có thay đổi | Xử lý `2` thành nhánh có thay đổi cần review |
| Coi mã `0` là có thay đổi | Bước apply chạy không cần thiết | Bỏ qua apply khi plan không có thay đổi |
| Chỉ kiểm tra `$?` sau khi đã chạy lệnh khác | Mã thoát của Terraform đã bị thay thế | Lưu mã thoát ngay sau lệnh Terraform |
| Dùng `set -e` nhưng không xử lý mã `2` | Bash có thể dừng trước khi phân loại kết quả | Bắt lệnh trong `if` hoặc xử lý mã thoát có chủ đích |
| Dùng `tee` rồi lấy mã thoát pipeline không đúng | Nhận mã của lệnh cuối thay vì Terraform | Xử lý pipeline cẩn thận hoặc chạy Terraform trực tiếp |
| Chỉ kiểm tra văn bản “No changes” | Nội dung hiển thị có thể thay đổi theo phiên bản hoặc ngôn ngữ | Dùng mã thoát để phân nhánh, dùng plan để review |
| Apply mọi plan trả mã `2` | Có thể xóa hoặc thay thế tài nguyên quan trọng | Review nội dung plan và phê duyệt trước khi apply |
| Tạo plan mới sau phê duyệt | Kế hoạch được apply có thể khác kế hoạch đã duyệt | Apply đúng saved plan đã review |

## 11. Quy trình thực hành

Có thể quan sát ba mã thoát mà không cần tạo tài nguyên cloud thật bằng một root module thử nghiệm đơn giản. Khai báo một biến và resource local hoặc dùng một cấu hình provider/resource trong môi trường sandbox được cấp quyền. Thực hiện các tình huống sau:

1. Khởi tạo thư mục bằng `terraform init` và chạy plan lần đầu với `-detailed-exitcode`; ghi nhận mã thoát khi có thay đổi.
2. Apply cấu hình trong môi trường thử nghiệm được phép.
3. Chạy lại `terraform plan -detailed-exitcode`; nếu không có thay đổi, mã thoát mong đợi là `0`.
4. Sửa một thuộc tính có thể thay đổi trong cấu hình và chạy plan; nếu Terraform lập được kế hoạch thay đổi, mã thoát mong đợi là `2`.
5. Thử một cấu hình không hợp lệ hoặc một tình huống lỗi được kiểm soát để quan sát mã thoát `1`.
6. Dùng Bash hoặc PowerShell để lưu mã thoát và xử lý ba nhánh riêng.
7. Thử lưu kế hoạch bằng `-out=tfplan`, xem bằng `terraform show tfplan` và chỉ apply saved plan sau khi đã review.

Kết quả cần ghi nhận là mã thoát, nội dung plan tương ứng và quyết định pipeline. Không cần apply một thay đổi phá hủy chỉ để kiểm tra mã `2`; có thể dùng thay đổi nhỏ trong môi trường thử nghiệm hoặc dừng ở bước plan.

## 12. Checklist khi đưa vào pipeline

- [ ] Chạy đúng thư mục root module, backend và workspace của môi trường mục tiêu.
- [ ] Dùng `terraform plan -detailed-exitcode` để phân biệt ba trạng thái.
- [ ] Lưu mã thoát ngay sau lệnh Terraform.
- [ ] Xử lý `0` là không có thay đổi và bỏ qua apply.
- [ ] Xử lý `1` là lỗi và dừng pipeline.
- [ ] Xử lý `2` là có thay đổi, lưu plan và yêu cầu review.
- [ ] Không để `set -e`, pipeline shell hoặc wrapper vô tình coi mã `2` là lỗi không được xử lý.
- [ ] Review thao tác tạo, cập nhật, replacement và destroy trước khi apply.
- [ ] Apply đúng saved plan đã được phê duyệt.
- [ ] Bảo vệ saved plan, log và state vì chúng có thể chứa thông tin nhạy cảm.

## 13. Kết luận

`terraform plan -detailed-exitcode` giúp tự động hóa phân biệt ba kết quả: `0` là plan thành công không có thay đổi, `1` là lỗi và `2` là plan thành công có thay đổi. Mã `2` là một kết quả hợp lệ cần review, không phải lỗi của Terraform.

Khi tích hợp vào Bash, PowerShell hoặc CI/CD, hãy lưu mã thoát ngay sau lệnh, xử lý riêng từng nhánh và tránh để shell hoặc pipeline làm mất mã trả về. Nếu có thay đổi, xem nội dung plan, phê duyệt theo chính sách và apply đúng saved plan. Cách làm này giúp quy trình triển khai hạ tầng phân biệt rõ trạng thái, tránh apply không cần thiết và dừng an toàn khi có lỗi.
