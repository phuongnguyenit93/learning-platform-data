# Xử lý lần chạy bị ngắt và xác minh trước khi mở khóa trạng thái

Một lần chạy Terraform có thể bị gián đoạn giữa chừng do runner CI/CD bị hủy, máy thực thi mất kết nối, tiến trình bị terminate hoặc API của nền tảng phản hồi chậm. Một số tài nguyên có thể đã được tạo hoặc cập nhật, trong khi các bước còn lại chưa hoàn tất. State lock có thể vẫn còn được giữ hoặc backend có thể ghi nhận một khóa mà người vận hành chưa biết có còn tiến trình hoạt động hay không.

Trong tình huống này, mở khóa state quá sớm có thể cho phép một pipeline khác thay đổi cùng state trong khi lần chạy cũ vẫn đang thao tác với cloud. Điều đó làm tăng nguy cơ xung đột, mất cập nhật hoặc khiến state không còn phản ánh đúng tài nguyên. Cần xác minh trạng thái tiến trình, backend, state và hạ tầng thực tế trước khi quyết định mở khóa hoặc chạy lại.

Trong module **DEVOPS_IAC_FUNDAMENTALS**, state liên kết địa chỉ tài nguyên trong mã với đối tượng thực tế. State locking bảo vệ state khỏi các thao tác ghi đồng thời khi backend hỗ trợ. Khi xảy ra sự cố, mục tiêu là khôi phục quyền kiểm soát một cách có bằng chứng, xác định chính xác phần việc đã hoàn thành và đưa state cùng hạ tầng về trạng thái nhất quán.

## Hiểu điều gì xảy ra khi một lần apply bị ngắt

Terraform thực hiện một kế hoạch gồm nhiều thao tác trên các resource. Các thao tác có thể được chạy theo đồ thị phụ thuộc và một số thao tác độc lập có thể chạy song song. Toàn bộ lần apply không phải một giao dịch nguyên tử có thể rollback tất cả nếu một bước thất bại.

Ví dụ, một apply cần tạo VPC, subnet, security group, database và một số cấu hình phụ trợ. Nếu runner bị dừng sau khi VPC và subnet đã tạo thành công, các tài nguyên đó có thể vẫn tồn tại trên cloud. Database có thể đang cấp phát hoặc chưa được tạo. Terraform có thể đã ghi nhận một phần kết quả vào state trước khi tiến trình dừng.

Do đó, sau một lần chạy bị ngắt có thể tồn tại nhiều trạng thái:

- Tài nguyên đã được tạo và binding đã được ghi vào state.
- Tài nguyên đã được tạo nhưng binding chưa được ghi nhận hoặc chưa được lưu hoàn chỉnh.
- API đã tiếp nhận yêu cầu nhưng thao tác bất đồng bộ vẫn tiếp tục ở nền tảng.
- Tài nguyên đã được cập nhật nhưng phản hồi bị mất trước khi Terraform xác nhận kết quả.
- Một số resource chưa bắt đầu thao tác.
- State lock vẫn tồn tại dù tiến trình khởi tạo lock đã kết thúc.

Không thể suy ra trạng thái thực tế chỉ từ thông báo “job cancelled”, “runner lost” hoặc “apply failed”. Cần kiểm tra log, trạng thái tiến trình, state và API của nền tảng.

## State lock bảo vệ điều gì?

Terraform dùng state lock để ngăn nhiều tiến trình cùng thực hiện các thao tác có thể ghi state trên cùng phạm vi khi backend hỗ trợ locking. Khi một lệnh cần khóa state, Terraform yêu cầu backend tạo lock. Nếu state đã bị khóa, một tiến trình khác thường phải chờ hoặc kết thúc với thông báo lock đang được giữ.

Lock giúp tránh hai lần apply cùng cập nhật một state tại một thời điểm. Nó không phải khóa trên toàn bộ tài nguyên cloud và không ngăn người dùng thay đổi tài nguyên bằng console hoặc một công cụ khác. Nó cũng không biến apply thành giao dịch nguyên tử và không tự rollback tài nguyên khi tiến trình bị dừng.

