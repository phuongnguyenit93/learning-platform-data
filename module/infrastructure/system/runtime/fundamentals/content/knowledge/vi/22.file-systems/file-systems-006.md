# Bộ đệm tệp, flush và yêu cầu đồng bộ dữ liệu bền vững

## 1. Vì sao ghi tệp thành công chưa chắc dữ liệu đã bền vững?

Một chương trình có thể gọi thao tác ghi tệp và nhận kết quả thành công, nhưng dữ liệu vẫn đang nằm trong buffer của runtime, cache của hệ điều hành hoặc cache dễ mất của thiết bị lưu trữ. Nếu process bị crash, hệ điều hành gặp sự cố hoặc máy mất điện trước khi dữ liệu được ghi tới tầng lưu trữ bền vững, phần dữ liệu mới có thể bị mất.

Để hiểu đúng điều này, cần phân biệt:

- **Buffering (đệm dữ liệu):** giữ dữ liệu tạm thời để gom thao tác, giảm số lần gọi hệ điều hành hoặc cải thiện hiệu năng.
- **Flush (đẩy buffer):** chuyển dữ liệu khỏi một buffer tới tầng tiếp theo. Flush một buffer không mặc nhiên đồng nghĩa dữ liệu đã nằm bền vững trên thiết bị.
- **Synchronization to storage (đồng bộ xuống lưu trữ):** yêu cầu hệ thống hoàn tất việc ghi dữ liệu và metadata cần thiết theo hợp đồng của API/filesystem/thiết bị.
- **Durability (tính bền vững):** dữ liệu đã được xác nhận là có thể tồn tại qua loại sự cố mà hệ thống cam kết bảo vệ, ví dụ process crash, OS crash hoặc mất điện.

Bài học thuộc chương **Hệ thống tệp** của **RUNTIME_FUNDAMENTALS** — tìm hiểu runtime độc lập với ngôn ngữ lập trình. Runtime trong bài là runtime của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình nào. Các nguyên lý áp dụng cho runtime native, máy ảo, thư viện I/O, filesystem, database, server và ứng dụng desktop.

**Ý chính:** cần biết dữ liệu đang nằm ở tầng buffer nào, thao tác flush/sync bảo đảm điều gì, và ứng dụng cần chịu được loại sự cố nào. Không nên dùng từ «đã ghi» như thể mọi tầng đều đã hoàn tất.

## 2. Các tầng buffer trên đường ghi tệp

Một thao tác ghi có thể đi qua nhiều tầng:

```text
Application data
      |
      v
Application / runtime buffer
      |
      | flush
      v
Kernel filesystem cache / page cache
      |
      | writeback / sync request
      v
Block layer / driver / controller
      |
      v
Device volatile write cache
      |
      | device flush / FUA (nếu được hỗ trợ)
      v
Persistent storage medium
```

Đây là mô hình khái quát. Một số đường I/O có thể bỏ qua hoặc kết hợp một vài tầng, dùng direct I/O, memory mapping, DMA, network filesystem hoặc storage controller riêng. Điều quan trọng là **mỗi tầng có thể xác nhận hoàn tất ở một mức khác nhau**.

### Ứng dụng/runtime buffer

Thư viện hoặc runtime có thể giữ dữ liệu trong bộ nhớ của process. Ví dụ, một thư viện buffered I/O gom nhiều lần ghi nhỏ thành một lần ghi lớn hơn. Khi dữ liệu còn ở đây, kernel thậm chí có thể chưa nhận được dữ liệu.

### Kernel page cache

Hệ điều hành có thể giữ nội dung tệp trong RAM để phục vụ đọc/ghi hiệu quả. Một system call ghi thành công thường có thể chỉ có nghĩa dữ liệu đã được chấp nhận vào cache của kernel; việc ghi xuống thiết bị được thực hiện sau đó.

### Device/controller cache

Ổ lưu trữ hoặc controller có thể có cache ghi riêng. Thiết bị có thể báo hoàn tất khi dữ liệu mới chỉ nằm trong cache dễ mất, tùy cấu hình và hợp đồng của thiết bị.

### Persistent medium

Đây là tầng lưu trữ có khả năng giữ dữ liệu qua loại mất điện/sự cố mà thiết bị được thiết kế để chịu. Cần xem loại thiết bị, cache protection, firmware và lệnh đồng bộ mà hệ điều hành sử dụng.

## 3. Buffering giúp cải thiện điều gì?

Buffering thường được dùng để:

- Gom nhiều lần ghi nhỏ thành batch lớn hơn.
- Giảm số lần system call và chi phí chuyển user mode/kernel mode.
- Tách tốc độ producer và storage trong giới hạn bộ nhớ.
- Giảm số lần truy cập thiết bị hoặc tối ưu kích thước I/O.
- Giữ dữ liệu đọc gần ứng dụng để tái sử dụng.

Ví dụ, thay vì ghi từng byte:

    write(file, one_byte)
    write(file, one_byte)
    write(file, one_byte)

runtime có thể gom dữ liệu:

    append_to_buffer(data)
    append_to_buffer(data)
    append_to_buffer(data)
    flush_buffer(file)

