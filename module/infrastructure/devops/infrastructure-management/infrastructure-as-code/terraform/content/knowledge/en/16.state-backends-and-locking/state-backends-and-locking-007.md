# Sử dụng force-unlock chỉ sau khi xác minh không còn tiến trình sở hữu

## 1. Vì sao Terraform khóa state?

Terraform state là dữ liệu dùng để ánh xạ cấu hình với tài nguyên thực tế. Khi hai tiến trình cùng đọc rồi ghi state trong lúc triển khai, một tiến trình có thể ghi đè thông tin mà tiến trình kia vừa cập nhật. Hậu quả có thể là state không còn phản ánh đúng tài nguyên, lần plan tiếp theo đề xuất tạo lại hoặc xóa nhầm đối tượng, hoặc nhóm vận hành mất khả năng quản lý một phần hạ tầng.

Để hạn chế tình huống đó, các backend hỗ trợ locking cho phép Terraform khóa state trong những thao tác cần bảo vệ. Khi một tiến trình đang giữ khóa, tiến trình khác cần chờ hoặc bị từ chối thay vì cùng ghi state.

Trong điều kiện bình thường, Terraform tự lấy khóa khi cần và tự giải phóng sau khi thao tác kết thúc. Nếu tiến trình bị dừng bất thường, máy chạy bị mất kết nối hoặc việc giải phóng khóa không hoàn tất, state có thể còn một lock record dù không còn tiến trình thực sự làm việc. Khi đó, `terraform force-unlock` có thể được dùng để gỡ khóa bị bỏ lại.

Đây là thao tác quản trị nhạy cảm. Chỉ thực hiện sau khi xác minh chắc chắn không còn tiến trình Terraform sở hữu khóa. Nếu tiến trình cũ vẫn đang chạy, gỡ khóa có thể cho phép một tiến trình khác ghi state đồng thời và làm hỏng tính nhất quán của dữ liệu quản lý.

## 2. Cơ chế state locking hoạt động như thế nào?

Khi backend hỗ trợ state locking, Terraform yêu cầu backend cấp khóa trước khi thực hiện thao tác cần bảo vệ. Backend lưu hoặc quản lý thông tin khóa để các tiến trình khác biết state đang được sử dụng.

Một lock record thường có thể chứa các thông tin như:

- Lock ID: định danh duy nhất của lần khóa.
- Operation: loại thao tác đang thực hiện, ví dụ plan hoặc apply.
- Who: thông tin tiến trình hoặc người dùng đã lấy khóa.
- Created: thời điểm khóa được tạo.
- Path: vị trí state hoặc đối tượng backend liên quan.
- Version: phiên bản Terraform CLI tạo khóa.

Các trường cụ thể và cách backend lưu chúng có thể khác nhau. Thông tin khóa thường xuất hiện trong thông báo lỗi khi một tiến trình khác không thể lấy khóa. Hãy lưu lại Lock ID nguyên vẹn và các chi tiết liên quan để điều tra.

Ví dụ thông báo khóa đang được giữ có thể cho biết thao tác, người sở hữu, thời điểm tạo và Lock ID. Thông tin này giúp xác định tiến trình nào cần được kiểm tra. Thời gian khóa lâu không tự chứng minh khóa đã bị bỏ lại; một apply có thể hợp lệ đang chạy lâu do API cloud hoặc thao tác tạo tài nguyên mất thời gian.

## 3. Khi nào force-unlock là phù hợp?

`terraform force-unlock LOCK_ID` gỡ khóa state được xác định bởi Lock ID trong cấu hình backend hiện tại. Trường hợp phù hợp thường là:

- Tiến trình Terraform đã kết thúc bất thường và không còn hoạt động.
- Máy hoặc runner sở hữu khóa đã bị dừng, mất hoặc bị hủy.
- CI job đã kết thúc nhưng backend vẫn còn lock record.
- Người vận hành đã xác minh không còn thao tác plan/apply/state đang chạy trên cùng state.
- Backend và workspace đích đã được xác nhận chính xác.

Ví dụ, một runner CI bị hủy cưỡng bức khi apply đang chạy. Sau khi xác minh job đã kết thúc, runner không còn tiến trình Terraform và không có người vận hành nào tiếp tục thao tác trên state, lock record vẫn tồn tại. Khi đó có thể cần force-unlock để khôi phục khả năng làm việc.