Một số lệnh đọc có thể không cần lock hoặc có tùy chọn bỏ qua lock; với các thao tác ghi state, không nên vô hiệu hóa locking để né lỗi. Backend khác nhau có cơ chế khóa khác nhau. Chỉ dựa vào thông tin và quy trình được hỗ trợ bởi backend đang sử dụng.

### Phân biệt state lock với `.terraform.lock.hcl`

Hai khái niệm có tên gần giống nhưng mục đích khác nhau:

| Thành phần | Mục đích | Ví dụ |
| --- | --- | --- |
| State lock | Ngăn các thao tác state xung đột đồng thời trên backend hỗ trợ locking | Lock ID và metadata của phiên thao tác |
| `.terraform.lock.hcl` | Khóa phiên bản và checksum provider đã được chọn cho cấu hình | Provider source, version và hashes |

Xóa hoặc sửa `.terraform.lock.hcl` không giải phóng state lock. Ngược lại, mở khóa state không thay đổi phiên bản provider được ghi trong dependency lock file.

## Dấu hiệu của một lần chạy bị ngắt

Các dấu hiệu thường gặp:

- Pipeline báo timeout, cancellation, runner disconnected hoặc process terminated.
- Terraform trả thông báo state lock đang được giữ, kèm lock ID và thông tin người/tiến trình tạo khóa nếu backend cung cấp.
- Một lần `plan` hoặc `apply` mới không thể lấy lock.
- Log cuối cùng có resource đang tạo/cập nhật nhưng không có kết quả hoàn tất.
- API cloud cho thấy operation vẫn ở trạng thái `PENDING`, `CREATING`, `UPDATING` hoặc tương đương.
- State và tài nguyên thực tế có dấu hiệu khác nhau.

Các dấu hiệu này là điểm bắt đầu điều tra, không phải bằng chứng đủ để force-unlock. Ví dụ, một pipeline đã mất kết nối với người dùng nhưng tiến trình Terraform trên runner vẫn còn chạy. Hoặc Terraform process đã kết thúc nhưng API cloud tiếp tục hoàn tất một thao tác bất đồng bộ.

## Nguyên tắc xử lý sự cố

Trước khi thực hiện bất kỳ thao tác state nào:

1. **Dừng phát sinh thay đổi mới:** tạm dừng các pipeline/job có thể apply cùng state.
2. **Xác định phạm vi:** xác nhận backend, workspace, state key, account/project và region.
3. **Xác minh tiến trình:** tìm run ID, runner, process và thời điểm bắt đầu/kết thúc của lần thao tác cũ.
4. **Bảo vệ bằng chứng:** lưu log, lock metadata và bản sao state theo chính sách bảo mật.
5. **Kiểm tra tài nguyên thực tế:** truy vấn API/provider để biết thao tác nào đã hoàn tất hoặc vẫn đang chạy.
6. **Đối chiếu state:** xác định binding nào đã được ghi nhận và phần nào cần reconcile.
7. **Chỉ mở khóa khi đủ điều kiện:** bảo đảm không còn tiến trình hợp lệ đang dùng lock và đã xác định đúng lock ID.
8. **Tạo plan mới và review:** xác minh Terraform đề xuất hành động phù hợp với trạng thái thực tế trước khi tiếp tục.

Không dùng force-unlock như bước đầu tiên chỉ vì pipeline báo lỗi. Mở khóa là thao tác thay đổi cơ chế đồng bộ state; cần có bằng chứng cho thấy khóa đã trở thành stale và không còn tiến trình được phép tiếp tục sử dụng nó.

## Quy trình điều tra trước khi mở khóa

### Bước 1: xác định đúng state và môi trường

Ghi nhận:

- Repository và commit SHA của lần chạy.
- Working directory và cấu hình backend.
- Workspace hoặc state key.
- Account/project/subscription và region.
- Terraform version và provider versions.
- CI/CD run ID, job ID, runner và danh tính thực thi.
- Thời điểm bắt đầu, thời điểm bị ngắt và thao tác cuối cùng trong log.

Đây là bước quan trọng vì một người có thể đang làm việc với nhiều workspace hoặc backend. Mở khóa nhầm state có thể ảnh hưởng đến một môi trường khác đang vận hành bình thường.

### Bước 2: xác minh tiến trình cũ đã kết thúc