Gom dữ liệu thường giảm overhead, nhưng làm tăng khoảng thời gian dữ liệu chưa được đẩy xuống tầng kế tiếp. Buffer càng lớn hoặc flush càng thưa, chương trình càng cần chính sách xử lý crash và giới hạn bộ nhớ rõ ràng.

## 4. Các kiểu buffering phổ biến

| Kiểu | Cách hoạt động | Đánh đổi |
| --- | --- | --- |
| **Full buffering** | Ghi khi buffer đầy hoặc được flush/đóng theo API | Hiệu quả với nhiều lần ghi nhỏ; dữ liệu có thể nằm trong buffer lâu |
| **Line buffering** | Thường flush khi gặp ký tự xuống dòng hoặc điều kiện tương ứng | Hữu ích với output dạng dòng; không phù hợp mọi loại dữ liệu |
| **Unbuffered** | API không giữ buffer user-space đáng kể cho mỗi lần ghi | Có thể tăng số system call; vẫn có thể đi qua kernel/device cache |
| **Application-managed batching** | Ứng dụng tự gom record hoặc chunk trước khi ghi | Kiểm soát batch tốt hơn; phải quản lý memory và flush |
| **Kernel page cache** | Kernel giữ trang dữ liệu để đọc/ghi và writeback | Tăng hiệu năng chung; write success chưa nhất thiết là durable |

«Unbuffered» ở cấp thư viện không có nghĩa toàn bộ hệ thống không còn buffer. Kernel, controller hoặc thiết bị vẫn có thể cache dữ liệu.

## 5. Flush là gì?

**Flush** là yêu cầu đẩy dữ liệu khỏi một buffer cụ thể tới tầng kế tiếp. Ý nghĩa chính xác phụ thuộc API và tầng được flush.

Ví dụ:

- Flush buffer của thư viện: chuyển dữ liệu từ user-space buffer tới kernel.
- Flush một stream: yêu cầu thư viện đẩy dữ liệu đang giữ trong stream.
- Flush buffer của một thiết bị: có thể yêu cầu thiết bị ghi cache nội bộ xuống media theo contract riêng.

Vì vậy, khi đọc API, cần hỏi: **flush buffer nào, tới đâu, và có bảo đảm durability nào?**

### Flush user-space không đồng nghĩa sync storage

Một thao tác flush của thư viện thường chỉ bảo đảm dữ liệu đã được chuyển xuống hệ điều hành hoặc handle bên dưới. Kernel vẫn có thể giữ dữ liệu trong page cache và ghi xuống thiết bị sau đó.

    application buffer
          |
          | library flush
          v
    kernel page cache
          |
          | filesystem sync
          v
    storage stack / device

Không nên coi hai mũi tên này là cùng một thao tác.

## 6. Write thành công có thể chỉ là chấp nhận dữ liệu

Một lời gọi ghi trả về thành công có thể có nghĩa:

- Dữ liệu đã được sao chép vào buffer của thư viện.
- Dữ liệu đã được kernel chấp nhận.
- Một phần hoặc toàn bộ dữ liệu đã được ghi vào cache thiết bị.
- Thiết bị đã xác nhận hoàn tất theo một mức bảo đảm nhất định.

Ý nghĩa cụ thể phụ thuộc API. Với các API buffered I/O thông thường, write success thường không tự chứng minh dữ liệu đã được ghi bền vững xuống media.

### Ba câu hỏi cần tách

1. **Đã chấp nhận chưa?** API đã nhận dữ liệu từ ứng dụng chưa?
2. **Đã ghi xuống tầng dưới chưa?** Buffer ở runtime/kernel đã được đẩy đi chưa?
3. **Đã durable chưa?** Dữ liệu và metadata cần thiết đã được đồng bộ tới mức bảo đảm cần thiết chưa?

Một hệ thống có thể trả lời «có» cho câu hỏi đầu nhưng chưa cho hai câu sau.

## 7. Đồng bộ dữ liệu xuống storage

Hệ điều hành thường cung cấp API yêu cầu đồng bộ dữ liệu tệp và/hoặc metadata xuống thiết bị. Trên các hệ thống kiểu POSIX, những API thường gặp gồm:

- **fsync:** yêu cầu đồng bộ dữ liệu của tệp cùng metadata cần thiết theo semantics của hệ thống.
- **fdatasync:** tập trung vào dữ liệu tệp và metadata cần thiết để đọc lại dữ liệu đó, có thể tránh đồng bộ một số metadata không cần thiết.

Trên Windows, API như **FlushFileBuffers** có vai trò yêu cầu flush buffer liên quan tới handle theo contract nền tảng. Tên API và mức bảo đảm không hoàn toàn hoán đổi giữa các hệ điều hành.

### Sync không phải lúc nào cũng là một lời hứa tuyệt đối

Mức bảo đảm thực tế còn phụ thuộc:

- Filesystem và cách nó ghi metadata/journal.
- Driver và storage controller.
- Thiết bị có thực thi đúng lệnh flush/FUA không.
- Cache ghi có được bảo vệ khi mất điện không.
- Storage là local, network, virtualized hay remote.
- Hệ thống có lỗi phần cứng/firmware hay không.

Ứng dụng cần dựa vào contract của toàn bộ storage stack được triển khai, không chỉ tên hàm.

## 8. Dữ liệu và metadata của tệp