Force-unlock không phải cách xử lý mặc định cho mọi lỗi khóa. Nếu tiến trình đang chạy, nếu chưa xác định được người sở hữu hoặc nếu chỉ có một cảnh báo timeout, hãy tiếp tục điều tra và chờ thay vì gỡ khóa.

## 4. Khi nào tuyệt đối không nên force-unlock?

Không gỡ khóa khi có bằng chứng hoặc khả năng hợp lý rằng tiến trình sở hữu vẫn đang hoạt động:

- Pipeline apply vẫn ở trạng thái running hoặc đang chờ thao tác cloud hoàn tất.
- Một terminal hoặc máy vận hành khác đang chạy Terraform trên cùng backend/workspace.
- Log cho thấy thao tác vẫn đang gửi yêu cầu đến provider.
- Người sở hữu khóa chưa xác nhận đã dừng tiến trình.
- Chỉ vì lock đã tồn tại lâu mà chưa kiểm tra tiến trình.
- Chưa biết khóa thuộc backend, workspace hoặc state nào.

Không dùng force-unlock để giải quyết xung đột do nhiều người cùng triển khai. Hãy phối hợp để xác định tiến trình đang giữ khóa, đợi nó hoàn tất hoặc yêu cầu chủ sở hữu dừng theo quy trình. Nếu cần chạy thao tác mới, đợi khóa được tiến trình hiện tại giải phóng tự động.

## 5. Quy trình xác minh chủ sở hữu khóa

Trước khi chạy lệnh gỡ khóa, cần thu thập bằng chứng từ nhiều nguồn. Không chỉ dựa vào tuổi của lock record hoặc tên máy được ghi trong thông báo.

### 5.1. Xác nhận đúng cấu hình backend và workspace

Trong thư mục root module dự kiến, kiểm tra cấu hình backend, môi trường và workspace:

```bash
terraform workspace show
terraform workspace list
```

Đối chiếu workspace với môi trường mục tiêu và quy ước backend của nhóm. Cùng một repository có thể có nhiều backend hoặc nhiều workspace; một lệnh force-unlock chạy nhầm cấu hình có thể tác động đến state khác hoặc không tìm thấy đúng lock.

Không thay đổi backend hoặc workspace trong lúc đang điều tra khóa. Trước tiên cần xác định state nào đang bị khóa và dùng đúng cấu hình đó để kiểm tra.

### 5.2. Kiểm tra pipeline và runner

Nếu khóa được tạo bởi CI/CD, kiểm tra pipeline run tương ứng:

- Job tạo khóa đang running, pending, canceled, failed hay completed?
- Runner có còn thực thi command Terraform không?
- Job có đang trong giai đoạn apply, refresh, state migration hoặc post-processing không?
- Có retry hoặc job khác đang thao tác trên cùng state không?
- Log cuối cùng cho biết tiến trình đã kết thúc hay chỉ ngừng xuất log?

Trạng thái job `canceled` hoặc `failed` là một dấu hiệu để điều tra, nhưng vẫn cần xác minh runner và tiến trình con đã kết thúc. Một job có thể bị hủy ở giao diện trong khi tiến trình hoặc runner còn xử lý dở.

### 5.3. Kiểm tra máy hoặc terminal đã chạy Terraform

Nếu khóa được tạo từ máy của người vận hành, liên hệ chủ sở hữu hoặc kiểm tra phiên làm việc tương ứng:

- Terminal có còn lệnh Terraform chạy không?
- Tiến trình Terraform có còn tồn tại trên máy/runner không?
- Máy có đang mất kết nối tạm thời hoặc ngủ đông không?
- Có phiên remote shell, agent hoặc tác vụ tự động khác đang tiếp tục chạy không?

Không kết luận tiến trình đã dừng chỉ vì terminal không hiển thị output mới. Terraform có thể đang chờ provider hoặc API phản hồi.

### 5.4. Đối chiếu lock metadata và log

So sánh Lock ID, người sở hữu, operation, thời điểm tạo và backend path với pipeline/terminal đã xác định. Dùng log backend hoặc hệ thống audit nếu cần. Nếu metadata chỉ đến một runner không còn tồn tại, vẫn phải xác nhận runner đó đã bị kết thúc và không có tiến trình thay thế đang tiếp tục cùng thao tác.

Thời điểm tạo khóa chỉ là dữ kiện hỗ trợ. Một thao tác có thể chạy lâu hơn dự kiến; tuổi khóa không phải tiêu chí duy nhất để force-unlock.

## 6. Lệnh terraform force-unlock

Cú pháp cơ bản:

```bash
terraform force-unlock LOCK_ID
```