Kiểm tra trạng thái job trong CI/CD và runner tương ứng. Một trạng thái “cancel requested” không nhất thiết có nghĩa process đã dừng. Chờ hệ thống xác nhận job hoàn tất/hủy và kiểm tra runner không còn tiến trình Terraform liên quan.

Nếu runner tự quản lý, người vận hành cần kiểm tra process trên chính runner đã thực thi lệnh. Nếu dùng runner dùng một lần, xác nhận instance/VM đã bị hủy hoặc job process đã kết thúc theo cơ chế của nền tảng. Không chỉ dựa vào trạng thái hiển thị ở giao diện nếu backend hoặc runner vẫn có thể tiếp tục xử lý.

Nếu process vẫn chạy, không mở khóa. Hãy để tiến trình hoàn tất hoặc dừng theo quy trình có kiểm soát, sau đó xác minh lại. Nếu không xác định được trạng thái process, coi đây là tình huống chưa đủ bằng chứng và tiếp tục điều tra.

### Bước 3: đọc thông tin lock

Thông báo lock của Terraform thường cung cấp thông tin như ID, operation, người tạo, phiên bản, thời điểm tạo và đường dẫn state. Backend có thể cung cấp thêm metadata riêng.

Đối chiếu lock metadata với:

- Run ID và job ID trong CI/CD.
- Danh tính service account hoặc người thực thi.
- Workspace và state key.
- Thời điểm bắt đầu/kết thúc của job.
- Log của runner và backend.

Thời điểm lock cũ không tự chứng minh lock stale. Một thao tác hợp lệ có thể chạy lâu do tài nguyên đang cấp phát hoặc API bị chậm. Chỉ kết luận stale khi có bằng chứng tiến trình tạo lock đã kết thúc và không còn thao tác hợp lệ nào được thực hiện với state đó.

### Bước 4: bảo vệ bản sao state

Trước khi can thiệp state, thực hiện backup theo cơ chế được backend và quy trình tổ chức hỗ trợ. Với backend phù hợp, `terraform state pull` có thể xuất snapshot state hiện tại:

```bash
terraform state pull > state-before-recovery.json
```

File state có thể chứa giá trị nhạy cảm như thông tin kết nối, thuộc tính tài nguyên hoặc dữ liệu bí mật. Không commit file này vào Git, không gửi qua kênh công khai và không để lại trong workspace dùng chung không được bảo vệ. Lưu bản sao ở vị trí được mã hóa, phân quyền hạn chế và có thời hạn lưu phù hợp.

Nếu backend có versioning hoặc snapshot tích hợp, ghi nhận phiên bản state trước khi phục hồi. Không ghi đè state bằng một bản sao cũ chỉ vì muốn xóa lock; state cũ có thể làm mất binding được ghi nhận sau đó.

## Xác minh hạ tầng và state sau lần chạy bị ngắt

Sau khi xác định không còn tiến trình cũ đang thực thi, cần xác định phần việc đã hoàn tất.

### Kiểm tra state

Các lệnh đọc thường dùng:

```bash
terraform state list
terraform state show aws_vpc.main
```

`state list` cho biết các địa chỉ đang được state quản lý. `state show` hiển thị thuộc tính của một địa chỉ cụ thể. Output có thể chứa thông tin nhạy cảm; cần bảo vệ log và terminal capture.

### Kiểm tra tài nguyên trên nền tảng

Dùng API, CLI hoặc console có kiểm soát để xác minh:

- Tài nguyên đã tồn tại hay chưa.
- Resource ID và account/region có đúng không.
- Trạng thái provisioning hiện tại là gì.
- Các thuộc tính quan trọng đã được cập nhật chưa.
- Association, route, policy, DNS hoặc endpoint có đúng không.
- Có operation bất đồng bộ nào vẫn đang chạy không.

Nếu API đã tiếp nhận một yêu cầu nhưng thao tác vẫn đang tiến hành, không gửi lại yêu cầu tạo mới một cách mù quáng. Theo dõi operation hiện có hoặc xác minh trạng thái cuối cùng trước khi retry.

### Đối chiếu bằng plan mới

Sau khi xác minh tiến trình cũ đã dừng và xử lý lock theo quy trình, tạo plan mới từ state và cấu hình hiện tại:

```bash
terraform plan -input=false -out=recovery.tfplan
terraform show -no-color recovery.tfplan
```

Plan thông thường sẽ refresh thông tin từ provider rồi so sánh cấu hình với state và trạng thái từ xa. Đọc từng hành động create, update, replace và destroy. Đặc biệt chú ý tài nguyên đã được tạo trong lần chạy bị ngắt nhưng chưa có binding trong state.

Không giả định plan mới luôn có thể tự sửa mọi tình huống. Nếu tài nguyên đã tồn tại nhưng state chưa quản lý, Terraform có thể đề xuất tạo trùng hoặc báo lỗi tên/ID đã được sử dụng. Khi đó cần xác minh đối tượng và dùng import phù hợp sau khi chắc chắn đó là tài nguyên thuộc cấu hình này.

## Khi nào được phép dùng `terraform force-unlock`?

`terraform force-unlock` xóa lock của state theo lock ID. Lệnh này không sửa cấu hình, không thay đổi resource trên cloud và không phục hồi một lần apply bị ngắt. Nó chỉ loại bỏ khóa để một thao tác khác có thể lấy lock.

Chỉ cân nhắc dùng khi tất cả điều kiện sau đã được xác nhận:

- Tiến trình Terraform tạo lock đã kết thúc hoặc chắc chắn không thể tiếp tục.
- CI/CD job tương ứng đã kết thúc và runner không còn process liên quan.
- Không có người hoặc pipeline khác đang thao tác cùng backend/workspace/state.
- Lock ID khớp chính xác với lock đang bị giữ.
- Backend, workspace và state key đã được xác nhận.
- Bằng chứng, log và backup state cần thiết đã được lưu.
- Người vận hành có thẩm quyền thực hiện thao tác theo quy trình sự cố.

Ví dụ lệnh:

```bash
terraform force-unlock LOCK_ID
```

Trong đó `LOCK_ID` phải được thay bằng ID chính xác từ thông báo lock hoặc thông tin backend đã xác minh. Terraform có thể yêu cầu xác nhận tương tác; chỉ dùng tùy chọn `-force` khi quy trình vận hành yêu cầu rõ và người thực hiện đã kiểm tra đầy đủ điều kiện.

Nếu không thể xác nhận tiến trình cũ đã dừng, không force-unlock. Hãy tiếp tục kiểm tra runner, job, backend và người đang vận hành. Nếu lock thuộc một lần chạy vẫn còn hoạt động, xóa lock có thể khiến một tiến trình khác ghi state đồng thời.

## Vì sao không nên dùng `-lock=false` để tiếp tục?

Terraform có tùy chọn `-lock=false` cho một số lệnh để bỏ qua cơ chế locking. Dùng tùy chọn này khi state đang bị khóa có thể cho phép thao tác chạy đồng thời với tiến trình khác. Kết quả có thể là state bị ghi đè, binding sai hoặc mất cập nhật.

Không dùng `-lock=false` như cách giải quyết thông báo state locked trong production. Hãy xác định chủ sở hữu lock và xử lý theo quy trình stale-lock có kiểm soát. Nếu backend không hỗ trợ locking, cần một cơ chế điều phối bên ngoài để bảo đảm chỉ một thao tác ghi state diễn ra tại một thời điểm.

## Phục hồi khi tài nguyên đã tạo nhưng chưa được ghi nhận trong state

Một tình huống khó là API đã tạo tài nguyên thành công nhưng Terraform bị ngắt trước khi binding được lưu. Sau khi lock được giải quyết, plan có thể đề xuất tạo lại tài nguyên. Nếu tên hoặc định danh đã được sử dụng, thao tác tạo có thể thất bại.

Quy trình xử lý:

1. Xác minh resource ID, loại tài nguyên, account/project, region và thuộc tính của đối tượng thực tế.
2. Xác nhận đối tượng đó được tạo bởi lần chạy bị ngắt và thuộc đúng cấu hình cần quản lý.
3. Kiểm tra không có state khác hoặc công cụ khác đang sở hữu tài nguyên.
4. Xác định resource address chính xác trong mã.
5. Kiểm tra định dạng import ID theo tài liệu provider.
6. Dùng `import` block hoặc `terraform import` theo quy trình được review.
7. Chạy plan để đồng bộ cấu hình với trạng thái thực tế.

