# Khôi phục công việc sau sự cố và quản lý thay đổi chưa lưu

> **Trọng tâm bài học:** Chọn và kiểm chứng một nguồn phục hồi mà không làm mất đầu vào đang cần cứu. **Nguyên tắc cốt lõi:** Bảo toàn nguồn, thử trên bản riêng và công nhận bằng nội dung sau mở lại; thời gian sửa mới nhất hay việc Editor mở được không thay cho bằng chứng.

## Mục tiêu học tập

- Phân biệt dữ liệu chưa lưu trong phiên Editor, package đã lưu, dữ liệu autosave, lịch sử Undo và phiên bản trong source control.
- Ghi nhận một sự cố mà không vội làm thay đổi nguồn cần phục hồi.
- Chọn một ứng viên dựa trên nội dung và quan hệ phụ thuộc, không chỉ ngày sửa file.
- Xác minh cảnh, asset liên quan và khả năng lưu rồi mở lại trước khi công nhận phục hồi.
- Tạo một điểm làm việc tiếp theo, ghi rõ phần lấy lại được và phần còn thiếu.

## 1. Bối cảnh và phạm vi

Một buổi làm việc có thể kết thúc khi một phần cảnh đã được ghi ra đĩa, một material còn nằm trong bộ nhớ, còn một bản autosave chỉ chứa trạng thái của vài phút trước. Nếu mở lại rồi bấm lưu ngay, bạn có thể làm mất dấu vết giúp phân biệt các phiên bản đó.

Bài này hướng dẫn một quy trình bảo toàn đầu vào, chọn nguồn phục hồi, kiểm tra kết quả và quay lại làm việc có kiểm soát. Phần thực hành dùng các bản sao và lần đóng Editor bình thường để mô phỏng quyết định sau sự cố. Không cần cố tình làm Unreal Editor crash, ngắt điện hay cưỡng bức kết thúc tiến trình.

Các điều khiển được đối chiếu với tài liệu Epic cho **Unreal Engine 5.6**. Nếu dùng phiên bản khác, chọn đúng phiên bản tài liệu, đọc tên lệnh và tooltip trên bản cài thực tế. Tên nhóm tùy chọn hoặc chỗ đặt nút có thể khác; không thay một chuỗi đường dẫn phỏng đoán vào quy trình phục hồi.

Phạm vi chính là dự án nhỏ một người chỉnh sửa, có Level và material. Với dự án nhiều người, World Partition, One File Per Actor, plugin riêng hoặc dữ liệu ngoài Unreal, cần người phụ trách dự án xác nhận bộ file nhất quán. Không suy rằng một file map là toàn bộ công việc.

Bài viết mô tả thao tác và kết quả mong đợi. Các bảng ứng viên ở phần thực hành là dữ liệu giả lập để tập ra quyết định, không phải nhật ký của một lần đã chạy Unreal.

## 2. Xác định dữ liệu đang nằm ở đâu

### 2.1. Bộ nhớ của phiên đang chạy

Một thay đổi đang nhìn thấy trong Editor có thể chưa được ghi ra package trên đĩa. Ví dụ:

- Một Actor vừa được di chuyển trong Level.
- Một tham số material vừa được chỉnh trong cửa sổ asset.
- Một Blueprint mới tạo còn chưa có bản lưu mà bạn đã kiểm chứng.
- Một thiết lập dự án thay đổi nhưng chưa được ghi thành công.

Dấu hiệu chưa lưu giúp nhận biết việc cần xem xét, nhưng không thay thế kiểm tra chính nội dung. Ngược lại, việc không thấy dấu hiệu ở một tab không chứng minh mọi package phụ thuộc đã được lưu.

**Compile Blueprint, chạy Play và Save là những công việc khác nhau.** Không dùng việc graph compile thành công hay nhân vật chạy được trong PIE làm bằng chứng rằng package đã được lưu ra đĩa.

### 2.2. Package đã lưu

Level và nhiều loại asset Unreal được lưu thành package. Trong ví dụ một Level có tham chiếu tới một material:

```text
L_RecoveryLab
  -> ba Actor dùng Cube
  -> material override: M_LabAccent
```

Lưu Level không có nghĩa một material đang chỉnh ở cửa sổ riêng cũng đã được lưu theo ý bạn. Khi cần lưu nhiều loại nội dung, kiểm tra danh sách package mà thao tác lưu sắp xử lý; xác nhận từng package cần thiết và đọc lỗi trả về.

