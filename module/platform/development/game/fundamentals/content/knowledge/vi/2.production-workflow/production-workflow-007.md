# Quản lý công việc, phiên bản và phối hợp giữa các vai trò

> **Trọng tâm bài học:** nối công việc, thay đổi nguồn và bản dựng bằng đầu ra có người chịu trách nhiệm cùng bằng chứng có thể kiểm tra lại. **Nguyên tắc cốt lõi:** chỉ nghiệm thu trên đúng phiên bản và đúng lát hành vi đã thống nhất; hoàn tất phần riêng của một vai trò chưa đủ để đóng tính năng đầu-cuối.

## Mục tiêu học tập

- Phân biệt trạng thái công việc, phiên bản nguồn và bản dựng có thể chơi.
- Viết một công việc có người chịu trách nhiệm, đầu vào, phạm vi và tiêu chí nghiệm thu rõ ràng.
- Tổ chức bàn giao giữa thiết kế, lập trình, mỹ thuật, âm thanh và kiểm thử theo phụ thuộc thực tế.
- Dùng nhánh, commit và yêu cầu hợp nhất để giữ dấu vết của một thay đổi có phạm vi nhỏ.
- Lập hồ sơ bản dựng và báo lỗi đủ thông tin để người khác tái hiện, đánh giá và quyết định sửa hoặc hoàn tác.

Một tính năng game thường đi qua nhiều bàn tay trước khi người chơi có thể sử dụng: người thiết kế mô tả luật, lập trình viên hiện thực trạng thái, họa sĩ làm hình ảnh dễ đọc, người phụ trách âm thanh tạo tín hiệu, rồi người kiểm thử kiểm tra toàn bộ trải nghiệm. Nếu mỗi người chỉ xác nhận phần riêng của mình, nhóm vẫn có thể nhận được một bản dựng không mở được, vật phẩm phát thưởng hai lần hoặc cửa trông đã mở nhưng nhân vật không đi qua được.

Bài học này xây dựng một cách làm gọn cho nhóm game nhỏ: chia công việc thành đầu ra kiểm chứng được, theo dõi thay đổi bằng quản lý phiên bản và bàn giao bằng bằng chứng trên đúng bản dựng. Các bảng, mã công việc và game trong ví dụ đều là dữ liệu giả định phục vụ học tập. Quy trình được đề xuất để điều chỉnh theo quy mô nhóm, không phải quy định bắt buộc của một engine hay nền tảng phát hành.

## 1. Ba lớp thông tin phải nối được với nhau

### 1.1. Công việc trả lời câu hỏi về cam kết

Một thẻ công việc mô tả điều nhóm muốn thay đổi và bằng cách nào biết thay đổi đó đã đạt. Thẻ cần giúp trả lời: ai đang chịu trách nhiệm, cần đầu vào nào, đang bị chặn ở đâu và còn điều gì chưa được xác nhận.

“Làm âm thanh”, “sửa màn một” hay “code xong cửa” là cách nói thuận tiện trong hội thoại nhưng chưa đủ để bàn giao. Người nhận không biết âm thanh phát khi nào, sửa màn theo luật nào hoặc cửa phải chặn nhân vật trong những trạng thái nào.

Ví dụ rõ hơn:

> **LIGHT-12: Phản hồi khi bật cột đèn lần đầu.** Khi người chơi kích hoạt một cột chưa sáng, cột chuyển sang trạng thái sáng, bộ đếm tăng một và có thông báo nhìn thấy được. Âm thanh chỉ phát một lần theo kết quả kích hoạt; chạm lại không tăng bộ đếm và không phát lại âm thanh thành công.

Thẻ trên mô tả hành vi quan sát được, không chỉ tên tệp cần sửa. Đội ngũ có thể chia thêm công việc kỹ thuật bên trong, nhưng vẫn giữ một điểm kiểm tra đầu-cuối.

### 1.2. Phiên bản trả lời câu hỏi về thay đổi