Để đọc lại một tệp sau sự cố, không chỉ nội dung file quan trọng. Metadata cũng có thể cần được đồng bộ:

- Kích thước tệp.
- Block mapping hoặc extent.
- Tên tệp và entry trong thư mục.
- Quyền, owner và timestamp khi có ý nghĩa.
- Metadata của filesystem/journal.

Ví dụ, chương trình tạo một file mới rồi ghi nội dung. Dữ liệu file có thể đã được sync, nhưng nếu directory entry chưa bền vững, sau crash tên tệp mới có thể không xuất hiện như ứng dụng mong đợi.

### fsync file và đồng bộ directory

Trên một số filesystem kiểu POSIX, muốn bảo đảm việc tạo/đổi tên tệp bền vững qua crash, có thể cần:

1. Ghi nội dung tệp.
2. Đồng bộ file.
3. Thực hiện rename hoặc tạo directory entry.
4. Đồng bộ thư mục cha để lưu thay đổi namespace.

Chi tiết phụ thuộc hệ điều hành/filesystem; cần kiểm tra tài liệu nền tảng. Đồng bộ file và đồng bộ thư mục bảo vệ hai loại trạng thái khác nhau.

## 9. Flush, close và sync khác nhau thế nào?

| Thao tác | Ý nghĩa thường gặp | Không nên tự suy ra |
| --- | --- | --- |
| **Flush user buffer** | Đẩy dữ liệu từ buffer của thư viện xuống handle/OS | Không mặc nhiên durable |
| **Close handle/stream** | Kết thúc sử dụng handle, có thể flush buffer theo API | Không mặc nhiên tương đương fsync |
| **File sync** | Yêu cầu đồng bộ dữ liệu/metadata tệp theo contract OS | Không bảo vệ mọi metadata directory hoặc mọi thiết bị lỗi |
| **Directory sync** | Đồng bộ thay đổi namespace thư mục trên nền tảng hỗ trợ | Không tự đồng bộ nội dung mọi file bên trong |
| **Device cache flush** | Yêu cầu thiết bị đẩy cache ghi xuống media | Cần thiết bị/firmware thực hiện đúng contract |

Close có thể phát hiện lỗi ghi trễ trên một số nền tảng. Vì vậy, với dữ liệu quan trọng, cần kiểm tra cả kết quả flush/sync và close theo API; không bỏ qua lỗi ở bước cuối.

## 10. Các loại sự cố và mức bảo vệ cần thiết

«Bền vững» cần gắn với loại sự cố cụ thể:

| Loại sự cố | Ví dụ | Điều cần bảo vệ |
| --- | --- | --- |
| **Application error** | Hàm trả lỗi, validation thất bại | Không công bố dữ liệu chưa hợp lệ; rollback hoặc cleanup |
| **Process crash** | Process bị kill hoặc crash | Dữ liệu chỉ nằm trong RAM process có thể mất |
| **OS crash/kernel panic** | Hệ điều hành dừng bất ngờ | Dữ liệu chưa được ghi xuống thiết bị có thể mất |
| **Power loss** | Máy mất điện | Cache volatile của kernel/controller/device có thể mất |
| **Device failure** | Media/controller hỏng | Sync không thể bảo vệ khỏi mọi hỏng hóc vật lý |
| **Remote storage failure** | Network filesystem hoặc storage service mất kết nối | Phụ thuộc replication, commit semantics và durability contract từ xa |

Một lần flush user-space có thể đủ để chuyển dữ liệu khỏi process buffer, nhưng không đủ để bảo vệ khỏi mất điện. Một lần sync thành công tăng mức bảo đảm nhưng không thay thế backup, replication hoặc kiểm tra sức khỏe thiết bị.

## 11. Atomicity và durability là hai thuộc tính khác nhau

- **Atomicity (tính nguyên tử):** người đọc quan sát thay đổi như một đơn vị theo contract; không nhìn thấy trạng thái dở dang.
- **Durability (tính bền vững):** thay đổi đã xác nhận vẫn tồn tại sau loại sự cố được cam kết bảo vệ.

Một thao tác có thể atomic nhưng chưa durable. Ví dụ, rename trong cùng filesystem có thể làm thay đổi tên tệp nguyên tử về mặt quan sát trong lúc hệ thống đang chạy, nhưng thay đổi namespace vẫn có thể chưa được đồng bộ bền vững khi mất điện.

Ngược lại, dữ liệu có thể đã được ghi bền vững nhưng ứng dụng cập nhật nhiều file theo nhiều bước mà không có transaction; crash giữa các bước vẫn để lại một trạng thái nghiệp vụ không nhất quán.

Vì vậy, hệ thống cần xem xét cả atomicity, consistency, isolation và durability tùy loại dữ liệu.

## 12. Ghi tệp an toàn bằng temporary file và rename

Một mẫu phổ biến để cập nhật file cấu hình hoặc snapshot là ghi ra file tạm rồi thay thế file đích:

    create temporary file in target directory
    write complete new content
    sync temporary file
    close temporary file and check errors
    rename temporary file to target name
    sync parent directory when supported/required

### Vì sao dùng file tạm?

Nếu ghi đè trực tiếp file cũ và process crash giữa chừng, file có thể chỉ chứa một phần nội dung mới. Ghi vào file tạm giúp file cũ vẫn tồn tại trong lúc chuẩn bị nội dung mới.