Thay `LOCK_ID` bằng đúng định danh lấy từ thông báo khóa hoặc metadata đã xác minh. Terraform thường yêu cầu xác nhận tương tác trước khi gỡ khóa.

Ví dụ minh họa:

```bash
terraform force-unlock 4f2a7b19-8c31-4c22-ae60-123456789abc
```

Không tự tạo Lock ID và không sao chép một ID từ state hoặc môi trường khác. Lock ID xác định khóa cụ thể mà Terraform được yêu cầu gỡ.

Tùy chọn `-force` bỏ qua bước xác nhận tương tác:

```bash
terraform force-unlock -force LOCK_ID
```

`-force` không làm cho thao tác an toàn hơn và không thay thế bước xác minh chủ sở hữu. Nó chỉ bỏ qua prompt xác nhận. Chỉ dùng khi quy trình tự động hóa có kiểm soát yêu cầu và tất cả điều kiện xác minh đã được đáp ứng; với thao tác thủ công, nên giữ bước xác nhận để giảm nguy cơ gõ nhầm.

Lệnh này chỉ gỡ state lock. Nó không sửa cấu hình, không khôi phục state và không tạo/xóa tài nguyên cloud. Sau khi gỡ khóa, tiến trình Terraform mới có thể lấy khóa và tiếp tục thao tác state.

## 7. Hiểu Lock ID và bảo vệ đúng khóa

Lock ID là định danh của lần khóa, không phải ID của workspace, resource hay backend. Terraform yêu cầu Lock ID để tránh gỡ nhầm một khóa khác. Nếu ID cung cấp không khớp với khóa hiện tại, lệnh có thể bị từ chối.

Khi nhận thông báo khóa, ghi lại:

| Thông tin | Mục đích |
| --- | --- |
| Lock ID | Chọn đúng khóa cần xác minh/gỡ |
| Backend và state path | Xác định đối tượng state |
| Workspace | Xác định phạm vi môi trường |
| Operation | Biết tiến trình đang thực hiện loại thao tác nào |
| Who | Tìm máy, runner hoặc người sở hữu |
| Created | Đối chiếu thời gian với lịch sử pipeline/terminal |
| Version | Hỗ trợ điều tra phiên bản CLI tạo khóa |

Không chia sẻ thông tin xác thực backend hoặc dữ liệu nhạy cảm khi gửi lock metadata vào ticket. Chỉ lưu các trường cần thiết để truy vết theo chính sách nội bộ.

## 8. Điều gì xảy ra nếu gỡ khóa khi tiến trình vẫn chạy?

Giả sử tiến trình A đang apply và giữ khóa. Người vận hành B thấy thông báo lock, cho rằng khóa cũ và chạy force-unlock. Backend giải phóng khóa dù A vẫn còn hoạt động. Sau đó B chạy một thao tác Terraform khác và lấy được khóa mới.

Lúc này A và B có thể cùng tác động đến một state hoặc cùng đọc/ghi tài nguyên. Một tiến trình có thể ghi state dựa trên snapshot cũ trong khi tiến trình còn lại đã cập nhật state. Điều đó tạo nguy cơ:

- State bị ghi đè hoặc mất cập nhật mới.
- Terraform mất ánh xạ đúng giữa resource address và tài nguyên thực tế.
- Lần plan tiếp theo đề xuất tạo lại hoặc xóa tài nguyên ngoài ý muốn.
- Hai lần apply cùng thay đổi một tài nguyên theo các mục tiêu khác nhau.
- Nhóm vận hành không xác định được thao tác nào là nguồn của state hiện tại.

Đây là lý do cần xác minh không còn tiến trình sở hữu trước khi gỡ khóa. Force-unlock không dừng tiến trình cũ và không tự đồng bộ các lần ghi state.

## 9. Phân biệt force-unlock với các cách xử lý khác

| Tình huống | Cách xử lý phù hợp | Vì sao |
| --- | --- | --- |
| Tiến trình Terraform vẫn chạy | Chờ hoàn tất hoặc phối hợp với chủ sở hữu | Khóa còn hợp lệ và đang bảo vệ state |
| Lock contention tạm thời | Chờ hoặc dùng `-lock-timeout` cho lần chạy sau | Không cần gỡ khóa hợp lệ |
| Runner bị dừng, tiến trình đã kết thúc, lock record còn tồn tại | Xác minh rồi dùng `terraform force-unlock LOCK_ID` | Khóa bị bỏ lại không còn chủ sở hữu |
| Không xác định được backend/workspace | Dừng và xác minh cấu hình | Tránh gỡ nhầm khóa ở môi trường khác |
| State có vẻ không nhất quán sau sự cố | Backup, kiểm tra state/plan và quy trình recovery | Gỡ khóa không sửa nội dung state |
| Nhiều người chạy apply cùng lúc | Điều phối lịch triển khai và phân quyền | Force-unlock không giải quyết xung đột vận hành |