Các tệp có thể đã được sửa trên máy cá nhân nhưng chưa được ghi lại thành một mốc; một mốc có thể đã tồn tại cục bộ nhưng chưa được chia sẻ. Git phân biệt tệp đang làm việc, phần được chọn để ghi và commit đã ghi. Vì vậy, trước khi bàn giao cần biết thay đổi đang ở đâu, thay vì chỉ hỏi “đã lưu chưa”. Có thể tra mô hình này trong [Pro Git: Recording Changes to the Repository](https://git-scm.com/book/en/v2/Git-Basics-Recording-Changes-to-the-Repository).

Trong nhóm, nên liên kết thay đổi với mã công việc và lý do. Một commit mang tên “sửa tiếp” khiến người sau phải đoán, còn “LIGHT-12: phát phản hồi từ kết quả kích hoạt hợp lệ” cho biết ý định cần kiểm tra. Đây là quy ước của nhóm, không phải cú pháp Git bắt buộc.

### 1.3. Bản dựng trả lời câu hỏi về thứ đã được kiểm tra

Bản dựng là đầu ra có thể chạy trên một cấu hình cụ thể. Cùng một bộ nguồn nhưng khác phiên bản engine, tùy chọn xuất, nội dung được đóng gói hoặc tài nguyên bên ngoài có thể tạo điều kiện chạy khác nhau.

| Lớp | Ví dụ dấu vết | Điều dấu vết chưa tự chứng minh |
| --- | --- | --- |
| Công việc | LIGHT-12 đang ở cột Kiểm thử | Chưa chứng minh đã có bản dựng cho người thử |
| Thay đổi nguồn | Yêu cầu hợp nhất liên kết LIGHT-12 | Chưa chứng minh đã được hợp nhất hoặc chạy đúng |
| Mốc nguồn | Mã commit của nhánh tích hợp | Chưa chứng minh đúng cấu hình xuất hoặc đủ tài nguyên |
| Bản dựng | Mã build, nền tảng, dấu vân tay tệp | Chưa chứng minh mọi tiêu chí đã được kiểm tra |
| Bằng chứng | Kết quả ca thử trên chính build đó | Chưa chứng minh build khác cũng đạt |

Một đường truy vết hữu ích là:

```text
LIGHT-12 → thay đổi đã duyệt → mốc nguồn → build thử → ca thử → quyết định đóng hoặc mở lại
```

Không cần đưa mọi chi tiết lên mặt thẻ. Chỉ cần người kiểm thử lần được tới đúng build và người sửa lần ngược được tới đúng thay đổi.

## 2. Chia công việc để sớm nhìn thấy một vòng chơi

### 2.1. Cắt theo lát hành vi nhỏ

Nếu chia thành “làm toàn bộ code”, “làm toàn bộ hình ảnh”, “làm toàn bộ âm thanh”, nhóm dễ phát hiện vấn đề phối hợp quá muộn. Một cách khác là chọn lát hành vi nhỏ: người chơi tới một cột đèn, kích hoạt, nhìn thấy trạng thái đổi và thử chạm lại.

Lát đầu tiên có thể dùng hình khối và âm tạm, miễn nhóm nói rõ đó là tài nguyên tạm. Nó vẫn giúp kiểm tra luật kích hoạt một lần. Sau đó, thay tài nguyên bằng bản chính thức và kiểm tra lại vị trí, độ rõ, thời điểm phát cùng các nhánh bị từ chối.

Một lát hành vi không bắt buộc chứa toàn bộ chất lượng phát hành. Nó cần có ranh giới đủ rõ để trả lời câu hỏi đang được thử. Nếu mục tiêu là khả năng đọc tín hiệu, một hình khối không phân biệt được trạng thái sáng/tắt có thể không đủ, dù phép tăng điểm đã đúng.

### 2.2. Một thẻ công việc tối thiểu

| Trường | Nội dung cần ghi | Ví dụ cho LIGHT-12 |
| --- | --- | --- |
| Mục đích | Vì sao cần thay đổi | Người chơi nhận ra thao tác bật đèn đã được chấp nhận |
| Phạm vi | Hành vi hoặc đầu ra được làm | Trạng thái đèn, bộ đếm, tín hiệu thành công |
| Ngoài phạm vi | Điều cố ý chưa làm | Không làm lưu tiến trình, mạng hoặc tùy biến âm lượng |
| Người chịu trách nhiệm | Một người điều phối đến lúc nghiệm thu | Minh, phụ trách tích hợp hành vi |
| Người phối hợp | Ai cung cấp hoặc rà đầu vào nào | An xác nhận luật; Bình làm hình; Chi làm âm |
| Phụ thuộc | Điều phải có trước | Mã nhận diện riêng cho ba cột đèn, luật kích hoạt một lần |
| Tiêu chí | Điều kiện có thể đạt hoặc không đạt | Chạm lại không đổi bộ đếm; không phát âm thành công lại |
| Bằng chứng | Cách kiểm tra trên đúng đầu ra | Build được chỉ định, video ngắn và bảng ca thử |

Không dùng “chất lượng tốt” hoặc “trải nghiệm mượt” làm tiêu chí duy nhất. Nếu cần đánh giá cảm nhận, mô tả phiên thử và câu hỏi quan sát: người thử có chỉ đúng cột vừa sáng không, họ có hiểu vì sao chạm lại không được cộng thêm không. Kết quả ấy khác với việc bộ đếm nội bộ đúng.

### 2.3. Điều kiện trước khi nhận và trước khi đóng

**Sẵn sàng nhận việc** nghĩa là người nhận đủ thông tin để bắt đầu mà không phải tự quyết định một luật đang còn tranh luận. Với LIGHT-12, cần thống nhất thế nào là kích hoạt hợp lệ, ai cấp mã cột và âm thanh có phát khi chạm lại hay không.

**Hoàn tất** nghĩa là đạt tiêu chí của thẻ trên đầu ra đã chỉ định. Trong nhóm mẫu, một thẻ chỉ đóng khi thay đổi được rà, đã tích hợp, có build chạy được và ca thử liên quan đạt. Thẻ nguồn hình ảnh có thể có tiêu chí riêng, nhưng thẻ tính năng đầu-cuối vẫn phải kiểm tra ảnh đó trong game.

Nếu chỉ đặt một cột “Xong”, mọi người dễ dùng nó cho cả “xong phần tôi” và “đã sẵn sàng cho người thử”. Nên mô tả rõ ý nghĩa từng trạng thái.

### 2.4. Bảng công việc và việc đang bị chặn

Một bảng đơn giản có thể gồm:

```text
Chờ làm → Sẵn sàng → Đang làm → Chờ rà soát → Chờ kiểm thử → Hoàn tất
```

“Bị chặn” có thể là nhãn đi kèm bất kỳ trạng thái đang mở nào. Nhãn cần ghi nguyên nhân, người có thể tháo gỡ, đầu vào cần nhận và thời điểm cập nhật tiếp theo. “Chờ Bình” ít hữu ích hơn “chờ Bình xác nhận điểm neo mới của cột đèn; nếu đổi, Minh phải kiểm tra lại vùng tương tác”.

Với nhóm bốn người, nhóm có thể tự đặt giới hạn hai tính năng đầu-cuối đang làm cùng lúc. Khi cả hai đều chờ tích hợp, ưu tiên tháo điểm nghẽn thay vì mở thêm ba tính năng. Con số hai chỉ là lựa chọn minh họa; mục tiêu là giảm công việc bắt đầu nhiều nhưng chưa tạo đầu ra dùng được.

Không cộng tỷ lệ “code 100%, hình 100%, âm 100%” để suy ra tính năng hoàn tất. Một lỗi tích hợp còn tồn tại vẫn có thể làm toàn bộ lát chơi không sử dụng được.

## 3. Phối hợp bằng hợp đồng bàn giao

### 3.1. Vai trò và người không phải lúc nào cũng trùng nhau

Trong nhóm nhỏ, một người có thể kiêm thiết kế và kiểm thử, hoặc vừa lập trình vừa làm âm thanh. Vẫn cần nêu rõ họ đang ra quyết định ở vai trò nào. Người tạo đầu ra tự kiểm tra phần mình trước, rồi xin một góc nhìn khác ở điểm rủi ro nếu nhóm có khả năng bố trí.

| Vai trò | Quyết định hoặc đầu ra chính | Điều cần nhận từ vai trò khác |
| --- | --- | --- |
| Thiết kế | Luật, điều kiện thắng/thua, phản hồi mong muốn | Giới hạn kỹ thuật và kết quả chơi thử |
| Lập trình | Mô hình trạng thái, xử lý hành động, kết nối sự kiện | Luật rõ ràng, tài nguyên đúng quy cách |
| Mỹ thuật | Hình trạng thái, tỷ lệ, điểm neo, cách đọc tín hiệu | Kích thước trong game, camera, vùng tương tác |
| Âm thanh | Tệp âm, nhóm âm, thời điểm và quy tắc phát | Sự kiện nghiệp vụ chính xác, giới hạn nghe/chồng âm |
| Kiểm thử | Ca thử, điều kiện tái hiện và bằng chứng | Build xác định, dữ liệu bắt đầu, tiêu chí đã chốt |
| Điều phối | Ưu tiên, phụ thuộc, người xử lý quyết định mở | Rủi ro và tiến độ dựa trên đầu ra thực |

Người chịu trách nhiệm một thẻ không có nghĩa họ tự làm tất cả. Họ giữ cho các phần được kết nối và biết thẻ chưa đạt vì thiếu điều gì.

### 3.2. Hợp đồng nhỏ hơn một tài liệu khổng lồ

Giả sử lập trình viên cần phát tín hiệu khi đèn được bật. Một dòng “âm thanh chơi lúc chạm cột” có thể dẫn tới phát âm ở mọi khung hình nhân vật đứng trong vùng. Hợp đồng rõ hơn là:

```yaml
interaction: activate_beacon
input:
  beacon_id: một trong ba mã cột của màn
precondition:
  - ván đang chơi
  - người chơi ở trong vùng tương tác
  - cột chưa được kích hoạt
accepted_result:
  - cột được ghi nhận là đã kích hoạt
  - bộ đếm bằng số cột đã kích hoạt
  - phát sự kiện BeaconActivated với beacon_id
rejected_result:
  - không đổi trạng thái cột hoặc bộ đếm
  - không phát BeaconActivated
presentation:
  - hình cột sáng theo trạng thái đã xác nhận
  - âm thành công phản ứng với BeaconActivated
  - thông báo chữ cho biết số cột đã bật
```

Đây là đặc tả minh họa, không phải tệp bắt buộc của một engine. Nó xác định nguồn quyết định: luật chấp nhận hành động trước, rồi hình và âm phản ứng. Không cấp tiến độ trong callback kết thúc âm thanh hoặc hoạt ảnh.

### 3.3. Tài nguyên cần thông số và ngữ cảnh

Một bàn giao hình ảnh nên có ít nhất tên định danh, trạng thái sử dụng, kích thước hoặc đơn vị, điểm neo, cách nhập và hình xem trước trong ngữ cảnh. Ví dụ: “cột sáng và cột tắt cùng khung 64 × 96 pixel, chân cột ở giữa cạnh dưới, không thay đổi vùng tương tác” rõ hơn “ảnh mới đẹp hơn”.

Một bàn giao âm thanh nên nêu sự kiện phát, phát một lần hay lặp, cách xử lý khi nhiều sự kiện tới gần nhau, mức nghe tham chiếu và tình trạng quyền sử dụng. Người tích hợp kiểm tra trong cùng hỗn âm của game, không chỉ nghe riêng một tệp.

Tài nguyên tạm cần được nhận diện trên thẻ hoặc hồ sơ build. Nếu tệp “final” vẫn dùng hình tạm, tên tệp không thay được trạng thái nghiệm thu.

### 3.4. Không biến một cuộc trò chuyện thành nguồn luật duy nhất

Trao đổi miệng giúp giải quyết nhanh, nhưng quyết định ảnh hưởng hành vi cần quay về thẻ hoặc hồ sơ thiết kế. Bản ghi ngắn nên có quyết định, lý do, tác động và đầu ra bị ảnh hưởng.

Ví dụ:

> **Quyết định D-04:** Chạm lại cột đã sáng không phát âm thành công. Lý do: âm thành công phải báo tiến độ mới. Tác động: cập nhật LIGHT-12, ca T2 và mô tả sự kiện. Âm báo bị từ chối là ngoài phạm vi đợt này.

Nhờ vậy người vào dự án sau không phải đọc lại nhiều ngày hội thoại để suy ra luật hiện hành.

## 4. Quản lý phiên bản phục vụ phối hợp

### 4.1. Đơn vị thay đổi đủ nhỏ để rà

Một nhánh công việc nên có mục tiêu dễ giải thích và tích hợp sớm. Có thể dùng `feat/LIGHT-12-beacon-feedback` làm tên nhánh trong nhóm mẫu. Việc thêm hình trạng thái đèn và nối phản hồi có thể đi cùng nếu chúng tạo một thay đổi nhất quán; sửa cả hệ lưu game không liên quan nên tách riêng.

Nhánh tách lịch sử phát triển, không giải quyết mọi xung đột về quyền quyết định. Khi hai nhánh sửa cùng đoạn, hợp nhất có thể cần giải quyết xung đột. Xem cơ chế trong [Pro Git: Basic Branching and Merging](https://git-scm.com/book/en/v2/Git-Branching-Basic-Branching-and-Merging).

Trước khi chuyển nhánh hoặc cập nhật nguồn, kiểm tra công việc chưa được ghi. Không coi việc tạo nhánh mới là đã tự lưu hoặc cô lập mọi thay đổi còn nằm trong thư mục làm việc. Giữ nguyên những thay đổi chưa rõ chủ sở hữu; trao đổi và chọn cách bảo toàn trước khi thao tác tiếp.

Các lệnh dưới đây chỉ để đọc tình trạng một repository thực hành đã có Git, không thay thế quy trình của dự án đang dùng:

```bash
git status --short
git diff
git diff --cached
git log -5 --oneline
```

Người mới nên biết mình đang xem phần chưa chọn, phần đã chọn hay lịch sử đã ghi. Nếu dùng giao diện đồ họa, vẫn cần hiểu cùng ba lớp đó.

### 4.2. Chọn tệp theo khả năng tái tạo

Quy tắc thiết kế kho nguồn nên bắt đầu bằng câu hỏi: người khác cần gì để dựng lại đầu ra và thứ nào có thể sinh lại?

| Nhóm tệp | Cách cân nhắc |
| --- | --- |
| Mã nguồn, luật, dữ liệu màn | Giữ phiên bản cùng thay đổi hành vi |
| Tài nguyên gốc và bản dùng trong game | Có quy ước rõ tệp nào là nguồn, tệp nào xuất từ công cụ và cách liên kết |
| Cấu hình dự án, thông số nhập, metadata engine cần thiết | Giữ các phần thực sự cần để người khác mở đúng dự án |
| Cache, tệp tạm, log cục bộ | Thường loại khỏi nguồn nếu tái tạo được và không phải bằng chứng cần lưu |
| Bản dựng cho người thử | Lưu tại nơi phân phối build được nhóm chấp thuận, liên kết về mốc nguồn |
| Khóa ký, token, dữ liệu người thử | Không gộp vào commit nguồn; dùng cơ chế bảo vệ phù hợp |

Danh sách cụ thể phụ thuộc engine và phiên bản. Chẳng hạn, tài liệu Godot cho 4.1 trở lên xác định `.godot/` là cache cần bỏ qua; không lấy danh sách của một phiên bản rồi áp dụng mù quáng cho mọi dự án. Xem [Godot: Version control systems](https://docs.godotengine.org/en/stable/tutorials/best_practices/version_control_systems.html).

Nếu thêm một mẫu vào `.gitignore`, nó không tự làm các tệp đã được Git theo dõi biến mất khỏi lịch sử hoặc ngừng được theo dõi. Vì vậy, không dùng việc thêm mẫu ignore làm bằng chứng đã xử lý xong một bí mật bị lộ. Phạm vi của ignore được nêu trong [tài liệu gitignore](https://git-scm.com/docs/gitignore).

### 4.3. Tệp lớn và tệp khó hợp nhất

Ảnh nguồn nhiều lớp, âm thanh và mô hình 3D có thể khó rà bằng cách so từng dòng. Git LFS lưu con trỏ trong Git và lưu nội dung lớn riêng; nhóm phải bảo đảm người nhận lấy được cả nội dung được con trỏ tham chiếu. Nó không tự biến hai bản chỉnh sửa ảnh thành một bản hợp nhất có ý nghĩa. Cơ chế con trỏ được mô tả trong [GitHub Docs: About Git Large File Storage](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-git-large-file-storage).

Về tổ chức công việc, có thể cho một người giữ quyền chỉnh một tài nguyên khó hợp nhất trong một khoảng bàn giao ngắn; nếu công cụ và máy chủ hỗ trợ khóa tệp, thống nhất cách lấy và trả khóa. Nếu chỉ thỏa thuận bằng bảng công việc, nói rõ đó là quy ước phối hợp, không phải khóa được hệ thống cưỡng chế.

Đổi tên tệp khi người khác đang dùng cũng là thay đổi giao diện bàn giao. Báo đường dẫn cũ, đường dẫn mới và những nơi phải cập nhật tham chiếu. Tránh tạo nhiều bản `final`, `final2`, `final-moi-nhat` để né việc ghi nhận lịch sử.

## 5. Rà thay đổi và tích hợp dựa trên hành vi

### 5.1. Yêu cầu hợp nhất là điểm đặt câu hỏi

Một yêu cầu hợp nhất nên giúp người rà biết điều gì thay đổi, tại sao, kiểm tra ở đâu và còn điều gì chưa đạt. Mẫu gọn:

```text
Công việc: LIGHT-12
Mục đích: người chơi nhận biết lần bật cột hợp lệ.
Phạm vi: trạng thái sáng/tắt, bộ đếm, sự kiện và phản hồi thành công.
Ngoài phạm vi: lưu game, mạng, âm báo khi bị từ chối.
Đầu vào đã chốt: hợp đồng activate_beacon và quyết định D-04.
Cách kiểm tra: dùng màn test ba cột; thử lần đầu, chạm lại và restart.
Bằng chứng: liên kết kết quả ca thử trên build do người rà chọn.
Rủi ro: hình mới đổi khoảng trống quanh chân cột; cần rà vùng tương tác.
Điểm cần xác nhận: thiết kế duyệt luật; mỹ thuật duyệt trạng thái; kiểm thử duyệt ca biên.
```

Nếu dùng GitHub, có thể liên kết issue và pull request để truy vết. Tự động đóng issue khi hợp nhất có điều kiện theo nhánh đích và cách liên kết; nó không thay việc nghiệm thu hành vi. Xem [GitHub Docs: Linking a pull request to an issue](https://docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/linking-a-pull-request-to-an-issue).

### 5.2. Không có xung đột dòng vẫn có thể có lỗi tích hợp

Giả sử họa sĩ tăng chiều cao cột nhưng giữ đường dẫn cũ; lập trình viên giảm vùng tương tác ở một tệp khác. Git có thể không báo xung đột văn bản, nhưng người chơi thấy tay nhân vật chạm cột mà không kích hoạt được. Hai thay đổi cần được xem trên cùng cảnh và cùng camera.

Tương tự, một người đổi tên sự kiện thành `BeaconActivated`, người khác tiếp tục nghe `BeaconTouched`. Không thể suy ra âm thanh đúng chỉ vì mỗi nhánh đều mở được. Cần chạy lát hành vi sau tích hợp.

Khi xảy ra xung đột có ý nghĩa thiết kế, cách giải không nên chỉ là chọn “bản của tôi” hoặc “bản của họ”. Hãy đối chiếu luật hiện hành, xác định dữ liệu phải giữ, thống nhất kết quả với chủ phần liên quan và thử lại các hành vi chịu tác động.

### 5.3. Hồ sơ build phải đủ để tái hiện

Trong nhóm mẫu, người tạo build ghi:

```yaml
build_id: island-light-test-018
source_revision: ghi mã commit thật khi tạo build
source_state: sạch, không chứa thay đổi cục bộ chưa ghi
engine: ghi đúng phiên bản và cấu hình công cụ đã dùng
platform: ghi hệ điều hành và kiến trúc đích
test_scene: beacon_lab
included_work:
  - LIGHT-12
known_limits:
  - không lưu tiến trình sau khi đóng ứng dụng
artifact_location: ghi vị trí build mà nhóm được phép truy cập
artifact_digest: ghi SHA-256 thật của tệp được phát cho người thử
```

Đây là mẫu hồ sơ, không phải một build đã được tạo. Các trường “ghi” phải được điền bằng dữ liệu thật khi sử dụng. Mã commit không đủ mô tả tệp đang chạy nếu lúc xuất vẫn có sửa cục bộ; dấu vân tay của tệp giúp phân biệt những bản có cùng tên.

Báo lỗi nên kèm build, nền tảng/thiết bị, bước bắt đầu, thao tác, kết quả mong đợi, kết quả thực tế và mức lặp lại quan sát được. Video hỗ trợ hiểu lỗi nhưng không thay mã build hoặc dữ kiện ban đầu. Tránh đưa dữ liệu cá nhân không cần thiết vào ảnh chụp hay log chia sẻ.

## 6. Sản phẩm mẫu: bàn giao tính năng ba cột đèn

### 6.1. Bối cảnh và luật đã thống nhất

Nhóm làm một game 2D chơi đơn tên **Đèn đường về**. Mục tiêu của lát chơi là bật đủ ba cột đèn A, B và C để mở cổng. Bản minh họa không có thời hạn, lưu game hoặc kết nối mạng.

Các quy tắc:

1. Một ván mới bắt đầu với tập cột đã bật rỗng và cổng đóng.
2. Chỉ chấp nhận kích hoạt khi ván đang chơi và nhân vật ở vùng tương tác của cột.
3. Mỗi mã cột chỉ được ghi nhận một lần trong một ván.
4. Bộ đếm luôn bằng số mã riêng biệt đã ghi nhận, trong khoảng 0–3.
5. Cổng mở khi và chỉ khi đã ghi nhận cả A, B và C.
6. Âm thành công phát cho kết quả bật mới; chạm lại cột đã sáng không phát lại.
7. Restart xóa tập cột đã bật, đưa bộ đếm về 0 và đóng cổng.

Thiết kế quy định rằng bộ đếm và trạng thái cột là phản hồi nhìn thấy được, nên tắt âm không được làm người chơi mất thông tin tiến độ thiết yếu.

### 6.2. Phân công và phụ thuộc

Nhóm giả định có bốn người: An phụ trách thiết kế và ưu tiên, Minh lập trình, Bình mỹ thuật, Chi âm thanh và hỗ trợ kiểm thử. Việc một người kiêm vai trò được ghi rõ để không nhầm rằng kiểm thử độc lập đã xảy ra khi chỉ tác giả tự xem.

| Mã | Đầu ra | Chịu trách nhiệm | Đầu vào cần có | Người rà / bằng chứng |
| --- | --- | --- | --- | --- |
| LIGHT-10 | Luật A/B/C, restart và ca biên | An | Mục tiêu lát chơi | Minh xác nhận mô hình triển khai được |
| LIGHT-11 | Trạng thái cột, bộ đếm, cổng với hình tạm | Minh | LIGHT-10 | An đối chiếu luật; tự kiểm tra chuỗi hành động |
| LIGHT-13 | Hai trạng thái hình cột cùng điểm neo | Bình | Camera, kích thước và vị trí đã chốt | Minh nhập thử; An xem khả năng phân biệt |
| LIGHT-14 | Âm thành công và quy tắc sử dụng | Chi | Sự kiện bật mới, giới hạn chồng âm | Minh nối thử; Chi nghe trong game |
| LIGHT-12 | Tích hợp phản hồi đầu-cuối | Minh | LIGHT-11, LIGHT-13, LIGHT-14 | An rà luật; Bình/Chi rà phần trình bày |
| LIGHT-15 | Hồ sơ build và ca thử lát chơi | Chi | Build tích hợp do Minh tạo | An quyết định đóng hoặc mở lại LIGHT-12 |

LIGHT-13 và LIGHT-14 có thể chạy song song sau khi hợp đồng được chốt. LIGHT-12 có thể thử trước bằng tài nguyên tạm, nhưng chỉ nhận nghiệm thu bản tài nguyên chính khi đã tích hợp đúng đầu vào của hai thẻ kia.

```mermaid
flowchart TD
    D["Chốt luật và hợp đồng"] --> P["Lõi trạng thái với tài nguyên tạm"]
    D --> V["Hình cột và điểm neo"]
    D --> A["Âm và quy tắc phát"]
    P --> I["Tích hợp một lát chơi"]
    V --> I
    A --> I
    I --> R["Rà thay đổi và thử trong cảnh"]
    R --> B["Tạo build có định danh"]
    B --> T["Chạy ca thử trên đúng build"]
    T --> G{"Đạt tiêu chí?"}
    G -->|"Có"| C["Lưu bằng chứng và đóng thẻ"]
    G -->|"Không"| F["Ghi lỗi và giao người xử lý"]
    F --> I
```

### 6.3. Gói bàn giao nguồn và nội dung

Nhóm đề xuất các vùng sở hữu dưới đây trong repository thực hành. Đây là cấu trúc của ví dụ, không phải yêu cầu đổi cấu trúc repository khác:

```text
rules/beacons.md               An giữ luật hiện hành
scripts/beacon_controller      Minh giữ xử lý hành động
scenes/beacon_lab              Minh điều phối thay đổi cảnh chung
assets/beacons/                Bình giữ hình và quy cách nhập
assets/audio/beacon_success    Chi giữ âm thành công
tests/beacon_cases.md          Chi giữ ca thử, An rà tiêu chí
```

Trong engine thực tế, tệp có phần mở rộng và metadata riêng. Nhóm ghi các phần đó theo công cụ đã chọn, không đoán từ cây minh họa.

Bình gửi hình cột sáng/tắt cùng điểm neo. Chi gửi âm cùng mô tả “một lần cho mỗi `BeaconActivated` hợp lệ”. Minh không tăng bộ đếm từ sự kiện va chạm thô mà chuyển yêu cầu qua phần luật; sau khi luật chấp nhận mới phát sự kiện trình bày.

Hồ sơ thay đổi LIGHT-12 liên kết ba đầu vào: phiên bản luật đã duyệt, bản hình đã nhập và bản âm đã chọn. Nếu một đầu vào đổi trong lúc rà, kết quả cũ không tự được dùng cho phiên bản mới.

### 6.4. Kết quả mong đợi có thể kiểm tra bằng bảng

Bảng sau là đặc tả kiểm thử, không phải kết quả chạy thực tế. Mỗi ca bắt đầu bằng restart trừ T2 tiếp tục ngay sau T1; “trong vùng” là điều kiện đầu vào đã được thiết lập.

| Ca | Đầu vào / thao tác | Trạng thái cuối mong đợi | Phản hồi mong đợi |
| --- | --- | --- | --- |
| T1 | Trong vùng A, kích hoạt A | Tập `{A}`, bộ đếm 1, cổng đóng | A sáng, báo 1/3, âm thành công một lần |
| T2 | Sau T1, tiếp tục kích hoạt A ba lần | Vẫn `{A}`, bộ đếm 1, cổng đóng | Không tăng tiến độ, không thêm âm thành công |
| T3 | Restart; kích hoạt B, A, C khi ở đúng vùng | Tập `{A,B,C}`, bộ đếm 3, cổng mở | Ba lần bật mới; cổng nhìn thấy mở và đi qua được |
| T4 | Restart; ngoài vùng C nhưng gửi yêu cầu C | Tập rỗng, bộ đếm 0, cổng đóng | Không báo bật C thành công |
| T5 | Restart; tắt âm; kích hoạt A, B, C đúng vùng | Tập ba mã, bộ đếm 3, cổng mở | Tiến độ và trạng thái vẫn đọc được bằng hình/chữ |
| T6 | Bật A và C; restart | Tập rỗng, bộ đếm 0, cổng đóng | Cả ba hình về tắt, không phát âm thành công do restart |

Chạy T3 chỉ với bộ đếm hiển thị chưa đủ: cổng có thể đổi ảnh nhưng collider vẫn chặn. Bằng chứng cần ghi cả hình và hành vi đi qua. Ngược lại, chỉ đi qua được cũng chưa kiểm tra rằng trước cột thứ ba cổng còn bị khóa.

### 6.5. Một sự cố phối hợp và cách xử lý

Trong buổi rà giả định, T2 làm bộ đếm giữ ở 1 nhưng âm thành công lặp ba lần. Minh cho rằng logic cấp tiến độ đã đúng, còn Chi nghe thấy âm đang nối với sự kiện chạm vùng chứ không phải kết quả bật mới.

Nhóm xử lý như sau:

1. Giữ LIGHT-12 mở vì một tiêu chí phản hồi chưa đạt; không sửa kết quả T2 thành đạt chỉ vì bộ đếm đúng.
2. Ghi lỗi với build cụ thể, chuỗi T1 → T2 và số lần phát âm quan sát được.
3. Đối chiếu hợp đồng: chỉ `BeaconActivated` hợp lệ tạo âm thành công.
4. Minh đổi chỗ nối sự kiện, Chi rà lại trong game; không sửa âm gốc để che việc gọi lặp.
5. Tạo build mới và chạy lại T1, T2, T3, T5, T6 vì chúng liên quan tới phản hồi thành công và reset.
6. Lưu bằng chứng mới, giữ kết quả thất bại của build cũ trong hồ sơ để biết đã sửa lỗi nào.

Nếu chưa thể tạo build mới, trạng thái đúng là chờ kiểm thử, không phải hoàn tất. Nếu âm vẫn chỉ là tệp tạm được duyệt cho thử luật, có thể đóng thẻ nguyên mẫu theo tiêu chí đã chốt, nhưng không được ghi thành “tích hợp âm chính thức đạt”.

### 6.6. Vì sao gói bàn giao này hoạt động?

- **Một nguồn quyết định tiến độ:** tập mã cột hợp lệ quyết định bộ đếm và cổng; hình/âm không cấp tiến độ riêng.
- **Lát hành vi có thể quan sát:** T1–T6 nối đầu vào, trạng thái và phản hồi nên rà được cả code lẫn tài nguyên.
- **Phụ thuộc có thể tháo riêng:** hình, âm và lõi có thể tiến hành song song sau khi thống nhất hợp đồng, nhưng tích hợp vẫn có người giữ trách nhiệm.
- **Phiên bản của bằng chứng rõ:** lỗi trên build cũ không bị xóa; build mới có định danh riêng và kết quả mới.
- **Biên không bị giấu:** chạm lại, ngoài vùng, tắt âm và restart đều nằm trong phạm vi đã chọn.

Khi nhóm làm phiên nhiều người, quyền quyết định trạng thái còn cần quy ước với phía có thẩm quyền và xử lý thông điệp trùng. Không suy từ ví dụ chơi đơn này rằng callback cục bộ đủ bảo đảm tiến độ trên mạng; đó là phạm vi cần thiết kế riêng.

## 7. Giữ nhịp phối hợp mà không biến thành họp liên tục

Một buổi trao đổi ngắn nên tập trung vào đầu ra và quyết định: từ lần trước đã có gì có thể xem, điều gì chặn bước tiếp, ai cần xác nhận và phải kiểm tra trên phiên bản nào. Không cần mỗi người đọc lại toàn bộ nhật ký hoạt động.

Ba thời điểm hữu ích của nhóm mẫu:

- **Khi nhận việc:** chốt đầu vào, phạm vi, người rà và tiêu chí.
- **Khi sắp bàn giao:** báo thay đổi ảnh hưởng giao diện, tài nguyên, cảnh chung hoặc cách thử.
- **Khi có build:** chơi cùng một lát ngắn, ghi bằng chứng và quyết định việc còn mở.

Nếu một thẻ bị chặn nhiều lần vì chưa rõ luật, đưa quyết định thiết kế lên trước. Nếu tất cả thẻ đều chờ một người tích hợp, giảm số thẻ đang làm hoặc phân tách cảnh/tài nguyên để bớt tranh chấp. Nếu rà mất thời gian vì thay đổi quá lớn, thu nhỏ phạm vi bàn giao thay vì chỉ thêm người xem.

Dữ liệu tiến độ nên phản ánh đầu ra: số lát đã có build, số lỗi đang ngăn buổi thử, thời gian chờ phản hồi và các quyết định còn mở. Không dùng số commit, số dòng mã hoặc số tệp hình làm thước đo trực tiếp chất lượng đóng góp của từng người; các công việc khác nhau có bản chất khác nhau.

## 8. Khi cần sửa lại hoặc hoàn tác

Không phải mọi lỗi đều nên xử lý bằng cùng một thao tác phiên bản. Trước hết xác định thay đổi chưa chia sẻ hay đã đi vào nhánh chung, build nào đã phát và ai đang dựa vào nó.

Với thay đổi đã được chia sẻ, một phương án thường dùng là tạo thay đổi đảo ngược có thể rà và thử lại. `git revert` ghi commit mới để đảo tác động của commit đã chọn; nó không xóa chuyện commit cũ từng tồn tại. Revert một merge có thêm lựa chọn cần hiểu rõ, không nên chạy theo một công thức đoán. Xem [tài liệu git-revert](https://git-scm.com/docs/git-revert).

Cần tách hai việc: đảo nguồn và thay bản dựng đang được dùng. Nguồn đã quay lại một trạng thái chưa có nghĩa người kiểm thử đã nhận đúng build thay thế. Khi thu hồi một build lỗi, ghi build nào không dùng nữa, build nào thay thế, tình trạng dữ liệu và những ca phải chạy lại.

Nếu máy đang có sửa chưa ghi hoặc thay đổi của người khác, không dùng thao tác xóa cưỡng bức chỉ để làm thư mục “sạch”. Ghi nhận và bảo toàn phần đó trước; giới hạn hoàn tác đúng thay đổi cần xử lý. Một lần sửa tiến độ âm thanh không cho phép xóa ảnh mới của họa sĩ chưa được bàn giao.

## Lỗi thường gặp và cách sửa

| Cách làm sai hoặc biểu hiện | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Chuyển thẻ tính năng sang Hoàn tất ngay khi pull request đã được hợp nhất | Đồng nhất mốc nguồn với hành vi trên build; ảnh, âm hoặc cấu hình xuất có thể vẫn sai | Giữ trạng thái chờ kiểm thử cho tới khi có build định danh và kết quả ca thử tương ứng; chỉ đóng theo tiêu chí đã chốt |
| Phát nhiều tệp cùng tên rồi dùng video không có mã build để kết luận bản mới còn lỗi | Không biết tệp nào đã chạy; nhóm có thể sửa lại lỗi của bản cũ hoặc bỏ sót lỗi mới | Ghi build ID, mốc nguồn và dấu vân tay tệp; chỉ đối chiếu báo lỗi sau khi xác định đúng hiện vật cùng bước tái hiện |
| Hai người cùng đổi cảnh hoặc ảnh nhị phân rồi chọn bản mới nhất theo thời gian | Một thay đổi hợp lệ của người khác có thể bị mất; không có xung đột văn bản không có nghĩa kết quả thiết kế đã hợp nhất | Chốt người điều phối tệp khó hợp nhất và cửa sổ bàn giao; giữ cả hai thay đổi để đối chiếu, tích hợp theo quyết định và thử lại hành vi bị ảnh hưởng |
| Người nhận thấy con trỏ LFS trong lịch sử và coi tài nguyên đã sẵn sàng | Con trỏ không phải nội dung ảnh hoặc âm; máy tích hợp có thể thiếu tệp thực để nhập hoặc xuất | Kiểm tra quyền truy cập và khả năng lấy đúng nội dung LFS; mở hoặc nhập tài nguyên trên máy nhận trước khi xác nhận bàn giao |
| Thêm mẫu ignore rồi tuyên bố đã loại một tệp đang được theo dõi hoặc xử lý xong bí mật | Ignore không tự thay trạng thái tệp đã theo dõi hay xóa nội dung từng chia sẻ; nguy cơ hoặc xung đột vẫn còn | Kiểm tra trạng thái thực và lịch sử có liên quan; xử lý tệp theo quy trình của dự án, xử lý thông tin xác thực bị lộ bằng quy trình riêng thay vì coi ignore là biện pháp thu hồi |
| Hoàn tác toàn bộ thư mục để chữa một lỗi âm, kể cả ảnh chưa ghi của người khác | Mở rộng phạm vi sửa và làm mất việc không liên quan; nguồn được đảo cũng chưa đổi build người thử đang dùng | Bảo toàn sửa cục bộ, xác định đúng thay đổi gây lỗi và người phụ thuộc; tạo phương án sửa/đảo có thể rà, rồi cấp build thay thế và thử lại ca liên quan |

## Bài thực hành

### Bài 1. Viết lại một công việc mơ hồ

Nhóm có thẻ “Bình làm lại cột đèn cho đẹp”. Dữ kiện đã chốt: hình sáng và tắt phải phân biệt được khi nhìn ở độ phân giải thử 1280 × 720; hai trạng thái dùng cùng điểm neo; luật và vùng tương tác hiện tại không đổi. Nhóm chưa đo hoặc đặt ngưỡng tương phản cụ thể.

Viết lại thẻ gồm mục đích, phạm vi, ngoài phạm vi, người chịu trách nhiệm, đầu vào cần nhận và ba tiêu chí kiểm tra. Tách tiêu chí kỹ thuật chắc chắn khỏi điều cần quan sát khi chơi thử; không tự bịa ra một kết quả thử đã có.

### Bài 2. Chọn đúng điểm kiểm tra tích hợp

Tính năng cửa có ba thay đổi độc lập: An đổi luật từ hai sang ba cột; Minh đổi điều kiện mở cửa; Bình chỉ cập nhật ảnh có ba đèn báo. Cả ba phần đã được rà riêng, chưa có build chung. Một người đề nghị đưa thẻ tính năng sang Hoàn tất.

Hãy viết quyết định trạng thái, ít nhất bốn ca thử đầu-cuối và gói thông tin cần cung cấp cho người thử. Bao gồm trường hợp mới bật hai cột, chạm lại một cột và restart. Nêu một lỗi có thể không gây xung đột dòng nhưng vẫn làm game sai.

### Bài 3. Xử lý báo lỗi thiếu phiên bản

Người thử gửi video “âm bật cột vẫn bị lặp”. Có hai build cùng tên tệp `island-test.zip`: bản thử 018 dùng sự kiện chạm vùng, bản 019 dự kiến đổi sang sự kiện bật mới. Người thử không nhớ tải bản nào. Máy Minh còn ảnh mới của Bình chưa được ghi nhận, không liên quan lỗi âm.

Lập kế hoạch xử lý theo thứ tự: thông tin phải xác minh, cách cung cấp build nhận diện được, ca thử tối thiểu, người cần tham gia và cách bảo toàn sửa cục bộ. Nêu vì sao chưa thể tuyên bố bản 019 còn lỗi hoặc cần hoàn tác toàn bộ dự án.

### Bài 4. Thiết kế một gói bàn giao có tài nguyên khó hợp nhất

Một bài độc lập dùng game chơi đơn **Cầu Xanh**. Hà phụ trách luật và kiểm thử, Nam phụ trách lập trình và tích hợp, Vy phụ trách hình và âm. Tính năng ENERGY-07 có luật: năng lượng ban đầu là 2, tối đa 3; kích hoạt vật phẩm E1 khi ở đúng vùng tăng 1 năng lượng và tiêu thụ E1 đúng một lần. Nếu đã đủ 3 thì từ chối, giữ E1 và không phát âm thành công. Restart trả năng lượng về 2 và phục hồi E1.

Nam cần nối hành vi trong cảnh dùng chung; Vy cũng muốn chỉnh vị trí hình E1 trong chính cảnh đó. Ảnh mới của Vy được lưu qua LFS, máy Nam chưa xác nhận đã lấy được nội dung thực. Nhóm mới thống nhất tài nguyên tạm cho thử luật; chưa có build tích hợp hay kết quả thử hình/âm chính thức.

Nộp một gói ngắn gồm: (a) ba đầu ra gắn đúng người chịu trách nhiệm và người rà; (b) thứ tự nhận, giữ quyền chỉnh và trả cảnh dùng chung mà không bỏ mất thay đổi của ai; (c) điều kiện nhận tài nguyên thực và tạo build truy vết được; (d) ít nhất bốn ca nghiệm thu, có đầu vào, kết quả năng lượng, trạng thái E1 và phản hồi; (e) trạng thái hiện tại của thẻ tính năng cùng điều kiện để đóng. Không tự ghi rằng LFS đã tải, build đã chạy hoặc người dùng đã đọc rõ hình nếu chưa có bằng chứng.

<details>
<summary>Gợi ý đối chiếu Bài thực hành 1–4</summary>

**Bài 1.** Có thể đổi thành “Bàn giao hình cột sáng/tắt giữ nguyên điểm neo”. Bình chịu trách nhiệm hình, Minh cung cấp cảnh và camera thử; An rà ý nghĩa trạng thái. Ngoài phạm vi là đổi luật, collider và thêm hiệu ứng chưa được giao. Tiêu chí kỹ thuật gồm cùng điểm neo, nhập không mất tệp/tham chiếu và không thay vùng tương tác. Khả năng phân biệt sáng/tắt cần quan sát trên đúng cảnh ở 1280 × 720; ghi cách kiểm tra và người xác nhận, không khẳng định người chơi đã phân biệt được. Nếu cần chuẩn tiếp cận hoặc ngưỡng tương phản, nhóm phải chọn yêu cầu rõ thay vì tự coi một con số là luật sẵn có.

**Bài 2.** Giữ trạng thái mở, chuyển tới kiểm thử khi có build tích hợp. Các ca phù hợp gồm: hai cột riêng biệt vẫn khóa; ba cột mở và đi qua được; chạm lại không đủ ba mã; restart đóng cửa và xóa bộ đếm. Có thể thêm thử thứ tự kích hoạt khác. Gói thử có build ID, mốc nguồn, engine/cấu hình, màn bắt đầu và tiêu chí. Ảnh đã có ba đèn nhưng điều kiện collider vẫn dùng hai là một lỗi ngữ nghĩa, dù các tệp không xung đột.

**Bài 3.** Xác minh tệp đã chạy bằng mã build hoặc dấu vân tay; lấy bước tái hiện và điều kiện âm. Cấp build 019 có định danh riêng sau khi xác nhận nội dung xuất đúng; không chỉ đổi tên build 018. Chạy lần bật hợp lệ, chạm lại, restart rồi bật lại, đối chiếu bộ đếm và số âm. Minh kiểm tra nơi nối sự kiện, Chi nghe và rà phản hồi, người thử dùng đúng tệp được chỉ định. Bảo toàn ảnh chưa ghi trước mọi thao tác phiên bản. Video chưa xác định build không đủ kết luận về bản 019; lỗi cục bộ âm thanh cũng chưa cho phép xóa hay đảo toàn bộ phần việc khác.

**Bài 4.** Có thể bàn giao theo ba đầu ra:

| Đầu ra | Người giữ trách nhiệm | Người rà và điều cần xác nhận |
| --- | --- | --- |
| Luật ENERGY-07 và ca thử | Hà | Nam rà điều kiện tăng, từ chối và restart có thể triển khai rõ |
| Hình/âm E1 và quy cách nhập | Vy | Nam kiểm tra đã có nội dung LFS thực, nhập được; Hà rà ý nghĩa trạng thái trong cảnh |
| Lõi luật, cảnh tích hợp và hồ sơ build | Nam | Hà chạy ca thử; Vy rà vị trí hình và thời điểm âm trên cùng build |

Nam và Vy chốt một mốc cảnh ban đầu, ghi rõ phần mỗi người cần đổi và không chỉnh cảnh chung đồng thời trong cửa sổ bàn giao đã thỏa thuận. Ví dụ Nam giữ cảnh để nối luật với tài nguyên tạm, bàn giao mốc đã ghi và mô tả điểm nối cho Vy; Vy chỉnh vị trí trên mốc đó, bàn giao lại để Nam rà tham chiếu và tích hợp. Nếu phát sinh hai bản song song, giữ cả hai để đối chiếu, không chọn bỏ một bản chỉ vì tên hoặc thời gian. Đây là quy ước của nhóm; muốn khóa cưỡng chế phải kiểm tra công cụ có hỗ trợ và đã dùng đúng cơ chế khóa hay chưa.

Trước khi xuất bản tích hợp, Nam xác nhận ảnh không còn chỉ là con trỏ, lấy được nội dung đúng phiên bản, mở/nhập được và có đủ tham chiếu trong cảnh. Hồ sơ build nối ENERGY-07 → thay đổi đã rà → mốc nguồn và trạng thái nguồn → cấu hình engine/nền tảng → build ID và dấu vân tay → ca thử. Phần quyền sử dụng tài nguyên và giới hạn bản thử cũng cần được ghi, không suy từ việc có tệp trong kho.

| Ca | Dữ kiện đầu và thao tác | Năng lượng / E1 cuối | Phản hồi cần kiểm tra |
| --- | --- | --- | --- |
| E-T1 | Restart; ở đúng vùng, kích hoạt E1 | 3 / đã tiêu thụ | Bộ đếm cập nhật; E1 không còn khả dụng; âm thành công một lần |
| E-T2 | Sau E-T1, gửi lại yêu cầu kích hoạt E1 | Vẫn 3 / vẫn đã tiêu thụ | Không cộng thêm và không phát âm thành công lại |
| E-T3 | Đặt dữ liệu thử có năng lượng 3, E1 còn; kích hoạt đúng vùng | 3 / vẫn còn | Không báo nhặt thành công, không phát âm thành công |
| E-T4 | Restart; ở ngoài vùng, gửi yêu cầu E1 | 2 / vẫn còn | Không phát phản hồi thành công |
| E-T5 | Sau E-T1, restart rồi kích hoạt E1 đúng vùng | 3 / đã tiêu thụ sau lần mới | Reset trước đó đã trả 2 và phục hồi E1; lần mới chỉ phát một âm thành công |

E-T2 tiếp nối E-T1; E-T5 cũng chỉ kế thừa E-T1 như đã ghi, các ca còn lại tự đặt trạng thái đầu. Nếu chưa có công cụ đặt dữ liệu thử cho E-T3 thì đó là đầu vào cần chuẩn bị, không được bỏ ca hoặc giả vờ đã chạy. Có thể thêm ca tắt âm để đối chiếu thông tin nhìn thấy được. Thẻ tính năng hiện còn mở, có điểm chặn về nhận nội dung LFS và chưa có kiểm thử tích hợp. Thử luật bằng hình tạm chỉ chứng minh phạm vi nguyên mẫu đã được chấp thuận; muốn đóng gói hình/âm chính thức phải đủ tài nguyên đúng phiên bản, build có định danh và bằng chứng đạt các tiêu chí của gói đó.

</details>

## Câu hỏi tự kiểm tra

1. Một commit đã tồn tại trên máy lập trình viên có chứng minh người kiểm thử đang chạy đúng thay đổi đó không? Thiếu những mắt xích nào?
2. Vì sao không có xung đột dòng khi hợp nhất vẫn chưa đủ để kết luận một cảnh game hoạt động đúng?
3. Thẻ đang ở “Chờ kiểm thử” và nhãn “Bị chặn” có nhất thiết mâu thuẫn nhau không? Nhãn cần ghi thêm thông tin gì?
4. Một người kiêm cả thiết kế và kiểm thử cần ghi điều gì để tránh mô tả nhầm rằng đã có góc nhìn rà độc lập?
5. Git LFS giải quyết điều gì cho việc lưu tệp lớn và không tự giải quyết điều gì khi hai người cùng sửa một ảnh?
6. Vì sao đảo một thay đổi nguồn chưa đủ để kết luận người thử đã ngừng dùng bản dựng lỗi?

<details>
<summary>Gợi ý đối chiếu Câu hỏi tự kiểm tra 1–6</summary>

1. Không. Commit cục bộ chưa chắc đã chia sẻ hoặc tích hợp; còn phải nối đúng nguồn, trạng thái sửa cục bộ, cấu hình xuất và tài nguyên tới một build xác định. Cuối cùng cần nhận diện tệp đã chạy và kết quả ca thử trên chính tệp đó.
2. Hai tệp khác nhau có thể chứa các giả định không tương thích, như luật cần ba cột nhưng collider mở sau hai. Hợp nhất văn bản không kiểm tra hợp đồng giữa luật, trạng thái, hình/âm và hành vi trong cảnh; cần thử lát đầu-cuối.
3. Không. Công việc có thể đang chờ kiểm thử nhưng bị chặn vì thiếu build hoặc thiết bị. Ghi nguyên nhân cụ thể, ai có thể tháo gỡ, đầu vào cần nhận và thời điểm cập nhật tiếp giúp nhóm hành động thay vì chỉ nhìn thấy một nhãn mơ hồ.
4. Ghi rõ người và vai trò của mỗi lần xác nhận, điều họ đã tự kiểm tra và phần chưa có người khác rà. Khi nguồn lực cho phép, nhờ góc nhìn khác kiểm tra điểm rủi ro; không đổi nhãn tác giả tự kiểm thành “kiểm thử độc lập”.
5. LFS giữ tham chiếu trong Git và quản lý nội dung tệp lớn ở nơi lưu riêng; người nhận vẫn cần lấy được nội dung đó. Nó không tự hòa trộn hai quyết định mỹ thuật hay hai tệp nhị phân; nhóm cần quy ước sở hữu, bàn giao và cơ chế khóa phù hợp nếu được hỗ trợ.
6. Tệp đã phát cho người thử có vòng đời riêng với nhánh nguồn. Cần xác định build lỗi bị ngừng dùng, cấp build thay thế có dấu vết rõ, kiểm tra ca hồi quy liên quan và xác nhận người thử nhận đúng bản; không suy từ lịch sử nguồn rằng tệp cũ đã tự biến mất.

</details>

## Checklist nghiệm thu gói bàn giao

- [ ] Thẻ mô tả một đầu ra hoặc lát hành vi có thể đạt/không đạt, không chỉ tên công việc mơ hồ.
- [ ] Phạm vi và ngoài phạm vi được ghi; thay đổi luật có người xác nhận và phiên bản hiện hành.
- [ ] Có một người điều phối đến nghiệm thu, với người phối hợp và người rà được nêu đúng vai trò.
- [ ] Đầu vào phụ thuộc có quy cách, trạng thái tạm/chính thức và điều kiện được phép dùng.
- [ ] Tệp khó hợp nhất hoặc cảnh chung có thứ tự nhận và trả quyền chỉnh; thay đổi của người khác được bảo toàn.
- [ ] Người nhận mở được tài nguyên thực cùng tham chiếu/metadata cần thiết, không chỉ thấy con trỏ LFS.
- [ ] Thay đổi nguồn liên kết được với công việc và quyết định; phạm vi rà không gộp phần không liên quan.
- [ ] Hồ sơ build ghi mốc và trạng thái nguồn, engine/cấu hình, nền tảng, build ID cùng dấu vân tay hiện vật.
- [ ] Ca thử đối chiếu trạng thái và phản hồi, gồm lặp hành động, nhánh bị từ chối và restart khi thuộc phạm vi.
- [ ] Kết quả thử ghi đúng build, dữ kiện đầu và người thực hiện; chưa có bằng chứng thì còn mở hoặc chờ kiểm thử.
- [ ] Nếu sửa hoặc hoàn tác, đã bảo toàn việc cục bộ, chỉ rõ build thay thế và các ca cần thử lại.

## Ghi nhớ

Quản lý công việc tốt giúp nhóm biết việc gì cần hoàn thành và còn thiếu bằng chứng nào. Quản lý phiên bản giúp lần được thay đổi, còn hồ sơ build giúp lần được thứ thực sự đã chạy. Phối hợp giữa các vai trò nối ba phần đó bằng hợp đồng rõ, đầu vào đúng quy cách và ca thử đầu-cuối.

Trước một lần bàn giao, hãy tự hỏi: người nhận đã có đủ điều kiện để dùng đầu ra chưa; họ biết mình đang xem phiên bản nào chưa; và một người khác có thể kiểm tra lại kết luận “đã xong” mà không phải đoán không?

## Tài liệu tham khảo

- [Pro Git — Recording Changes to the Repository](https://git-scm.com/book/en/v2/Git-Basics-Recording-Changes-to-the-Repository): phân biệt trạng thái tệp, phần được chọn và commit; dùng để đọc đúng dấu vết trước khi bàn giao.
- [Pro Git — Basic Branching and Merging](https://git-scm.com/book/en/v2/Git-Branching-Basic-Branching-and-Merging): cơ chế nhánh, hợp nhất và xung đột; dùng khi phối hợp nhiều thay đổi nguồn.
- [Git — gitignore](https://git-scm.com/docs/gitignore): phạm vi mẫu bỏ qua và lưu ý đối với tệp đã được theo dõi.
- [Git — git-revert](https://git-scm.com/docs/git-revert): cách ghi thay đổi đảo ngược và các lưu ý với merge; không dùng thay cho việc xác định phạm vi hoàn tác.
- [Godot Engine — Version control systems](https://docs.godotengine.org/en/stable/tutorials/best_practices/version_control_systems.html): đối chiếu quy tắc nguồn, cache và công cụ theo đúng phiên bản Godot đang sử dụng.
- [GitHub Docs — About Git Large File Storage](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-git-large-file-storage): tìm hiểu cơ chế con trỏ và nội dung tệp lớn khi bàn giao tài nguyên.
- [GitHub Docs — Linking a pull request to an issue](https://docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/linking-a-pull-request-to-an-issue): liên kết dấu vết công việc với thay đổi và hiểu điều kiện tự động đóng issue.