### Vì sao rename?

Trên filesystem và điều kiện hỗ trợ phù hợp, rename trong cùng filesystem có thể thay đổi directory entry theo cách nguyên tử: người đọc nhìn thấy tên trỏ tới phiên bản cũ hoặc phiên bản mới, thay vì một tên trỏ tới file đang ghi dở.

### Vì sao sync directory?

Rename làm thay đổi metadata của thư mục. Nếu cần bảo đảm tên mới tồn tại sau crash/power loss, một số nền tảng yêu cầu đồng bộ thư mục cha sau rename. Đây là chi tiết phụ thuộc filesystem/OS; không nên khái quát thành bảo đảm giống nhau trên mọi nền tảng.

## 13. Ví dụ pseudocode cho cập nhật file bền vững

    temp = create_temp_file_same_directory(target)
    try:
        write_all(temp, new_content)
        sync_file(temp)
        close_and_check(temp)

        atomic_rename(temp.path, target.path)
        sync_directory(parent_directory(target))
    catch error:
        cleanup_temp_if_present(temp)
        report_failure(error)

Pseudocode này mô tả một quy trình thường dùng trên nền tảng có hỗ trợ semantics tương ứng. Trong triển khai thực tế cần kiểm tra:

- Temporary file có thực sự nằm cùng filesystem với target không?
- Rename có thay thế target theo semantics cần thiết không?
- File sync có đồng bộ nội dung và metadata cần thiết không?
- Directory sync có được hỗ trợ và có cần thiết trên nền tảng không?
- Close có báo lỗi deferred write không?
- Quyền, owner, ACL và mode của file mới có cần được bảo toàn không?
- Nếu crash giữa các bước, file cũ/tạm/mới ở trạng thái nào?

Không nên sao chép pseudocode này mà bỏ qua tài liệu filesystem và API của nền tảng triển khai.

## 14. Journaling filesystem có bảo đảm dữ liệu ứng dụng không?

Filesystem có journaling thường ghi lại metadata hoặc một phần dữ liệu theo chế độ được cấu hình để phục hồi cấu trúc filesystem sau crash. Nhưng **filesystem journal không tự động bảo đảm mọi nội dung ứng dụng vừa ghi đã durable**.

Một filesystem có thể bảo vệ tính nhất quán cấu trúc metadata nhưng vẫn không bảo đảm dữ liệu mới nhất của ứng dụng được lưu nếu ứng dụng chưa sync theo contract.

Các chế độ journaling khác nhau có thể:

- Journal metadata.
- Journal cả data và metadata.
- Ghi data trước rồi commit metadata.
- Dùng writeback hoặc ordered mode.

Tên chế độ và semantics khác nhau giữa filesystem. Ứng dụng cần dùng API sync khi yêu cầu durability, thay vì giả định journal sẽ tự flush mọi write.

## 15. Write ordering và write barriers

Một thao tác bền vững có thể cần nhiều lần ghi theo thứ tự:

1. Ghi dữ liệu.
2. Đảm bảo dữ liệu được lưu trước.
3. Ghi metadata hoặc commit record trỏ tới dữ liệu đó.
4. Đồng bộ commit record.

Nếu thiết bị hoặc storage stack thay đổi thứ tự ghi theo cách không được kiểm soát, metadata có thể được lưu trước dữ liệu mà nó tham chiếu. Khi crash, hệ thống có thể thấy commit record nhưng nội dung tương ứng chưa bền vững.

**Write barrier**, flush command, FUA (Force Unit Access) hoặc cơ chế tương đương giúp hệ điều hành/driver thiết lập ordering và yêu cầu hoàn tất theo contract thiết bị. Chi tiết phụ thuộc giao thức và phần cứng.

Ứng dụng không nên tự giả định thứ tự vật lý từ thứ tự gọi write; hãy dùng primitive sync/transaction được nền tảng hỗ trợ.

## 16. Device write cache và power-loss protection

Thiết bị lưu trữ có thể dùng DRAM hoặc cache volatile để tăng tốc ghi. Khi thiết bị báo một write đã hoàn tất, dữ liệu có thể vẫn ở cache đó tùy cấu hình.

Một số thiết bị có **power-loss protection (PLP)** hoặc cơ chế bảo vệ cache khi mất điện. Thiết bị khác cần lệnh flush/FUA để yêu cầu đẩy dữ liệu tới vùng lưu trữ bền vững.

### Cần kiểm tra

- Thiết bị có volatile write cache không?
- Driver/controller có chuyển tiếp flush command không?
- Firmware có tuân thủ semantics đã công bố không?
- Cache có pin/battery/capacitor protection không?
- Virtual disk hoặc RAID controller có thêm tầng cache riêng không?

Sync API là một phần của chuỗi bảo đảm. Nếu controller hoặc thiết bị báo hoàn tất sai semantics, phần mềm không thể tự khắc phục chỉ bằng cách gọi sync nhiều lần.

## 17. Direct I/O không đồng nghĩa durable

Một số hệ thống hỗ trợ **direct I/O** để giảm hoặc bỏ qua page cache của kernel cho đường dữ liệu. Điều này có thể hữu ích với database hoặc workload quản lý cache riêng.

Nhưng:

- Direct I/O không tự bảo đảm dữ liệu đã nằm bền vững trên media.
- Thiết bị/controller vẫn có thể có cache.
- Yêu cầu alignment và kích thước I/O có thể nghiêm ngặt.
- Metadata filesystem vẫn cần được xử lý theo contract riêng.
- Cần dùng sync/FUA hoặc cơ chế durability phù hợp nếu yêu cầu bền vững.

Tương tự, «unbuffered» ở một tầng không có nghĩa toàn bộ storage stack không còn cache.

## 18. Memory-mapped file và đồng bộ dữ liệu

Với **memory-mapped file**, một vùng file được ánh xạ vào không gian địa chỉ của process. Chương trình đọc/ghi qua load/store thay vì gọi read/write cho từng đoạn.

Điều này thay đổi đường truy cập nhưng không loại bỏ yêu cầu quản lý durability:

- Trang nhớ bẩn có thể được kernel ghi xuống file sau đó.
- API đồng bộ mapping có thể yêu cầu ghi các trang bẩn xuống backing file.
- Một số nền tảng cần thêm thao tác sync file để yêu cầu durability theo contract.
- Thay đổi kích thước file hoặc truncate khi còn mapping có thể có semantics/rủi ro riêng.

Trên các hệ thống kiểu POSIX có thể gặp API như **msync**; trên nền tảng khác có cơ chế flush view tương ứng. Cần đọc tài liệu để biết phạm vi mapping, file và metadata được đồng bộ.

Không nên suy ra rằng ghi vào memory-mapped region và thấy giá trị mới trong process nghĩa là dữ liệu đã bền vững qua mất điện.

## 19. Async I/O completion không đồng nghĩa durability

Một thao tác asynchronous write có thể báo completion khi dữ liệu đã được chấp nhận hoặc ghi tới mức mà API định nghĩa. Completion không tự động có nghĩa thiết bị đã hoàn tất sync-to-stable-storage.

Ví dụ:

    submit_async_write(file, buffer)
    wait_for_write_completion()
    sync_file(file)

Đây là hai bước khái niệm:

- Chờ yêu cầu write hoàn tất theo semantics của I/O API.
- Yêu cầu đồng bộ dữ liệu xuống tầng bền vững theo semantics sync.

Một số API hoặc chế độ mở file có thể kết hợp semantics đồng bộ mạnh hơn; cần xem contract cụ thể. Không nên thêm hoặc bỏ bước sync chỉ dựa trên tên «async».

## 20. Deferred errors: lỗi có thể xuất hiện muộn

Vì dữ liệu có thể được buffer, lỗi không nhất thiết xuất hiện tại lời gọi write ban đầu. Ví dụ:

- Runtime nhận dữ liệu vào user buffer nhưng flush sau đó thất bại.
- Kernel chấp nhận write nhưng writeback xuống thiết bị gặp lỗi.
- Thiết bị báo media error khi thực hiện ghi thực tế.
- Close hoặc sync phát hiện lỗi đã xảy ra trong quá trình ghi trước đó.

Do đó:

- Kiểm tra kết quả từng lần write.
- Kiểm tra flush của thư viện.
- Kiểm tra sync-to-storage.
- Kiểm tra close nếu API có thể báo lỗi tại đó.
- Giữ mã lỗi và context để chẩn đoán.

Không bỏ qua lỗi close hoặc flush với dữ liệu quan trọng chỉ vì write trước đó đã trả thành công.

## 21. Partial write và retry phần còn lại

Một lần ghi có thể hoàn tất một phần. Chương trình cần theo dõi offset và số byte đã ghi:

    offset = 0
    while offset < data.length:
        result = write(file, data[offset:])
        if result.bytes_written > 0:
            offset += result.bytes_written
        else:
            handle_no_progress_or_error(result)

Đây là pseudocode; cách biểu diễn lỗi và interrupted operation phụ thuộc API.

Với buffered stream, thư viện có thể quản lý việc ghi từng phần bên dưới. Nhưng nếu API trả số byte trực tiếp, bên gọi phải tuân thủ contract.

Nếu lỗi xảy ra sau khi một phần dữ liệu đã được ghi, không thể mặc định file vẫn ở trạng thái ban đầu. Có thể cần truncate, ghi lại từ offset an toàn, dùng temporary file hoặc transaction.

## 22. Database và Write-Ahead Logging

Database cần bảo đảm giao dịch đã commit có thể phục hồi sau crash theo durability contract. Một kỹ thuật phổ biến là **Write-Ahead Logging (WAL)**:

1. Ghi record mô tả thay đổi vào log.
2. Đảm bảo log cần thiết được đồng bộ bền vững.
3. Công bố giao dịch đã commit.
4. Data page có thể được ghi xuống storage sau đó.
5. Khi phục hồi, database đọc log để redo/undo theo quy tắc.

```text
Transaction changes
        |
        v
Append WAL records
        |
        v
Sync/commit log records
        |
        v
Acknowledge commit
        |
        v
Write data pages later
        |
        v
Checkpoint / reclaim old log
```

WAL cho phép database xác nhận commit trước khi mọi data page được ghi về vị trí cuối cùng, miễn là log đủ để phục hồi. Thứ tự ghi và sync là phần cốt lõi của bảo đảm durability.