Không import một tài nguyên chỉ vì tên giống nhau. Một tài nguyên cùng tên ở account hoặc region khác có thể không thuộc phạm vi cần quản lý. Không xóa tài nguyên thực tế để làm cho plan trở lại trạng thái xanh nếu chưa đánh giá dữ liệu và tác động.

## Phục hồi khi tài nguyên đã cập nhật một phần

Nếu resource tồn tại trong state nhưng một số thuộc tính chưa đạt cấu hình mong muốn, plan mới có thể đề xuất update tiếp. Trước khi apply, xác minh:

- Provider có đọc đúng trạng thái hiện tại không?
- API operation trước đã hoàn tất chưa?
- Có thay đổi ngoài băng xảy ra trong lúc gián đoạn không?
- Giá trị đầu vào có ổn định và giống lần chạy trước không?
- Hành động update có an toàn khi chạy lại không?
- Có thao tác replacement hoặc destroy phát sinh do trạng thái dở dang không?

Nếu plan thể hiện các thao tác có thể tiếp tục an toàn, reviewer có thể phê duyệt lần apply mới. Nếu plan đề xuất xóa hoặc thay thế tài nguyên quan trọng, cần điều tra nguyên nhân và có phương án phục hồi trước khi thực hiện.

Không giả định mọi provider/API đều có hành vi idempotent giống nhau. Một số thao tác có thể được lặp an toàn; một số thao tác tạo tài nguyên hoặc kích hoạt hành động phụ trợ cần kiểm tra trạng thái trước khi retry.

## Phân biệt unlock, reconcile và rollback

Ba hành động này giải quyết ba vấn đề khác nhau:

| Hành động | Mục tiêu | Không thực hiện điều gì |
| --- | --- | --- |
| Unlock | Cho phép một thao tác khác lấy state lock | Không sửa state hoặc tài nguyên cloud |
| Reconcile | Đưa state, mã và tài nguyên thực tế về quan hệ nhất quán | Không mặc nhiên khôi phục trạng thái trước sự cố |
| Rollback/restore | Khôi phục cấu hình, dữ liệu hoặc dịch vụ theo kế hoạch phục hồi | Không chỉ đơn giản là xóa state lock |

Một lần chạy bị ngắt thường cần điều tra, unlock nếu lock thực sự stale, rồi reconcile bằng plan mới. Rollback chỉ cần khi thay đổi đã gây tác động cần đảo ngược và có phương án phục hồi phù hợp. Không dùng state backup cũ như một cách rollback hạ tầng nếu chưa hiểu binding và trạng thái tài nguyên hiện tại.

## Quy trình xử lý sự cố hoàn chỉnh

```mermaid
flowchart TD
    A[Terraform run bị ngắt hoặc lock bị giữ] --> B[Tạm dừng pipeline ghi cùng state]
    B --> C[Xác định backend, workspace, state key và run ID]
    C --> D[Kiểm tra job, runner và Terraform process]
    D --> E{Còn tiến trình có thể thao tác?}
    E -- Có --> F[Không mở khóa; chờ hoặc dừng có kiểm soát]
    F --> D
    E -- Không --> G[Lưu log, lock metadata và backup state]
    G --> H[Kiểm tra API và tài nguyên thực tế]
    H --> I{Lock còn stale và ID đã xác minh?}
    I -- Không --> J[Tiếp tục điều tra; không force-unlock]
    I -- Có --> K[Force-unlock theo quy trình được duyệt]
    K --> L[Tạo plan mới và review hành động]
    L --> M{State và tài nguyên đã khớp?}
    M -- Không --> N[Import/reconcile hoặc phục hồi có kiểm soát]
    N --> L
    M -- Có --> O[Apply kế hoạch được phê duyệt nếu cần]
    O --> P[Kiểm tra sau apply và mở lại pipeline]
```

Trình tự này có thể cần lặp lại nếu API cloud còn xử lý bất đồng bộ hoặc có thêm sai lệch được phát hiện. Mọi thao tác state phải gắn với đúng workspace và backend.

## Ví dụ: runner bị hủy giữa lúc tạo database