Nếu chỉ muốn chờ khóa được giải phóng, có thể dùng `-lock-timeout` ở lệnh Terraform hỗ trợ tùy chọn này, ví dụ:

```bash
terraform plan -lock-timeout=5m
```

Tùy chọn này yêu cầu Terraform chờ tối đa khoảng thời gian chỉ định để lấy khóa. Nó không gỡ khóa và không làm tiến trình đang giữ khóa kết thúc.

Không dùng `-lock=false` như cách né lock contention. Tắt locking có thể cho phép các thao tác cạnh tranh ghi cùng state, làm mất lớp bảo vệ quan trọng.

## 10. Quy trình an toàn trước, trong và sau force-unlock

### Trước khi gỡ khóa

1. Dừng các lần chạy Terraform mới trên cùng state.
2. Xác nhận đúng root module, backend, state path và workspace.
3. Lấy Lock ID và metadata từ thông báo hoặc backend log.
4. Xác định pipeline run, runner, terminal hoặc người sở hữu khóa.
5. Xác nhận tiến trình Terraform đã kết thúc hoàn toàn.
6. Xác nhận không có tiến trình retry hoặc tiến trình khác đang thao tác cùng state.
7. Ghi lại lý do cần gỡ khóa và bằng chứng xác minh.

### Khi gỡ khóa

1. Dùng đúng backend/workspace đã xác minh.
2. Chạy `terraform force-unlock LOCK_ID`.
3. Kiểm tra Lock ID được nhập chính xác và đọc prompt xác nhận.
4. Chỉ xác nhận sau khi đã đối chiếu lại bằng chứng không còn tiến trình sở hữu.
5. Ghi nhận người thực hiện, thời gian, Lock ID và kết quả.

### Sau khi gỡ khóa

1. Xác nhận thao tác force-unlock hoàn tất và khóa không còn được giữ.
2. Kiểm tra không có pipeline hoặc người dùng khác bắt đầu thao tác cùng state ngoài kế hoạch.
3. Chạy `terraform plan` để đánh giá state và cấu hình hiện tại.
4. Review các thay đổi bất thường trước khi cho phép apply.
5. Nếu phát hiện state có vấn đề, dừng triển khai và dùng quy trình backup/recovery phù hợp.
6. Ghi lại kết quả trong ticket hoặc audit log.

Gỡ khóa thành công không đồng nghĩa state đã đúng. Plan sau đó là bước kiểm tra cần thiết để đánh giá Terraform sẽ làm gì với state hiện tại.

## 11. Ví dụ tình huống: CI runner bị hủy giữa apply

Một pipeline production chạy `terraform apply`. Backend cấp Lock ID `4f2a...` cho runner `deploy-prod-17`. Trong lúc apply, runner bị mất máy do sự cố hạ tầng CI. Một pipeline khác được kích hoạt và nhận thông báo state đang bị khóa.

Không nên chạy force-unlock ngay khi thấy lỗi. Người vận hành cần:

1. Mở pipeline run đã tạo khóa và xác nhận trạng thái cuối cùng.
2. Kiểm tra runner `deploy-prod-17` đã bị dừng hoặc bị hủy hoàn toàn.
3. Xác minh không còn tiến trình Terraform con đang chạy trên runner hoặc máy điều phối.
4. Kiểm tra log backend và Lock ID có khớp với state/workspace production đang bị khóa không.
5. Xác nhận không có người vận hành nào đang tiếp tục apply từ một phiên terminal khác.
6. Ghi lại bằng chứng và xin xác nhận theo quy trình vận hành nếu môi trường yêu cầu phê duyệt.
7. Chạy `terraform force-unlock 4f2a...` trong đúng cấu hình backend/workspace.
8. Chạy plan để xem trạng thái hạ tầng sau lần apply bị gián đoạn.

Nếu runner chỉ mất kết nối tạm thời và có thể tiếp tục thao tác, cần chờ hoặc phối hợp khôi phục runner thay vì gỡ khóa. Nếu không xác định được tiến trình có còn hoạt động hay không, trạng thái là chưa đủ bằng chứng để force-unlock.