## 23. Group commit và cân bằng hiệu năng

Đồng bộ storage có thể tốn thời gian. Nếu mỗi giao dịch đều gọi sync riêng, throughput có thể bị giới hạn bởi latency của thiết bị.

**Group commit** gom nhiều giao dịch vào một lần sync:

- Nhiều transaction ghi log.
- Database chờ hoặc gom một nhóm commit record.
- Một lần sync bảo đảm log của cả nhóm đã bền vững.
- Sau đó các transaction đủ điều kiện được xác nhận commit.

Group commit có thể tăng throughput nhưng làm một số giao dịch phải chờ thêm để được gom nhóm. Cần cân bằng batch size, thời gian gom, latency mục tiêu và durability contract.

### Flush thường xuyên hay theo batch?

| Chiến lược | Ưu điểm | Đánh đổi |
| --- | --- | --- |
| Sync mỗi thao tác | Dễ xác định điểm durability | Nhiều sync, throughput có thể thấp |
| Group/batch sync | Tăng throughput nhờ gom yêu cầu | Có thêm thời gian chờ gom nhóm |
| Sync theo checkpoint | Phù hợp dữ liệu có thể phục hồi từ log | Cần recovery protocol và log bền vững |
| Không sync tường minh | Có thể nhanh hơn | Mức mất dữ liệu khi crash phụ thuộc writeback và contract mặc định |

Không có chiến lược phù hợp cho mọi loại dữ liệu. Cấu hình phải phản ánh mức mất dữ liệu mà nghiệp vụ chấp nhận.

## 24. Crash consistency và recovery

**Crash consistency** là khả năng hệ thống phục hồi về một trạng thái cấu trúc hợp lệ sau khi process/OS/máy bị dừng bất ngờ trong lúc cập nhật.

Một ứng dụng có thể cần bảo đảm:

- File không bị thay bằng phiên bản ghi dở.
- Metadata trỏ tới dữ liệu đã tồn tại.
- Commit marker không xuất hiện trước dữ liệu cần thiết.
- Các file liên quan không bị cập nhật lệch phiên bản.
- Recovery có thể nhận diện và loại bỏ file tạm hoặc transaction chưa hoàn tất.

### Các kỹ thuật thường gặp

- Temporary file + atomic rename.
- Write-ahead log.
- Journal hoặc transaction log.
- Checksum/version marker.
- Double-buffering hoặc copy-on-write snapshot.
- Recovery scan và idempotent replay.

Một lần sync không tự biến nhiều thao tác độc lập thành transaction. Nếu cần cập nhật nhiều file nguyên tử về mặt nghiệp vụ, cần protocol commit/recovery ở cấp ứng dụng hoặc database.

## 25. Network filesystem và remote storage

Với NFS, SMB, object storage gateway hoặc dịch vụ lưu trữ từ xa, sync/flush có semantics do protocol và server định nghĩa.

Cần phân biệt:

- Client đã gửi dữ liệu tới server chưa?
- Server đã nhận dữ liệu vào RAM/cache chưa?
- Server đã commit dữ liệu tới storage bền vững chưa?
- Dữ liệu đã được replicate tới các node cần thiết chưa?
- API có trả acknowledgement ở mức durability nào?

Một client-side flush có thể chỉ đẩy dữ liệu ra khỏi buffer client. Để biết dữ liệu remote đã durable hay chưa, cần xem contract của protocol/service, chế độ consistency, replication và acknowledgement.

Với object storage, thao tác upload/put thường có semantics khác file descriptor truyền thống; không nên áp dụng trực tiếp giả định fsync/rename của local filesystem.

## 26. Quyền truy cập và đồng bộ nhiều writer

Durability không tự giải quyết việc nhiều process cùng ghi một file:

- Hai writer có thể ghi đè dữ liệu của nhau.
- Offset chia sẻ có thể thay đổi theo thứ tự không mong muốn.
- Rename có thể thay thế phiên bản mới do writer khác tạo.
- Một writer có thể sync dữ liệu nhưng writer khác vẫn đang cập nhật.

Nếu nhiều writer cần phối hợp, có thể dùng:

- File lock hoặc mutex liên tiến trình.
- Single-writer architecture.
- Append-only log với framing và recovery.
- Version/compare-and-swap protocol.
- Database transaction.

Lock bảo vệ phối hợp khi process đang chạy; nó không tự bảo vệ dữ liệu khỏi crash giữa nhiều bước. Cần kết hợp lock với transaction/recovery và sync phù hợp.

## 27. Security và quyền riêng tư của buffer

Buffer có thể chứa mật khẩu, token, dữ liệu cá nhân hoặc nội dung nhạy cảm. Ghi ra tệp tạm, log hoặc cache có thể làm dữ liệu tồn tại lâu hơn dự kiến.

Các điểm cần xem:

- File tạm có quyền truy cập giới hạn không?
- Nội dung nhạy cảm có bị ghi vào log hoặc crash dump không?
- Buffer được giải phóng có cần xóa nội dung theo yêu cầu bảo mật không?
- File thay thế có giữ đúng owner, permission và ACL không?
- Temporary file có thể bị process khác đọc hoặc thay thế không?
- Dữ liệu có được mã hóa theo yêu cầu lưu trữ không?