Giả sử pipeline đang chạy `terraform apply` để tạo database production. Log cho thấy VPC và subnet đã hoàn tất; resource database đang ở bước tạo. Runner bị terminate và lần chạy sau báo state lock đang được giữ.

Không nên lập tức chạy `terraform force-unlock` rồi apply lại. Quy trình an toàn hơn:

1. Tạm dừng các pipeline khác có thể ghi vào production state.
2. Tra cứu run ID và xác nhận runner đã kết thúc, không còn process Terraform.
3. Đối chiếu lock ID, workspace, backend key và danh tính tạo lock.
4. Lưu log và backup state hiện tại ở nơi được bảo vệ.
5. Truy vấn API database để xác định tài nguyên đã được tạo, đang provisioning hay chưa tồn tại.
6. Nếu operation còn chạy, theo dõi đến khi có trạng thái cuối; không gửi yêu cầu tạo mới.
7. Khi đã xác nhận lock stale, mở khóa đúng lock ID theo quy trình.
8. Chạy `terraform state list` và `terraform state show` để xem binding hiện có.
9. Tạo plan mới và kiểm tra Terraform có nhận diện database hay đề xuất tạo trùng.
10. Nếu database tồn tại nhưng chưa có binding, xác minh owner và import vào đúng resource address; nếu binding đã có, xem plan có thể tiếp tục cập nhật an toàn không.
11. Review plan, apply nếu được phê duyệt và kiểm tra endpoint, network, encryption, backup cùng kết nối ứng dụng.
12. Chỉ mở lại pipeline ghi state sau khi trạng thái đã được xác minh và có một nguồn điều phối rõ ràng.

Nếu database được tạo thành công và đã có binding trong state, lần apply tiếp theo có thể chỉ cần hoàn tất các thay đổi còn thiếu hoặc không có thay đổi. Nếu database chưa tồn tại, plan có thể đề xuất tạo mới. Nếu API vẫn đang xử lý, cần chờ và xác minh trước khi quyết định.

## Phòng ngừa lần chạy bị ngắt gây khó phục hồi

Có thể giảm rủi ro bằng cách thiết kế pipeline và môi trường thực thi phù hợp:

- Dùng runner ổn định, có timeout hợp lý và log được lưu bên ngoài vòng đời runner.
- Đặt `-lock-timeout` để Terraform chờ lock trong khoảng thời gian có giới hạn thay vì thất bại ngay khi có thao tác ngắn đang chạy.
- Không chạy nhiều apply đồng thời trên cùng state; dùng concurrency group theo backend/workspace/state key.
- Tách state theo ranh giới sở hữu và vòng đời phù hợp, tránh state quá rộng.
- Dùng backend có locking, versioning/backup và khả năng phục hồi được tổ chức hỗ trợ.
- Giữ provider version ổn định qua `.terraform.lock.hcl`.
- Thiết kế resource và script có thể chạy lặp an toàn khi phù hợp.
- Theo dõi operation bất đồng bộ bằng waiter/polling có timeout.
- Lưu run ID, commit, plan artifact, trạng thái apply và resource ID để điều tra.
- Có runbook cho lock stale, apply bị ngắt, import và state recovery.
- Thực hành phục hồi trong môi trường thử nghiệm để xác nhận quyền, backup và các bước thực sự hoạt động.

`-lock-timeout=5m` là ví dụ đặt thời gian chờ lấy lock:

```bash
terraform plan -lock-timeout=5m
```

Thời gian phù hợp phụ thuộc thời lượng apply và quy trình điều phối. Tăng timeout chỉ làm tiến trình chờ lâu hơn; nó không sửa một lock stale hoặc giải quyết hai pipeline cạnh tranh liên tục.