## 12. Audit trail cho thao tác force-unlock

Force-unlock nên được xem là một thao tác quản trị state có thể ảnh hưởng đến toàn bộ quy trình triển khai. Bản ghi audit cần có:

- Ticket hoặc incident ID và lý do gỡ khóa.
- Backend, state path và workspace đã xác minh.
- Lock ID, operation, người sở hữu và thời điểm tạo khóa.
- Pipeline run/runner hoặc terminal đã được kiểm tra.
- Bằng chứng tiến trình sở hữu đã kết thúc.
- Danh tính người phê duyệt nếu chính sách yêu cầu.
- Danh tính người thực hiện, thời điểm và kết quả force-unlock.
- Kết quả plan sau khi gỡ khóa và các bước recovery tiếp theo nếu có.

Không ghi credential hoặc nội dung state vào audit record. Nếu cần đính kèm log, hãy kiểm tra và loại bỏ secret trước khi lưu vào hệ thống ticket có nhiều người truy cập.

## 13. Những lỗi thường gặp

| Lỗi | Rủi ro | Cách xử lý |
| --- | --- | --- |
| Force-unlock chỉ vì lock tồn tại lâu | Có thể gỡ khóa của apply vẫn chạy | Xác minh tiến trình và runner trước |
| Chỉ nhìn trạng thái pipeline canceled | Runner hoặc tiến trình con có thể còn hoạt động | Kiểm tra tiến trình thực tế và log cuối cùng |
| Dùng Lock ID từ thông báo cũ | Có thể nhầm lần khóa hoặc state khác | Lấy và đối chiếu Lock ID hiện tại |
| Chạy trong sai workspace/backend | Tác động nhầm môi trường hoặc không tìm thấy khóa | Xác nhận backend, path và workspace |
| Dùng `-force` mà bỏ qua xác minh | Bỏ prompt nhưng không làm thao tác an toàn hơn | Giữ bước xác nhận và tuân thủ quy trình |
| Dùng `-lock=false` để chạy tiếp | Có thể tạo ghi đồng thời lên state | Chờ khóa hoặc xử lý lock stale đúng quy trình |
| Nghĩ force-unlock sửa state | State vẫn có thể chưa nhất quán sau sự cố | Chạy plan, kiểm tra backup và recovery nếu cần |
| Không ghi lại người thực hiện | Mất khả năng truy vết thao tác quản trị | Lưu audit trail cùng ticket/incident |

## 14. Checklist quyết định có được force-unlock hay không

- [ ] Đã xác nhận đúng backend và state path.
- [ ] Đã xác nhận đúng workspace và môi trường.
- [ ] Đã lấy đúng Lock ID của khóa hiện tại.
- [ ] Đã xác định operation và người/runner sở hữu khóa.
- [ ] Pipeline run đã kết thúc và runner không còn thực thi.
- [ ] Không còn tiến trình Terraform trên máy/terminal/agent liên quan.
- [ ] Không có tiến trình retry hoặc người dùng khác đang thao tác cùng state.
- [ ] Có bằng chứng đủ mạnh rằng lock record bị bỏ lại.
- [ ] Có ticket hoặc ghi nhận lý do và người chịu trách nhiệm.
- [ ] Đã hiểu force-unlock chỉ gỡ khóa, không sửa state.
- [ ] Đã chuẩn bị kiểm tra plan sau khi gỡ khóa.

Nếu bất kỳ điều kiện quan trọng nào chưa xác minh được, không tiếp tục force-unlock. Hãy giữ nguyên khóa, phối hợp với chủ sở hữu và điều tra thêm.

## 15. Kết luận

`terraform force-unlock LOCK_ID` dùng để gỡ một state lock bị bỏ lại sau khi tiến trình sở hữu đã kết thúc bất thường. Lệnh này không dừng tiến trình Terraform, không khôi phục state và không thay đổi tài nguyên cloud. Nếu gỡ khóa khi tiến trình cũ vẫn chạy, các thao tác khác có thể ghi state đồng thời và làm mất tính nhất quán.

Trước khi force-unlock, phải xác nhận đúng backend, state path, workspace và Lock ID; kiểm tra pipeline, runner, terminal và tiến trình thực tế; đồng thời ghi lại bằng chứng không còn chủ sở hữu. Sau khi gỡ khóa, chạy plan để đánh giá state và lưu audit trail. Khi chưa thể chứng minh tiến trình đã kết thúc, hãy chờ và điều tra thay vì gỡ khóa.