Xóa buffer trong RAM không bảo đảm mọi bản sao đã biến mất khỏi page cache, swap, snapshot hoặc storage. Cần phân biệt yêu cầu xóa logic với bảo đảm xóa vật lý.

## 28. Đo lường và chẩn đoán

Để biết flush/sync có đang là điểm nghẽn hay không, cần đo:

| Metric | Ý nghĩa |
| --- | --- |
| **Write latency** | Thời gian API write trả về |
| **Flush latency** | Thời gian đẩy user/runtime buffer |
| **Sync latency** | Thời gian yêu cầu đồng bộ storage |
| **Queueing delay** | Thời gian request chờ ở kernel/device/remote service |
| **Throughput** | Byte hoặc operation hoàn tất mỗi giây |
| **IOPS** | Số thao tác I/O mỗi giây |
| **Queue depth** | Số yêu cầu đang chờ/đang xử lý |
| **Dirty pages/writeback** | Lượng dữ liệu đang bẩn hoặc được ghi xuống |
| **Device utilization/latency** | Mức bận và thời gian đáp ứng của thiết bị |
| **Error/deferred error rate** | Lỗi write, flush, sync hoặc close |
| **Open handle count** | Số tài nguyên file/socket đang mở |

### Cách đọc dấu hiệu

- Write nhanh nhưng sync chậm: dữ liệu có thể được buffer trước khi sync.
- Flush nhanh nhưng device writeback tăng: flush có thể chỉ đẩy tới kernel.
- Sync latency tăng cùng queue depth: storage đang quá tải hoặc queueing cao.
- Writeback error xuất hiện muộn: kiểm tra deferred errors và thiết bị.
- Throughput tăng khi group commit nhưng p99 tăng: thời gian gom nhóm có thể đang làm giao dịch chờ.

Không chỉ đo trung bình. Theo dõi p95/p99 và tương quan với queue depth, kích thước batch, loại thiết bị và tải đồng thời.

## 29. Kiểm thử yêu cầu durability

Kiểm thử durability cần mô phỏng đúng loại sự cố và xác định điểm xác nhận của ứng dụng:

1. Ghi dữ liệu theo quy trình thực tế.
2. Chờ API báo commit/success.
3. Gây sự cố theo kịch bản được kiểm soát (process crash, OS reset hoặc power-loss test trên môi trường chuyên dụng).
4. Khởi động lại và kiểm tra dữ liệu, metadata, checksum và trạng thái transaction.
5. Lặp lại ở nhiều điểm giữa các bước ghi/flush/sync/rename.
6. Kiểm tra recovery có phát hiện và xử lý trạng thái dở dang không.

### Cần thận trọng

- Kill process không mô phỏng đầy đủ mất điện vì kernel vẫn có thể tiếp tục writeback.
- Reset máy ảo không nhất thiết mô phỏng cache vật lý của controller.
- Thử nghiệm power loss cần môi trường phần cứng chuyên dụng và quy trình an toàn.
- Một vài lần test thành công không chứng minh thiết bị luôn tuân thủ mọi failure mode.
- Dùng checksum/version để phát hiện dữ liệu rách hoặc cũ.

Kiểm thử phải dựa trên durability contract mà ứng dụng thực sự cần, không chỉ kiểm tra rằng file còn tồn tại sau một lần restart bình thường.

## 30. Ví dụ vận dụng: lưu cấu hình quan trọng

Một dịch vụ cập nhật file cấu hình đang được nhiều process đọc. Mục tiêu:

- Reader không thấy file ghi dở.
- Sau khi API báo thành công, phiên bản mới vẫn còn sau crash theo mức durability được chọn.
- Nếu crash giữa chừng, file cũ hoặc file mới còn hợp lệ để phục hồi.

Quy trình khái quát:

1. Tạo file tạm trong cùng thư mục với file đích.
2. Ghi toàn bộ nội dung mới và xử lý partial write.
3. Flush buffer user-space.
4. Sync file tạm theo contract filesystem.
5. Close và kiểm tra lỗi.
6. Rename file tạm sang tên đích theo semantics atomic rename của nền tảng.
7. Sync thư mục cha nếu cần bảo đảm directory entry bền vững.
8. Chỉ trả success sau khi các bước durability cần thiết hoàn tất.

Nếu API chỉ cần cập nhật best-effort, quy trình có thể nhẹ hơn. Nhưng nếu dữ liệu cấu hình quyết định hành vi quan trọng sau restart, cần xác định rõ mức durability và kiểm thử crash recovery.