Tài liệu [Working with Levels](https://dev.epicgames.com/documentation/en-us/unreal-engine/working-with-levels-in-unreal-engine?application_version=5.6) chỉ ra các lệnh **File > Save Current Level** và **File > Save Current Level As**. Level mới cần một tên và vị trí lưu. Bản lưu dưới tên khác có ích để tạo một nhánh thử, nhưng không tự nhân đôi tất cả asset mà Level tham chiếu.

### 2.3. Autosave

Autosave có thể cung cấp một ứng viên để phục hồi. Mức bảo vệ thực tế phụ thuộc các tùy chọn đang bật, nội dung đã được đưa vào lần lưu tự động và việc thao tác ghi có thành công không.

Trong UE 5.6, mở **Edit > Editor Preferences**, tìm phần autosave trong nhóm lưu và nạp. Đối chiếu các mục bật autosave, lưu map, lưu content package, chu kỳ và khoảng cảnh báo trên bản đang dùng. Không mặc định máy khác có cùng cấu hình. [Tài liệu Editor Preferences](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-editor-preferences?application_version=5.6) mô tả các mục này.

Ba điều cần kiểm tra:

1. Loại dữ liệu vừa thay đổi có thuộc phạm vi autosave không?
2. Có bằng chứng lần autosave liên quan đã hoàn tất không?
3. Ứng viên đó có chứa đúng thay đổi và các phụ thuộc cần dùng không?

“Đã bật autosave” không trả lời thay ba câu hỏi trên. Không đổi chu kỳ hoặc tắt autosave giữa lúc đang thu thập bằng chứng rồi mong nó tái tạo trạng thái đã mất.

### 2.4. Undo và lịch sử phiên

Undo phù hợp khi phiên Editor còn hoạt động và thao tác sai còn trong lịch sử có thể hoàn tác. Trước khi Undo nhiều bước, đọc tên thao tác và xác nhận đối tượng bị ảnh hưởng; tránh hoàn tác cả những thay đổi đúng làm xen kẽ.

Không xem Undo như một bản sao lưu độc lập để dùng sau mọi lần đóng hoặc crash. Một lịch sử giao dịch phục vụ hoàn tác trong phiên không đồng nghĩa một bộ dữ liệu đã được bảo toàn trên thiết bị khác.

### 2.5. Source control

Source control tạo các mốc có danh tính và lịch sử, giúp tìm lại một trạng thái đã được ghi nhận. Tuy nhiên:

- File mới chưa được thêm có thể không nằm trong mốc.
- Thay đổi chỉ tồn tại cục bộ chưa chắc đã được submit hoặc commit.
- Save vào workspace và submit lên kho là hai hành động khác nhau.
- Sync một bản mới không tự bảo toàn phần sửa cục bộ đang xung đột.
- Revert có thể loại bỏ nội dung bạn đang cố cứu.

[Tài liệu source control trong Editor](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-source-control-in-the-unreal-editor?application_version=5.6) mô tả thao tác checkout, submit và sync. Khi phải dùng công cụ ngoài Editor để cập nhật file, đóng phiên Editor liên quan theo quy trình dự án trước để tránh trạng thái nạp và đĩa lệch nhau.

Không thực hiện Sync, Revert, Clean hay reset toàn bộ workspace như bước “sửa lỗi thử”. Trước hết giữ một bản của phần sửa cục bộ và xem danh sách file sẽ bị ảnh hưởng.

### 2.6. Bảng phân biệt nhanh

| Nguồn | Có thể giúp lấy lại gì? | Không được mặc định |
|---|---|---|
| Phiên Editor còn phản hồi | Phần sửa đang ở bộ nhớ, có thể lưu có chủ đích | Mọi cửa sổ asset đã lưu hoặc dữ liệu đang nhìn là trạng thái trên đĩa |
| Package đã lưu | Trạng thái của package tại lần ghi thành công | Các package phụ thuộc đều có cùng mốc mong muốn |
| Autosave | Một số trạng thái được lưu tự động theo cấu hình | Luôn mới nhất, luôn đủ, hoặc luôn hợp lệ |
| Undo | Thao tác trong lịch sử khả dụng của phiên | Dùng được sau mọi sự cố và thay thế backup |
| Recovery Hub | Giao dịch được plugin ghi trong phạm vi hỗ trợ | Mọi loại chỉnh sửa được ghi hoặc plugin trước đó đã bật |
| Source control | Mốc đã thêm và ghi nhận đúng bộ file | Chứa các thay đổi chưa submit hoặc file mới chưa thêm |
| Bản sao dự án đã kiểm tra | Điểm đối chiếu độc lập với lượt thử hiện tại | Tự nhất quán nếu copy khi dữ liệu đang được ghi |

## 3. Chọn nhánh xử lý theo trạng thái Editor

### 3.1. Editor còn phản hồi, chỉ vừa thao tác sai

Chưa có lý do để áp dụng quy trình sau crash nếu bạn chỉ vừa di chuyển nhầm một Actor.

1. Dừng thao tác thêm.
2. Ghi nhãn Actor, giá trị đang thấy và giá trị đúng đã biết.
3. Kiểm tra lịch sử Undo cho thao tác liên quan.
4. Hoàn tác đúng bước hoặc nhập lại giá trị khi có bằng chứng rõ.
5. Kiểm tra đối tượng đối chứng để phát hiện phạm vi ảnh hưởng ngoài ý muốn.
6. Lưu đúng nội dung sau khi xác nhận.

Nếu có nhiều thay đổi đúng xen kẽ thao tác sai, ưu tiên sửa có mục tiêu dựa trên số liệu đã ghi hơn là Undo hàng chục bước không kiểm soát.

### 3.2. Editor còn phản hồi nhưng nghi sắp gặp vấn đề

Nếu còn đọc và thao tác được, đừng đóng trước khi xem cơ hội giữ phần sửa trong bộ nhớ.

- Ghi lại map và asset đang chỉnh.
- Xem thông báo lỗi ghi, trạng thái checkout, dung lượng trống và đường dẫn đích.
- Dùng lệnh lưu thích hợp cho nội dung cần giữ. Một Level có thể lưu dưới tên khác bằng lệnh của Editor; ghi rõ asset dùng chung chưa được nhân bản.
- Đối với asset khác, dùng quy trình lưu hoặc nhân bản được loại asset đó hỗ trợ. Không coi Save Level As là sao lưu mọi dữ liệu.
- Chỉ công nhận lưu thành công khi không có lỗi và nội dung có thể kiểm chứng lại.

Không gỡ quyền chỉ đọc hàng loạt, bỏ khóa của đồng đội hay thay cấu hình source control để vượt một lỗi chưa giải thích. Nếu quyền ghi không thuộc bạn, giữ bằng chứng và chuyển cho người có quyền xử lý.

Một bản copy hệ thống tệp trong lúc Editor vẫn ghi chỉ nên được coi là **bản chụp tạm chưa xác nhận nhất quán**. Sau khi giữ được phần sửa quan trọng và đóng bình thường, mới lập bản sao dự án để kiểm tra độc lập.

### 3.3. Editor đã thoát bất thường

Trước khi mở lại lặp đi lặp lại:

1. Ghi phiên bản engine, dự án, map, thời điểm gần đúng và việc đang làm.
2. Giữ thông báo hoặc mã crash nếu có, không suy nguyên nhân chỉ từ một ảnh.
3. Khi tiến trình không còn ghi vào dự án, tạo bản bảo toàn đủ dữ liệu.
4. Tạo một bản làm việc khác từ bản bảo toàn.
5. Thử phục hồi trên bản làm việc, không dùng bản bảo toàn làm nơi thử.

Nếu Editor vẫn treo và không rõ có đang ghi không, đánh dấu trạng thái chưa xác định. Bài này không yêu cầu cưỡng bức kết thúc tiến trình để tạo sự cố hay tự tuyên bố một bản copy đang sống là an toàn.

### 3.4. Không mở được dự án

Không đổi sang phiên bản engine khác rồi lưu đè như phép thử đầu tiên. Chênh phiên bản, plugin thiếu, quyền ghi và package hỏng cần được phân biệt.

- Ghi đúng thông báo mở dự án.
- Dùng bản cài engine và plugin tương ứng với mốc đã biết.
- Giữ bản đầu vào trước mọi lượt thử chuyển đổi.
- Nếu chưa có môi trường phù hợp, báo “chưa kiểm tra được ứng viên”, không báo “file hỏng”.
- Nếu phải thực hiện chuyển đổi, đó là một nhánh có chủ đích trên bản riêng và cần kiểm tra lại, không thay thế việc phục hồi đúng mốc.

## 4. Bảo toàn đầu vào trước khi thử phục hồi

### 4.1. Ba vùng dữ liệu

Dùng các tên rõ ràng để tránh mở nhầm:

```text
RecoveryCase/
  Evidence_Original/      Bản bảo toàn, không dùng để chỉnh sửa
  Trial_Candidate01/      Bản thử ứng viên thứ nhất
  Trial_Candidate02/      Bản thử ứng viên thứ hai nếu cần
  DecisionRecord/         Bảng đối chiếu và bằng chứng
```

Đây là sơ đồ tổ chức do bài học đề xuất, không phải cây thư mục bắt buộc của Unreal.

Kiểm tra đường dẫn đầy đủ của file `.uproject` trước khi mở. Hai thư mục có cùng tên dự án và cùng thumbnail rất dễ gây nhầm. Ghi bản đang mở vào phiếu thử.

Bản bảo toàn cần có một danh tính riêng: vị trí, thời gian tạo, số lượng hoặc danh mục file quan trọng và người thực hiện. Với quy trình nhóm, dùng công cụ backup hoặc snapshot phù hợp thay vì tự đặt một cờ “đã backup” khi chưa đọc lại được dữ liệu.

### 4.2. Giữ những gì?

Trong một vụ phục hồi, giữ toàn bộ dự án và dữ liệu ngoài cần thiết khi có điều kiện. Những nhóm cần quan tâm gồm:

| Nhóm | Lý do cần giữ hoặc đối chiếu |
|---|---|
| `.uproject` và danh sách plugin/engine tương ứng | Xác định dự án và môi trường nạp |
| `Content` | Package nội dung, map và các asset tham chiếu |
| `Config` | Cấu hình ảnh hưởng hành vi dự án |
| `Source`, plugin riêng và nội dung plugin | Mã hoặc tài nguyên cần để nạp đúng class |
| Dữ liệu nguồn ngoài dự án | Có thể cần để tái import hoặc xác minh |
| `Saved` hiện có | Có thể chứa autosave, log và dữ liệu hữu ích cho sự cố |
| Bản ghi source control | Xác định các revision và thay đổi cục bộ cần giữ |

[Tài liệu cấu trúc thư mục](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-directory-structure?application_version=5.6) cho biết `Saved` chứa các dữ liệu như autosave, cấu hình và log; `Content` chứa package nội dung. Vì vậy, một lệnh dọn `Saved` vốn có thể dùng ở tình huống khác lại không phù hợp trước khi lấy bằng chứng phục hồi.

Không xóa cache, log, autosave hoặc session cũ để “làm sạch” ngay lúc bắt đầu. Nếu thiếu chỗ trống, dừng nhánh thử và chuẩn bị nơi bảo toàn phù hợp trước; không đánh đổi bằng cách xóa nguồn duy nhất có thể còn dữ liệu.

### 4.3. Bản đồ phụ thuộc quan trọng hơn một tên file

Một map dùng external Actor có dữ liệu Actor ngoài file map. Epic mô tả điều này trong [One File Per Actor](https://dev.epicgames.com/documentation/en-us/unreal-engine/one-file-per-actor-in-unreal-engine?application_version=5.6); tính năng này được bật mặc định khi dùng World Partition.

Hệ quả cho bài phục hồi: **không lấy riêng một `.umap` rồi kết luận đã sao lưu đầy đủ cả Level**. Cần giữ các package liên quan và kiểm tra map bằng Editor. Tên file external có thể khó đọc, nên thao tác revision hoặc changelist cần người hiểu cấu trúc dự án rà soát.

Ngay trong dự án không dùng external Actor, một material hoặc Blueprint được sửa cùng Level vẫn có thể là package riêng. Phải kiểm tra đúng bộ, không chỉ file mới nhất.

### 4.4. Giữ và chia sẻ bằng chứng là hai việc khác nhau

Crash report có thể chứa mã sự cố, callstack, thông tin môi trường và log. Trong UE 5.6, tài liệu [Crash Reporting](https://dev.epicgames.com/documentation/en-us/unreal-engine/crash-reporting-in-unreal-engine?application_version=5.6) nêu vị trí báo cáo Editor ở `Saved/Crashes` của dự án.

Giữ dữ liệu thô trong vùng bảo toàn có quyền truy cập phù hợp. Khi cần chia sẻ, tạo bản đã che thông tin riêng như tên tài khoản, đường dẫn cá nhân hoặc dữ liệu nhạy cảm trong log. Không sửa bản thô rồi làm mất bằng chứng; cũng không tự gửi toàn bộ thư mục cho bên ngoài chỉ vì trong đó có nút gửi báo cáo.

Crash report hỗ trợ điều tra lý do thoát bất thường. Nó không tự chứa lại đầy đủ mọi thay đổi asset chưa lưu.

## 5. Đánh giá các nguồn phục hồi

### 5.1. Khi có đề nghị khôi phục package từ autosave

Sau khi đã bảo toàn nguồn, trên bản thử:

1. Đọc danh sách package và thời điểm mà giao diện phục hồi đang đề nghị, nếu có.
2. Đối chiếu với map và asset bạn thực sự sửa.
3. Ghi ứng viên sẽ thử và phạm vi dự kiến.
4. Thực hiện trên bản thử theo giao diện của phiên bản đang dùng.
5. Kiểm tra nội dung sau nạp trước khi lưu tiếp.

Không bảo đảm hộp thoại này xuất hiện ở mọi lần mở. Nếu không có, ghi nhận đúng hiện tượng. Không kết luận ngay rằng mọi dữ liệu đã mất hoặc tự chuyển sang quy tắc đổi tên `_Auto` áp dụng cho mọi package.

Khi cần phục hồi package thủ công ngoài giao diện được tài liệu hỗ trợ, giữ nguyên các file ứng viên và chuyển cho người phụ trách với đúng phiên bản engine, package path và thông báo nạp. Không thay phần mở rộng, chép đè lên `Content` hoặc ghép các file chưa biết quan hệ chỉ để thử nhanh.

### 5.2. Khi dùng Recovery Hub

Theo [tài liệu Recovery Hub của UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/recovery-hub-in-unreal-engine?application_version=5.6), đây là plugin **Beta**, không bật mặc định; phạm vi hỗ trợ là chỉnh Level và Sequencer, kết hợp với autosave. Nó không thay autosave hay backup.

Nếu plugin đã ghi phiên phù hợp và môi trường phục hồi đáp ứng điều kiện, mở **Tools > Recovery Hub**, xem đúng session và các giao dịch trước khi chọn khôi phục. Tài liệu nêu nút **Recover All** sau crash. Trên bản không có phiên ghi hoặc nút tương ứng, dừng và ghi lý do; không cố tình crash để làm nút xuất hiện.

Bật plugin sau sự cố không tạo lại giao dịch của thời gian trước khi ghi. Không suy một thay đổi material hay loại dữ liệu ngoài phạm vi đã được bảo vệ. Với tài nguyên lớn, cần xét lượng đĩa mà session chiếm và không xóa session gốc khi chưa giữ bằng chứng.

### 5.3. Khi có revision đã biết tốt

Tạo một bản workspace hoặc nhánh thử từ mốc đã biết tốt theo quy trình source control của nhóm. Ghi:

- Mã revision, changelist hoặc commit.
- Danh sách file có trong mốc.
- Phần sửa cục bộ đã giữ riêng.
- Engine và plugin cần để nạp mốc đó.
- Bộ tiêu chí dùng để kiểm tra.

Không trộn “map mới” từ một ứng viên với “Blueprint cũ” từ mốc khác mà chưa kiểm tra tương thích. Một bộ đầy đủ nhưng hơi cũ thường dễ đánh giá hơn một bộ trộn mới hơn nhưng chưa rõ phụ thuộc.

Nếu không tìm được ứng viên chứa thay đổi mới, chấp nhận giới hạn đó: quay lại mốc tốt và tái làm phần thiếu theo bằng chứng. Không ghi “phục hồi hoàn toàn” chỉ vì dự án mở được.

### 5.4. Xếp hạng theo nội dung

Dùng thứ tự sau khi có nhiều ứng viên:

1. Có nạp được bằng môi trường đúng không?
2. Có đúng map và đúng danh tính asset không?
3. Có chứa những thay đổi mong muốn không?
4. Có giữ nguyên các phần đối chứng cần giữ không?
5. Có thiếu phụ thuộc hoặc thêm thay đổi không mong muốn không?
6. Có thể lưu rồi mở lại giữ nguyên kết quả không?

Thời gian sửa file là gợi ý để tìm kiếm, không phải chứng nhận chất lượng. “Mới nhất” có thể là một lần ghi sau khi đã chỉnh sai.

## 6. Quy trình phục hồi có điểm dừng

```mermaid
flowchart TD
    A[Phát hiện bất thường] --> B{Editor còn phản hồi?}
    B -- Có --> C[Giữ phần sửa trong bộ nhớ nếu lưu được]
    B -- Không hoặc đã thoát --> D[Giữ trạng thái và thông tin sự cố]
    C --> E[Bảo toàn dự án khi không còn ghi]
    D --> E
    E --> F[Tạo bản thử có danh tính riêng]
    F --> G[Chọn một nguồn phục hồi]
    G --> H[Nạp đúng môi trường và kiểm tra bộ nội dung]
    H --> I{Đủ tiêu chí?}
    I -- Chưa --> J[Ghi phần thiếu và thử nguồn khác]
    J --> G
    I -- Có --> K[Lưu điểm ứng viên đã kiểm tra]
    K --> L[Đóng rồi mở lại và đối chiếu]
    L --> M{Kết quả giữ nguyên?}
    M -- Không --> J
    M -- Có --> N[Bàn giao mốc mới và giới hạn]
```

Tại mỗi vòng thử, chỉ thay một nguồn ứng viên. Nếu vừa đổi revision, đổi engine và thay plugin trong cùng lượt, không thể biết yếu tố nào làm kết quả khác đi.

Điểm dừng khi gặp lỗi quyền, thiếu môi trường hoặc chưa hiểu quan hệ package là **BLOCKED**, không phải “thử bằng cách ghi đè”. Giữ nguyên ứng viên để người tiếp theo tiếp tục từ bằng chứng đã có.

## 7. Sản phẩm mẫu: phục hồi bố cục một khu trưng bày

### 7.1. Đầu vào và điều kiện an toàn

Bạn chuẩn bị một dự án thử riêng, không dùng dự án đang làm thật. Chọn một Level đơn giản không dùng World Partition hoặc external Actor để giảm biến số. Không chuyển đổi map thật sang kiểu khác chỉ để làm bài.

Tên dùng trong bài:

```text
Project: RecoveryLab
Level: /Game/RecoveryLab/Maps/L_RecoveryLab
Material: /Game/RecoveryLab/Materials/M_LabAccent
Actors: Marker_A, Marker_B, Marker_C
```

Dùng ba Cube tiêu chuẩn có kích thước gốc 100 cm mỗi cạnh và pivot giữa. Kiểm tra điều này trước khi áp số. Cả ba có Rotation bằng 0, Scale bằng 1, không attach vào nhau; Z = 50 cm để đáy nằm ở mặt phẳng Z = 0.

Material `M_LabAccent` có màu phân biệt rõ và được gán override cho Marker_B. Để chỉ kiểm tra tham chiếu, có thể đối chiếu đường dẫn material trong Details mà không cần đánh giá màu dưới ánh sáng. Nếu dùng một material thử đơn giản, ghi các giá trị Base Color mục tiêu để có bằng chứng độc lập với ảnh.

Bố cục nền S0:

| Actor | Location (cm) | Material cần kiểm tra |
|---|---|---|
| Marker_A | (-200, 0, 50) | Không đổi trong các lượt thử |
| Marker_B | (0, 0, 50) | M_LabAccent, Base Color (0.1, 0.2, 0.8) |
| Marker_C | (200, 0, 50) | Không đổi trong các lượt thử |

Lưu Level và material, đóng Editor bình thường, mở lại đúng dự án và kiểm tra bảng. Đây là mốc S0 chỉ sau khi việc mở lại đạt; chưa đạt thì không tạo các ứng viên tiếp theo.

### 7.2. Tạo các checkpoint mà không gây crash

Từ S0 đã kiểm tra, tạo các bản sao đầy đủ khi Editor đã đóng. Dùng một bản để soạn các checkpoint theo thứ tự:

1. **C1:** chuyển riêng Marker_B sang X = 100. Giữ Base Color xanh. Lưu đúng package, đóng, mở lại để kiểm tra, rồi giữ bản sao C1.
2. **C2:** từ C1, đổi Base Color của M_LabAccent sang (0.8, 0.2, 0.1). Lưu, đóng, mở lại kiểm tra, rồi giữ bản sao C2.
3. **C3:** từ C2, đổi riêng Marker_A sang X = -150. Lưu, đóng, mở lại kiểm tra, rồi giữ bản sao C3.

Các checkpoint này là **bản lưu thủ công dùng làm fixture**, không gọi chúng là autosave hay transaction Recovery Hub. Mục đích là học chọn và kiểm chứng nguồn. Nếu không có điều kiện tạo dự án, giải bảng ở mục kế tiếp như bài trên giấy và ghi “chưa chạy”.

Với khoảng cách tâm, C2 có:

- Marker_A tới Marker_B: 100 - (-200) = 300 cm theo X.
- Marker_B tới Marker_C: 200 - 100 = 100 cm theo X.

Vì Cube rộng 100 cm, B và C chạm mép tại X = 150 nếu các giả định hình học đã đúng. Bài không yêu cầu kiểm tra collision hay gameplay.

### 7.3. Phiếu sự cố giả lập

Giả sử người phụ trách muốn giữ trạng thái sau khi đã chỉnh vị trí B và màu nhấn, nhưng trước lần kéo nhầm A. Bộ bằng chứng học tập được cho như sau:

| Ứng viên | Thứ tự mốc | A.X | B.X | C.X | Base Color của M_LabAccent | Nạp/mở lại |
|---|---:|---:|---:|---:|---|---|
| S0 | 0 | -200 | 0 | 200 | (0.1, 0.2, 0.8) | Đã được kiểm tra khi lập fixture |
| C1 | 1 | -200 | 100 | 200 | (0.1, 0.2, 0.8) | Đã được kiểm tra khi lập fixture |
| C2 | 2 | -200 | 100 | 200 | (0.8, 0.2, 0.1) | Đã được kiểm tra khi lập fixture |
| C3 | 3, mới nhất | -150 | 100 | 200 | (0.8, 0.2, 0.1) | Đã được kiểm tra khi lập fixture |

Tất cả có Y = 0, Z = 50, Rotation bằng 0 và Scale bằng 1. Material path vẫn như đầu bài. Thứ tự 0–3 là chỉ số của dữ kiện giả lập, không giả định timestamp thực tế của máy.

**Kết quả cần khôi phục:** A.X = -200, B.X = 100, C.X = 200, material nhấn có Base Color (0.8, 0.2, 0.1); các quan hệ còn lại không đổi.

Không tính gộp các ứng viên thành một quá trình sửa trên cùng bản bằng chứng. Mỗi ứng viên là một nguồn riêng để đọc và so với cùng đích.

### 7.4. Lập một lượt thử hoàn chỉnh

Chọn **C2** vì nội dung của nó khớp đích. Mới nhất C3 có một thay đổi không mong muốn ở A; C1 thiếu màu mới.

Thực hiện trên một bản thử tạo từ C2:

1. Ghi đường dẫn đầy đủ của `.uproject` và mã ứng viên C2 vào phiếu.
2. Mở bằng engine tương ứng với fixture.
3. Mở `/Game/RecoveryLab/Maps/L_RecoveryLab`, không chỉ tin map mở mặc định.
4. Tìm ba nhãn Actor trong Outliner, xác nhận đủ ba Cube của bài.
5. Đọc Transform từng Actor trong Details; kiểm tra cả Rotation, Scale và quan hệ parent.
6. Từ ô material override của B, xác nhận đúng package path M_LabAccent.
7. Mở material để đọc giá trị Base Color; đối chiếu với ảnh chỉ như bằng chứng bổ sung.
8. Kiểm tra không có lỗi nạp liên quan đến các package trong ca.
9. Lưu nội dung trên bản thử nếu có thay đổi cần chốt, theo dõi lỗi ghi.
10. Đóng bình thường, mở lại đúng bản thử và lặp kiểm tra các mục 3–8.
11. Ghi kết quả thực tế và phần chưa chạy. Chỉ nhận mốc mới khi điều kiện chấp nhận đạt.

Có thể đặt tên bản thử đã chấp nhận là `Accepted_C2` trong cách tổ chức hồ sơ. Đây là nhãn quản lý bản sao, không phải lệnh đổi tên project hay yêu cầu tự sửa package path bằng hệ thống tệp.

### 7.5. Phiếu kiểm tra mẫu

```csv
check_id,target,expected,status
R01,project_path,Trial_C2/RecoveryLab.uproject,NOT_RUN
R02,level_path,/Game/RecoveryLab/Maps/L_RecoveryLab,NOT_RUN
R03,Marker_A.location,"-200,0,50",NOT_RUN
R04,Marker_B.location,"100,0,50",NOT_RUN
R05,Marker_C.location,"200,0,50",NOT_RUN
R06,all_marker_rotation,"0,0,0",NOT_RUN
R07,all_marker_scale,"1,1,1",NOT_RUN
R08,Marker_B.material,/Game/RecoveryLab/Materials/M_LabAccent,NOT_RUN
R09,material_base_color,"0.8,0.2,0.1",NOT_RUN
R10,reopen_same_project,all_relevant_checks_still_match,NOT_RUN
```

Đây là mẫu để điền, không phải báo cáo PASS sẵn. Khi chạy, ghi thêm quan sát thực tế, tên bằng chứng và người kiểm tra. Không chuyển NOT_RUN sang PASS từ phép tính trên giấy.

Một ảnh cảnh chỉ cho biết hình ảnh tại một thời điểm. Phiếu cần kết hợp đường dẫn, giá trị, tham chiếu và lượt mở lại để tránh nhận nhầm dự án hoặc bỏ sót material chưa lưu.

### 7.6. Vì sao dùng thiết kế này?

- **Map và material tách riêng:** người học phải kiểm tra hai package, thấy rõ cảnh mở được chưa đủ chứng minh màu mới đã được ghi.
- **Có Actor đối chứng A và C:** thay đổi sai ở A khiến tiêu chí “B đã đúng” chưa thể làm cả bài đạt.
- **Checkpoint mới nhất cố ý không khớp đích:** buộc chọn bằng nội dung, không thay timestamp cho quyết định.
- **Mỗi ứng viên là cả bản dự án:** giảm nguy cơ ghép nhầm map/material từ hai mốc trong bài đầu.
- **Không gây crash:** học quy trình kiểm chứng mà không đặt dữ liệu thật vào rủi ro. Bài này không đo hiệu quả phục hồi của plugin.

Nếu kích thước Cube hoặc pivot khác giả định, kiểm tra vị trí theo dữ liệu nhưng tạm dừng kết luận khoảng cách mép. Nếu dự án thử có external Actor, điều chỉnh phương án sao lưu thành bộ đầy đủ; không rút gọn thành một file map theo fixture đơn giản.

### 7.7. Điều kiện chấp nhận và giới hạn

Ca đạt khi:

- Xác định được nguồn bảo toàn và bản thử khác nhau.
- Chọn C2 bằng bảng nội dung, giải thích được tại sao không chọn C3.
- Ba Transform và tham chiếu material đúng đích.
- Không có lỗi nạp chưa giải thích liên quan đến ca.
- Sau lưu và mở lại đúng bản thử, kết quả vẫn khớp.
- Có bản ghi kết quả thực tế hoặc ghi rõ chưa chạy.

Ca chưa chứng minh gameplay, hiệu năng, đóng gói, khả năng khôi phục sau mọi crash hay độ bao phủ autosave. Không nâng kết quả của fixture thành một cam kết cho dự án thật.

Nếu C2 không còn nạp được trong môi trường hiện tại, giữ C2, ghi lỗi và thử xác nhận môi trường. Không lấy C3 rồi âm thầm sửa A mà vẫn ghi “C2 đã khôi phục thành công”. Có thể tạo một nhánh tái dựng từ C3, nhưng phải báo đúng nguồn và phần sửa đã thực hiện.

### 7.8. Bản ghi quyết định đầu-cuối

Với bảng dữ kiện đã cho, S0 chưa có vị trí B và màu mới; C1 có vị trí nhưng thiếu màu; C3 có thêm lỗi ở A. Vì vậy C2 là nguồn cần thử, không phải một kết quả đã được xác nhận trên máy. Phiếu bàn giao sau đây ghép quyết định đó với đúng phép kiểm R01–R10 và điểm dừng:

```json
{
  "caseId": "REC-01",
  "fixtureType": "manual_saved_project_copies_without_crash",
  "preservedSource": "Evidence_Original/C2",
  "trialProject": "Trial_C2/RecoveryLab.uproject",
  "selectedCandidate": "C2",
  "selectionBasis": "target_content_matches_and_A_C_remain_unchanged",
  "expected": {
    "level": "/Game/RecoveryLab/Maps/L_RecoveryLab",
    "actorXcm": {"Marker_A": -200, "Marker_B": 100, "Marker_C": 200},
    "allYcm": 0,
    "allZcm": 50,
    "allRotationDeg": [0, 0, 0],
    "allScale": [1, 1, 1],
    "material": "/Game/RecoveryLab/Materials/M_LabAccent",
    "baseColor": [0.8, 0.2, 0.1]
  },
  "requiredChecks": ["R01", "R02", "R03", "R04", "R05", "R06", "R07", "R08", "R09", "R10"],
  "executionStatus": "NOT_RUN",
  "acceptanceStatus": "WAITING_FOR_TRIAL_AND_REOPEN",
  "onMissingEnvironment": "BLOCKED_PRESERVE_CANDIDATE_NO_ENGINE_SWAP_ON_SOURCE",
  "onContentMismatch": "FAIL_RECORD_OBSERVATION_NO_SILENT_REPAIR",
  "onVerifiedReconstruction": "LABEL_AS_RECONSTRUCTION_WITH_SOURCE_AND_EDITS"
}
```

Phiếu là đặc tả đầu ra được đề xuất, không phải file cấu hình Unreal hoặc bằng chứng chạy thử. Khi thực hành, thêm đường dẫn dự án thực, phiên bản engine/plugin, quan sát và bằng chứng của từng R01–R10; chỉ cập nhật trạng thái sau phép kiểm tương ứng. Nếu đường dẫn đầy đủ có thông tin riêng, giữ bản gốc hạn chế truy cập và tạo bản đã che để bàn giao.

Nhánh lỗi có điểm dừng cụ thể: nếu C2 không nạp được do thiếu plugin, đánh dấu BLOCKED, giữ C2 và ghi môi trường thiếu; không công nhận C3 thay thế. Nếu sau mở lại C2 có màu cũ, ghi R09/R10 không đạt và kiểm tra đúng material/package đã lưu. Nếu cuối cùng phải sửa A trong bản tạo từ C3, đó là nhánh tái dựng có lịch sử riêng, không đổi nhãn thành “C2 phục hồi nguyên trạng”.

## 8. Quản lý thay đổi chưa lưu trong một ngày làm việc

### 8.1. Đóng một đơn vị công việc nhỏ

Một vòng làm việc thực tế có thể là:

```text
Chọn phạm vi nhỏ
-> Ghi mốc ban đầu
-> Chỉnh đúng nội dung
-> Kiểm tra kết quả và phụ thuộc
-> Lưu các package liên quan
-> Xác nhận không có lỗi ghi
-> Tạo mốc source control theo quy trình
-> Ghi việc tiếp theo
```

Không để “cuối ngày sẽ lưu hết” trở thành điểm chốt duy nhất. Một mốc tốt có mô tả ý nghĩa, ví dụ “B chuyển tới X=100, đổi màu nhấn, không đổi A/C”, thay vì “backup mới”.

Mốc local được lưu nhưng chưa submit vẫn có thể hữu ích, nhưng phải ghi rõ loại mốc. Không trình bày nó như một bản mà đồng đội đã nhận được.

### 8.2. Xem danh sách trước khi lưu hàng loạt

Lưu hàng loạt có thể ghi cả các thử nghiệm không muốn giữ. Trước khi chốt:

1. Xác định map và asset dự kiến thay đổi.
2. Xem các package chưa lưu mà Editor liệt kê.
3. Giải thích các mục ngoài dự kiến; không chọn tất cả theo thói quen.
4. Giữ hoặc bỏ từng thay đổi có chủ đích.
5. Đọc kết quả lưu và đối chiếu danh sách file thay đổi trong source control nếu có.

Bỏ thay đổi là một quyết định có thể mất dữ liệu. Nếu chưa rõ một package chứa công việc của ai hoặc vì sao bị sửa, giữ bản của nó và xác minh thay vì discard để làm danh sách sạch.

### 8.3. Autosave có kiểm chứng

Trên dự án thử, ghi lại các tùy chọn autosave hiện hành. Khi thấy autosave hoạt động, xem thông báo hoàn tất và dữ liệu ứng viên liên quan; không dùng một bộ đếm thời gian do mình đo để khẳng định engine đã lưu đúng nội dung.

Nếu muốn kiểm tra khả năng phục hồi thật của cấu hình dự án, đó là một bài test riêng có đầu vào bảo toàn, tiêu chí, môi trường và người chịu trách nhiệm. Không chèn hành động gây crash vào một dự án đang làm chỉ để “thử autosave”.

### 8.4. Chuẩn bị trước khi rời máy hoặc đổi nhánh

- Lưu phần được phép giữ và giải thích phần chưa lưu.
- Đóng phiên Editor trước thao tác ngoài ứng dụng có thể thay thế các file đang nạp.
- Ghi mốc source control và phần cục bộ chưa gửi.
- Kiểm tra dữ liệu ngoài kho, ví dụ file nguồn mới import.
- Ghi rõ bản thử nào đã được chấp nhận, bản nào chỉ là ứng viên.
- Giữ chính sách lưu trữ và backup của dự án; không tự xóa bản bảo toàn chỉ vì đã mở được map một lần.

## 9. Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm | Nguyên nhân cần kiểm tra | Hệ quả nếu tiếp tục | Cách sửa và điểm kiểm chứng |
|---|---|---|---|
| Mở lại rồi Save ngay | Chưa đối chiếu nội dung đang nạp với đích | Có thể chốt trạng thái thiếu lên vị trí làm việc và mất dấu ứng viên | Giữ đầu vào trước; ghi map/asset, thử trên bản riêng rồi đối chiếu R01–R10 |
| Chọn ứng viên mới nhất | Dùng thứ tự mốc thay kiểm tra nội dung | C3 giữ màu đúng nhưng làm A lệch 50 cm | So cả A/B/C và material như bảng C2/C3; giải thích bằng dữ kiện vì sao chọn nguồn |
| Map đúng nhưng màu vẫn cũ | Material riêng sai mốc hoặc Actor tham chiếu nhầm | Bố cục đạt nhưng bộ nội dung phục hồi chưa đạt | Browse từ override của B, đọc package và Base Color; lưu rồi mở lại đúng trial để kiểm R08–R10 |
| Coi Save Current Level như lưu mọi thứ | Bỏ qua package của material/Blueprint đang chỉnh riêng | Mở lại có thể mất phần chỉnh ngoài Level | Xem danh sách package, lưu có chủ đích và đọc lỗi; kiểm tra cả map lẫn asset sau mở lại |
| Bật Recovery Hub sau sự cố rồi chờ lịch sử cũ | Trước đó plugin chưa ghi giao dịch cần dùng | Không có dữ liệu quá khứ để phát lại; mất thời gian chờ một nguồn không tồn tại | Ghi giới hạn, kiểm tra autosave/revision đã có; không tạo crash để thử ép xuất hiện phiên |
| Xóa Saved trước khi điều tra | Nhầm dữ liệu engine sinh với dữ liệu không còn giá trị | Mất autosave, session hoặc log có thể là nguồn duy nhất | Bảo toàn Saved hiện có và kiểm tra đọc được trước; tách việc dọn sang nhiệm vụ khác |
| Copy riêng map của World Partition | Chưa tính package Actor ngoài map | Bản sao có thể thiếu Actor/tham chiếu dù có file .umap | Giữ bộ phụ thuộc, xem changelist hoặc danh mục liên quan và nạp bằng môi trường phù hợp |
| Revert chỉ để làm mất dấu chưa lưu | Chưa xác định phần sửa cục bộ cần giữ | Bỏ luôn công việc muốn cứu thay vì chỉ bỏ lỗi | Giữ bản cục bộ, xem phạm vi Revert và chỉ thực hiện khi đã chọn rõ nội dung được bỏ |
| Nhìn ảnh rồi báo phục hồi xong | Ảnh không chứng minh giá trị, tham chiếu và trạng thái trên đĩa | Bàn giao bản nhìn gần đúng nhưng thiếu dữ liệu hoặc không giữ được sau mở lại | Đọc Transform, material path/Base Color và thực hiện R10; ghi phần chưa chạy |
| Thử nhiều engine rồi lưu trên cùng bản | Trộn lỗi ban đầu với chuyển đổi môi trường | Không còn mốc sạch để biết thay đổi nào gây khác biệt | Ưu tiên môi trường ban đầu; mỗi thử nghiệm dùng bản riêng có nhãn và ghi phiên bản |
| Hai bản dự án cùng tên bị mở nhầm | Chỉ nhận diện bằng thumbnail hoặc tên ngắn | Phiếu kiểm đúng nhưng trỏ sai bản cần bàn giao | Ghi đầy đủ .uproject trước mỗi lượt và khi mở lại, đối chiếu tên trial với R01 |
| Không có hộp thoại recovery nên kết luận hết cách | Nhầm điều kiện của một giao diện với mọi nguồn dữ liệu | Bỏ qua autosave, revision hoặc bản sao còn có thể kiểm tra | Ghi hiện tượng, giữ ứng viên và lần lượt kiểm tra nguồn còn lại; báo BLOCKED nếu chưa đủ điều kiện |

Thói quen quan trọng là mô tả một điều đã quan sát, sau đó nêu giả thuyết và phép kiểm tra. “Material còn màu xanh sau mở lại” là quan sát. “Autosave bị lỗi” chỉ là một giả thuyết nếu chưa kiểm tra cấu hình, phạm vi lưu và đúng ứng viên.

## 10. Bài thực hành

Các bài độc lập. Dùng dự án thử hoặc trả lời trên giấy; không tác động bản làm việc thật.

### Bài 1. Chọn nguồn và khai báo phần thiếu

Một dự án thử không dùng external Actor có ba Cube Marker_A/B/C, pivot tâm, Rotation (0,0,0), Scale (1,1,1), Y = 0 và Z = 50 cm. Đích cần A.X = -200, B.X = 100, C.X = 200; override của B trỏ M_LabAccent có Base Color (0.8,0.2,0.1). Chỉ còn ba bản sao: S0 có X lần lượt (-200,0,200) và màu (0.1,0.2,0.8); C1 có X (-200,100,200) và vẫn màu xanh đó; C3 có X (-150,100,200), còn phiếu của nó ghi màu cam. S0/C1 đã nạp xác minh; C3 chưa nạp được vì thiếu plugin tương ứng. Mỗi ứng viên là một bản đầy đủ riêng, không cộng dồn.

1. Nguồn nào đã biết chắc có vị trí B mới?
2. Có đủ cơ sở báo “đã phục hồi đầy đủ” không?
3. Đề xuất một điểm làm việc tạm thời và ghi phần thiếu, không ghép file tùy tiện.

### Bài 2. Nhận ra phạm vi của một lần lưu

Trong dự án thử riêng không dùng external Actor, map `/Game/SaveScope/Maps/L_SaveScope` có B đang override `/Game/SaveScope/Materials/M_LabAccent`. Bạn đổi B.X từ 0 thành 100 rồi sửa Base Color của material từ (0.1,0.2,0.8) sang (0.8,0.2,0.1). Sau khi chỉ dùng Save Current Level và mở lại, B.X là 100 nhưng material vẫn xanh. Chưa có bằng chứng danh sách package và kết quả ghi material.

Nêu quan sát, ít nhất hai giả thuyết cần kiểm tra và thứ tự kiểm tra an toàn. Không kết luận ngay một tính năng engine hỏng.

### Bài 3. Soát một kế hoạch phục hồi không an toàn

Một bản kế hoạch ghi:

```text
Xóa Saved để dự án nhẹ hơn.
Sync toàn bộ workspace về mới nhất.
Lấy map có ngày sửa mới nhất chép vào Content.
Mở bằng engine mới hơn nếu engine cũ không mở.
Save All rồi báo hoàn tất.
```

Chỉ ra rủi ro của từng dòng. Viết một kế hoạch thay thế có đầu vào bảo toàn, một lượt thử và tiêu chí công nhận.

### Bài 4. Tách evidence và kết luận

Một người bàn giao bốn điều:

- Có ảnh B nằm ở X khoảng 100.
- File map đã có thời gian sửa mới.
- Lần mở lại báo thiếu một asset.
- Không có bản ghi material path.

Đích của ca là A.X = -200, B.X = 100, C.X = 200, cùng Y = 0, Z = 50, Rotation (0,0,0), Scale (1,1,1); B dùng `/Game/RecoveryLab/Materials/M_LabAccent` có Base Color (0.8,0.2,0.1), không có lỗi nạp liên quan và giữ nguyên sau mở lại. Có công nhận ca đạt từ bốn điều trên không? Viết ba phép kiểm tra bổ sung và một câu báo cáo trung thực về trạng thái hiện tại.

### Bài 5. Tìm bộ dữ liệu cần giữ

Một dự án dùng World Partition, plugin nội bộ có Blueprint cha và texture được import từ một thư mục nguồn ngoài repo. Hãy lập danh sách nhóm dữ liệu phải bảo toàn trước lượt thử.

Giải thích vì sao chỉ một .umap hoặc chỉ một revision không chứa file mới ngoài repo có thể chưa đủ.

## 11. Đáp án gợi ý Bài thực hành

Tự làm trước rồi mở phần này. Đây là lời giải theo dữ kiện giả lập; nó không thay báo cáo chạy trên máy của bạn.

<details>
<summary>Gợi ý Bài 1–5</summary>

### Bài 1

C1 đã biết chắc có B.X = 100 trong môi trường đã kiểm tra; nó vẫn thiếu màu cam. C3 có số liệu mong đợi về B và màu trong phiếu nhưng chưa được nạp xác minh với môi trường phù hợp, lại còn A bị dịch sai.

Chưa đủ để báo phục hồi đầy đủ. Có thể dùng bản thử từ C1 làm mốc tạm, ghi “giữ vị trí B, material vẫn ở trạng thái xanh; chưa tái dựng màu cam”. Nếu được phép tái làm màu theo dữ kiện đã biết, tạo nhánh riêng, sửa đúng material trong Editor, kiểm tra rồi ghi đây là phần tái dựng, không phải dữ liệu đã tự khôi phục từ C1.

C3 tiếp tục được giữ để kiểm tra sau khi có đúng môi trường. Không đổi engine hoặc gỡ plugin trên bản duy nhất để làm nó mở được.

### Bài 2

Quan sát là vị trí B tồn tại sau mở lại nhưng material vẫn xanh. Hai giả thuyết ban đầu: material chưa được lưu ở lượt trước; hoặc Actor đang tham chiếu một material khác với material đã chỉnh. Cũng cần kiểm tra có mở đúng bản dự án không.

Ghi đường dẫn dự án, map, material override của B, rồi mở đúng asset để đọc giá trị. Đối chiếu danh sách package đã lưu và lỗi ghi nếu có. Thực hiện sửa có chủ đích trên bản thử, lưu các package cần thiết, đóng bình thường và mở lại. Không dùng việc Level lưu đúng để suy tất cả asset đã lưu.

### Bài 3

- Xóa Saved có thể loại bỏ nguồn phục hồi và log trước khi giữ chúng.
- Sync có thể làm thay đổi workspace đang chứa phần sửa cục bộ cần cứu.
- Map mới nhất không bảo đảm đúng nội dung hoặc đủ external package.
- Engine mới hơn có thể tạo thêm biến số chuyển đổi.
- Save All có thể chốt trạng thái chưa kiểm tra và làm nhầm việc “lưu được” với “phục hồi đúng”.

Kế hoạch thay thế: ghi sự cố và môi trường; giữ bản dự án cùng dữ liệu liên quan khi không còn ghi; tạo trial; chọn một nguồn có danh tính; nạp bằng môi trường đúng; kiểm tra đích và phụ thuộc; lưu rồi mở lại trên trial; báo rõ phần đạt và thiếu. Nếu một điều kiện chưa kiểm tra được, giữ trạng thái BLOCKED thay vì sửa đầu vào để ép qua.

### Bài 4

Chưa đạt. Thiếu asset là một lỗi nạp liên quan chưa giải thích, thời gian sửa map không chứng minh đúng bộ dữ liệu, ảnh không đủ chính xác để đọc Transform và không có material path.

Ba phép kiểm tra cần thêm:

1. Đúng đường dẫn dự án và map, đọc Transform của cả A/B/C trong Details.
2. Tìm asset thiếu, đối chiếu tham chiếu material của B và Base Color với đích.
3. Sau khi xử lý hợp lệ trên bản thử, lưu và mở lại đúng bản đó để kiểm tra toàn bộ.

Báo cáo phù hợp: “Đã thấy bố cục gần đích trong bản thử, nhưng chưa công nhận phục hồi vì còn asset thiếu và chưa đối chiếu material/lượt mở lại.”

### Bài 5

Giữ .uproject, Content và external Actor liên quan, Config, plugin nội bộ cùng dữ liệu/mã cần nạp class, Source nếu có, Saved hiện tại và hồ sơ source control. Giữ texture nguồn ngoài repo hoặc xác định được bản nguồn tương ứng. Ghi engine/plugin phiên bản phù hợp.

Một .umap không đại diện toàn bộ dữ liệu Actor của World Partition. Revision chỉ bao phủ nội dung thực sự được ghi nhận; không tự bao gồm file nguồn mới nằm ngoài kho. Bản bảo toàn và tiêu chí cần theo bộ phụ thuộc thực tế, không theo phần mở rộng dễ thấy nhất.

</details>

## 12. Câu hỏi tự kiểm tra

1. Vì sao Compile Blueprint hoặc chạy Play thành công chưa chứng minh thay đổi đã được lưu bền vững?
2. Save Current Level As tạo một Level dưới tên khác. Điều đó có bảo toàn riêng mọi material mà Level tham chiếu không? Vì sao?
3. Autosave và Undo khác nhau về nguồn dữ liệu cần kiểm tra sau khi Editor đã thoát như thế nào?
4. Bật Recovery Hub sau sự cố có thể tự tạo lại giao dịch trước khi plugin ghi không? Phạm vi hỗ trợ nào cần nhớ ở UE 5.6?
5. Vì sao một revision đã có trong source control hoặc một file .umap vẫn có thể chưa đủ cho ca phục hồi?
6. Khác biệt giữa trạng thái ứng viên được mở, được chấp nhận phục hồi và được tái dựng là gì? Phép kiểm nào còn thiếu nếu mới có ảnh đúng?

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. **Compile và Play không phải ghi package.** Chúng kiểm tra/xử lý logic trong ngữ cảnh chạy, còn phần sửa có thể vẫn chỉ ở bộ nhớ. Phải xem kết quả lưu đúng package rồi mở lại đúng bản để kiểm chứng; không suy Save từ việc không có lỗi compile.
2. **Không.** Level mới vẫn có thể tham chiếu asset dùng chung. Muốn bảo toàn bộ nội dung phải xác định map và các package phụ thuộc, kiểm tra nguồn riêng hoặc bản dự án đầy đủ; hai tên map không tự tạo hai material độc lập.
3. **Autosave là ứng viên trên đĩa theo cấu hình và lần ghi đã hoàn tất; Undo là lịch sử hoàn tác khả dụng của phiên.** Sau thoát, không giả định Undo còn dùng được. Với autosave vẫn phải kiểm tra map/content có được lưu, đúng mốc và đủ phụ thuộc; tên tính năng không bảo đảm lấy lại mọi phần sửa.
4. **Không.** Plugin chỉ có thể phát lại giao dịch đã được ghi. Tài liệu UE 5.6 giới hạn Recovery Hub ở chỉnh Level và Sequencer, kết hợp autosave; Beta và không bật mặc định. Vì vậy không coi material bất kỳ hoặc công việc trước khi bật là đã được bảo vệ.
5. **Revision không tự chứa file mới chưa thêm hoặc sửa cục bộ chưa ghi nhận; .umap không tự chứa mọi phụ thuộc.** Với OFPA còn có dữ liệu Actor ngoài map. Cần đối chiếu đúng bộ nội dung, plugin/môi trường và nguồn ngoài kho, thay vì chọn theo một file dễ thấy.
6. **Mở được mới cho phép kiểm tra, chưa đủ công nhận.** Chấp nhận phục hồi cần nội dung khớp đích, đối chứng không đổi, phụ thuộc đủ và kết quả giữ sau lưu/mở lại. Nếu phải sửa thêm từ C3 để tái tạo đích, ghi là tái dựng và nêu nguồn/thao tác; ảnh đúng chưa chứng minh material path, giá trị hay R10.

</details>

Khi chưa giải thích được một câu, quay lại nguồn dữ liệu hoặc phép kiểm tương ứng. Không lấy trạng thái “Editor đã mở” làm điều kiện đủ để tiếp tục trên bản được gọi là đã phục hồi.

## Checklist nghiệm thu

- [ ] Xác định dữ liệu nào chỉ ở bộ nhớ, package nào đã lưu và mốc source control nào thật sự chứa nội dung cần dùng.
- [ ] Ghi môi trường engine/plugin cùng trạng thái Editor; không đổi môi trường và ghi đè bản nguồn để thử.
- [ ] Có nguồn bảo toàn đọc được và bản thử riêng, ghi rõ đường dẫn .uproject để không mở nhầm.
- [ ] Giữ Saved, file cục bộ chưa gửi và dữ liệu nguồn ngoài kho liên quan; không dọn trước khi đánh giá.
- [ ] Chọn ứng viên bằng map, Actor đối chứng, giá trị và tham chiếu, không chỉ tên hoặc thời gian mới nhất.
- [ ] Kiểm tra đầy đủ map/material và external Actor nếu có; giải thích được lỗi nạp trước khi công nhận.
- [ ] Xem danh sách package cần giữ và lỗi ghi; không coi Save Level As, Compile hay Play là backup toàn bộ.
- [ ] Đóng bình thường, mở lại đúng bản thử và đối chiếu kết quả với cùng tiêu chí; không thay bằng một ảnh trước lưu.
- [ ] Ghi PASS, FAIL, BLOCKED hoặc NOT_RUN đúng bằng chứng; phân biệt phục hồi nguyên trạng với phần tái dựng.
- [ ] Bàn giao quyết định, phần thiếu và việc tiếp theo; chỉ chia sẻ bản bằng chứng đã rà soát thông tin riêng.

## 13. Kết luận

Một lần phục hồi đáng tin có ba đầu ra: **nguồn ban đầu còn được giữ, một bản thử đã được kiểm tra, và một bản ghi nói đúng phần lấy lại được**. Autosave, Recovery Hub và source control đóng góp những nguồn khác nhau; không có tên tính năng nào thay việc xác minh nội dung.

Sau khi có mốc tốt, giữ thói quen chốt các đơn vị công việc nhỏ, lưu đúng package và ghi lịch sử theo quy trình. Điều đó giảm cả lượng việc có thể mất lẫn sự mơ hồ khi phải tiếp tục sau một sự cố.

## Tài liệu tham khảo

Các liên kết dưới đây được chọn theo Unreal Engine 5.6. Khi dùng bản khác, đổi bộ chọn phiên bản trước khi áp dụng điều khiển.

- [Working with Levels](https://dev.epicgames.com/documentation/en-us/unreal-engine/working-with-levels-in-unreal-engine?application_version=5.6): lệnh lưu, lưu dưới tên khác và mở Level.
- [Editor Preferences](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-editor-preferences?application_version=5.6): phạm vi và tùy chọn autosave.
- [Recovery Hub](https://dev.epicgames.com/documentation/en-us/unreal-engine/recovery-hub-in-unreal-engine?application_version=5.6): điều kiện, phạm vi và giao diện plugin phục hồi.
- [Source Control Inside Unreal Editor](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-source-control-in-the-unreal-editor?application_version=5.6): checkout, submit, sync và trạng thái nội dung.
- [Directory Structure](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-directory-structure?application_version=5.6): vai trò của Content, Config, Source, Saved và các thư mục khác.
- [One File Per Actor](https://dev.epicgames.com/documentation/en-us/unreal-engine/one-file-per-actor-in-unreal-engine?application_version=5.6): dữ liệu Actor ở package ngoài và lưu ý bộ thay đổi.
- [Crash Reporting](https://dev.epicgames.com/documentation/en-us/unreal-engine/crash-reporting-in-unreal-engine?application_version=5.6): nội dung và vị trí báo cáo crash phục vụ điều tra.