## Checklist trước khi mở khóa state

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Đúng backend và workspace chưa? | Backend config, workspace/state key và môi trường |
| Lần chạy cũ thuộc job nào? | Run ID, commit SHA, runner và log |
| Process Terraform cũ đã kết thúc chưa? | Job terminal state và xác minh runner/process |
| Có pipeline hoặc người khác đang thao tác state không? | Concurrency status và xác nhận owner |
| Lock ID có khớp lock đang giữ không? | Lock metadata và thông báo lỗi |
| State backup đã được bảo vệ chưa? | Snapshot/version hoặc backup theo quy trình |
| Tài nguyên thực tế đã được kiểm tra chưa? | API response, resource ID và provisioning status |
| Có thao tác cloud bất đồng bộ còn chạy không? | Operation status hoặc xác minh từ provider |
| State đã được đối chiếu chưa? | State list/show và plan mới |
| Có biết cần import, reconcile hay rollback không? | Kế hoạch phục hồi được review |
| Ai có thẩm quyền mở khóa? | Incident owner/approval theo chính sách |

Nếu bất kỳ câu hỏi trọng yếu nào chưa có câu trả lời, chưa đủ cơ sở để force-unlock. Tiếp tục điều tra hoặc nhờ owner của backend/CI runner hỗ trợ.

## Những sai lầm thường gặp

- **Force-unlock ngay khi thấy thông báo state locked.** Lock có thể thuộc tiến trình vẫn đang chạy.
- **Dựa vào thời gian lock để kết luận stale.** Apply hợp lệ có thể kéo dài; cần xác minh process và operation.
- **Dùng `-lock=false` để né khóa.** Có thể tạo ghi đồng thời và làm hỏng tính nhất quán của state.
- **Cho rằng cancel pipeline đồng nghĩa API đã dừng.** Cloud operation có thể tiếp tục sau khi runner bị hủy.
- **Apply lại ngay mà không kiểm tra tài nguyên.** Có thể tạo trùng hoặc xung đột với đối tượng đã tồn tại.
- **Khôi phục state cũ một cách mù quáng.** Có thể xóa binding của tài nguyên đã được tạo hoặc cập nhật sau snapshot.
- **Dùng state rm để sửa mọi trường hợp lệch state.** Xóa binding không xóa tài nguyên và có thể khiến Terraform đề xuất tạo lại.
- **Import tài nguyên chỉ dựa trên tên.** Cần xác minh account, region, resource ID và owner.
- **Không bảo vệ backup/log.** State và plan có thể chứa dữ liệu nhạy cảm.
- **Mở lại pipeline trước khi reconcile xong.** Một job khác có thể thay đổi state trong khi sự cố vẫn chưa được giải quyết.

## Bài tập tự kiểm tra

Một lần apply production bị runner terminate. Log cuối cùng cho thấy Terraform đã gửi yêu cầu tạo load balancer nhưng chưa ghi nhận kết quả. Pipeline mới báo lock đang được giữ. API cloud cho thấy load balancer có ID và đang ở trạng thái provisioning.

Hãy xác định:

1. Vì sao chưa nên force-unlock ngay khi thấy lock?
2. Cần kiểm tra những thông tin nào để xác nhận runner cũ không còn hoạt động?
3. Vì sao API operation đang provisioning có nghĩa là không nên gửi yêu cầu tạo load balancer mới?
4. Cần bảo vệ những artifact nào trước khi thao tác state?
5. Sau khi lock được xác nhận stale và mở khóa, cần kiểm tra state và plan ra sao?
6. Nếu load balancer tồn tại nhưng chưa có binding trong state, cần xác minh điều gì trước khi import?
7. Bằng chứng nào cho phép mở lại pipeline ghi state?

Gợi ý: xác nhận job và process cũ đã kết thúc; xác định đúng backend, workspace và lock ID; lưu log và backup state; theo dõi operation đến trạng thái cuối; sau đó kiểm tra state và tạo plan mới. Nếu tài nguyên đã tồn tại mà state chưa quản lý, xác minh đúng account, region, ID và owner rồi mới import. Chỉ tiếp tục khi plan mới phản ánh đúng tài nguyên và không còn tiến trình ghi state cạnh tranh.

Khi một lần chạy IaC bị ngắt, hãy **xác minh tiến trình trước, bảo vệ state, kiểm tra tài nguyên thực tế, rồi mới quyết định mở khóa và reconcile**. State lock là cơ chế ngăn ghi đồng thời; force-unlock chỉ giải phóng khóa stale đã được xác minh. Cách xử lý có bằng chứng giúp tránh xung đột state, tạo tài nguyên trùng và biến một lần gián đoạn pipeline thành sự cố hạ tầng lớn hơn.