## 31. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu chính xác |
| --- | --- |
| «Flush là dữ liệu đã xuống đĩa.» | Flush thường chỉ đẩy một buffer tới tầng kế tiếp; cần biết buffer nào và contract nào. |
| «Write trả thành công là durable.» | Dữ liệu có thể còn trong runtime/kernel/device cache. |
| «Close luôn tương đương fsync.» | Close và sync có semantics khác nhau; close có thể không bảo đảm durability. |
| «Unbuffered I/O không có cache.» | Kernel, controller và thiết bị vẫn có thể cache. |
| «Direct I/O tự bảo đảm durability.» | Direct I/O chủ yếu thay đổi đường buffering; thiết bị vẫn có thể cần flush/FUA. |
| «Filesystem journaling bảo vệ mọi dữ liệu ứng dụng.» | Journal có thể chủ yếu bảo vệ metadata; ứng dụng vẫn cần sync theo yêu cầu. |
| «Atomic rename nghĩa thay đổi đã bền vững qua mất điện.» | Atomic visibility và durability khác nhau; directory metadata có thể cần sync. |
| «Sync file là đủ để bảo đảm tên file mới tồn tại.» | Trên một số nền tảng cần sync directory entry sau create/rename. |
| «Async write completion nghĩa đã durable.» | Completion chỉ bảo đảm theo semantics I/O; sync storage có thể là bước riêng. |
| «Timeout sync nghĩa dữ liệu chắc chắn chưa được ghi.» | Kết quả có thể không chắc chắn; cần recovery/verification. |
| «Một lần sync làm nhiều file thành transaction.» | Sync không tự tạo atomic transaction cho nhiều file. |
| «Retry write luôn an toàn.» | Có thể ghi trùng hoặc lặp side effect; cần offset, idempotency và protocol. |

## 32. Tự kiểm tra

**Câu 1.** Vì sao flush buffer của thư viện không nhất thiết làm dữ liệu durable?

**Câu 2.** Kernel page cache và device write cache khác nhau ở đâu?

**Câu 3.** Write trả thành công nhưng sync sau đó thất bại. Ứng dụng nên hiểu trạng thái dữ liệu thế nào?

**Câu 4.** Vì sao close không thể mặc định thay thế fsync hoặc API sync tương ứng?

**Câu 5.** Atomic rename và durability khác nhau thế nào?

**Câu 6.** Vì sao một số quy trình cần sync file tạm trước rename và sync directory sau rename?

**Câu 7.** Direct I/O có loại bỏ nhu cầu sync-to-storage không?

**Câu 8.** Async write completion có tự chứng minh dữ liệu đã bền vững không?

**Câu 9.** Vì sao database có thể sync WAL rồi mới ghi data page sau?

**Câu 10.** Kill process có đủ để kiểm thử power-loss durability không?

### Gợi ý đáp án

1. Vì flush user buffer thường chỉ chuyển dữ liệu xuống kernel hoặc handle bên dưới; kernel/device cache có thể vẫn giữ dữ liệu chưa bền vững.
2. Kernel page cache do OS quản lý trong RAM; device write cache nằm trong controller/thiết bị và có thể có semantics riêng về mất điện.
3. Dữ liệu có thể đã được chấp nhận hoặc ghi một phần nhưng chưa có xác nhận durability; cần xem lỗi, offset, sync contract và thực hiện recovery/verification phù hợp.
4. Close chủ yếu kết thúc handle và có thể flush theo API; nó không mặc nhiên yêu cầu đồng bộ bền vững như sync API.
5. Atomic rename nói về việc thay đổi tên/entry được quan sát như một đơn vị; durability nói về việc thay đổi còn tồn tại sau sự cố.
6. Sync file tạm bảo vệ nội dung; rename thay đổi directory metadata; sync directory có thể cần để bảo vệ tên/entry sau crash.
7. **Không.** Direct I/O có thể bỏ qua page cache nhưng controller/device cache vẫn tồn tại; durability cần primitive phù hợp.
8. **Không.** Completion có nghĩa yêu cầu I/O hoàn tất theo contract; sync-to-storage có thể là bước riêng.
9. WAL đủ để redo/undo giao dịch sau crash; sync log trước khi xác nhận commit cho phép data page được ghi sau theo recovery protocol.
10. **Không.** Kernel có thể tiếp tục writeback sau khi process chết; power-loss test cần mô phỏng đúng failure mode ở môi trường phù hợp.

## 33. Ghi nhớ

Khi thiết kế thao tác ghi tệp, hãy hỏi:

1. **Dữ liệu đang ở tầng nào?** User buffer, kernel page cache, controller cache hay persistent medium?
2. **Flush tác động tới đâu?** API đang flush buffer nào và trả bảo đảm gì?
3. **Khi nào được xác nhận thành công?** Sau write, flush, file sync, directory sync hay commit protocol?
4. **Loại sự cố nào phải chịu được?** Process crash, OS crash, power loss hay device failure?
5. **Metadata có được bảo vệ không?** Tên file, rename, kích thước, directory entry và thứ tự ghi đã được đồng bộ chưa?
6. **Nếu lỗi xảy ra giữa chừng thì sao?** Có temporary file, journal, WAL, checksum hoặc recovery protocol không?

Buffering giảm overhead bằng cách giữ và gom dữ liệu; flush đẩy dữ liệu khỏi một buffer; sync yêu cầu hệ thống đồng bộ dữ liệu/metadata theo contract của nền tảng; durability là mức bảo đảm tồn tại sau loại sự cố đã xác định. Write success, flush, close, atomic rename và sync là các khái niệm khác nhau. Thiết kế an toàn cần hiểu từng tầng cache, xử lý lỗi trễ, kiểm soát thứ tự ghi và kiểm thử crash recovery.

Đối với **runtime của chương trình và phần mềm nói chung**, phân biệt buffer với durability giúp tránh mất dữ liệu sau crash, xây dựng quy trình cập nhật file an toàn, thiết kế WAL/transaction đúng và cân bằng hiệu năng ghi với yêu cầu bền vững.
