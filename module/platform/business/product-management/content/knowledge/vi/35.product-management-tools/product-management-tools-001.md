# Gắn mã nguồn cho trích đoạn phỏng vấn trong Notion để truy lại bối cảnh từng nhận định

> **Trọng tâm bài học:** Tổ chức câu gốc, hoàn cảnh và nhận định trong Notion sao cho mỗi ý tổng hợp đều truy về đúng bằng chứng. **Nguyên tắc cốt lõi:** Giữ nguyên lời nguồn và tách lớp diễn giải; mã hợp lệ không thay thế việc kiểm tra nguồn có thực sự hỗ trợ kết luận hay không.

## Mục tiêu học tập

Sau khi thực hành, người học có thể:

- Lập bảng bằng chứng có mã, hoàn cảnh, câu gốc và nhận định riêng biệt.
- Mở một nhận định để truy lại đúng trích đoạn, thay vì chỉ thấy một đường dẫn chung đến toàn bộ tài liệu.
- Phân biệt câu được trích nguyên văn, lời diễn giải, giả thuyết và quyết định sản phẩm.
- Giữ được nhu cầu khác biệt, ý kiến trái chiều và giới hạn của mẫu khi tổng hợp.
- Kiểm tra bản tóm tắt của con người hoặc AI bằng từng mã nguồn, đồng thời giới hạn dữ liệu được đưa vào công cụ AI.

Một phép thử đơn giản: đồng nghiệp không tham gia phỏng vấn phải tìm được câu gốc và bối cảnh của một nhận định mà không cần hỏi người viết “ý này lấy ở đâu?”.

## 1. Bối cảnh và phạm vi

Một nhận định như “người chơi muốn thấy kết quả nhận thưởng” chỉ hữu ích khi người đọc biết nó dựa trên lời nói nào, trong hoàn cảnh nào và phần nào do nhóm sản phẩm suy luận. Nếu mất dấu nguồn, một câu tóm tắt dễ biến thành yêu cầu tính năng mà không ai còn kiểm tra được.

Bài học này hướng dẫn tổ chức bằng chứng phỏng vấn trong Notion để đi từ lời người dùng đến nhận định có thể kiểm tra. Đây là một phần của quản lý sản phẩm: xác định đúng vấn đề trước khi kiểm chứng giả thuyết, ưu tiên tính năng hay đưa yêu cầu vào lộ trình. Công cụ giúp lưu và nối thông tin; Product Manager vẫn chịu trách nhiệm về cách diễn giải và quyết định.

Trong bài, **mã nguồn** có nghĩa là mã tham chiếu đến nguồn bằng chứng, chẳng hạn `PV02`. Mã này không phải mã lập trình, mã tài khoản hay danh tính của người tham gia.

## 2. Tách các lớp thông tin trước khi tạo bảng

### Câu gốc

Là lời đã được cung cấp từ nguồn phỏng vấn. Giữ nguyên ý, chủ thể và mức độ khẳng định. Không sửa một câu chưa rõ thành một lời kể chắc chắn hơn.

Nếu cần rút gọn, lưu câu đầy đủ và trích đoạn ngắn thành hai phần riêng. Đánh dấu phần lược bỏ, không ghép các đoạn xa nhau thành một câu liền mạch rồi đặt trong dấu ngoặc kép. Nếu phải che thông tin nhận diện, dùng ký hiệu rõ ràng như `[đã ẩn tên]`; bản để chia sẻ phải được kiểm tra lại trước khi sử dụng.

### Hoàn cảnh

Là điều kiện giúp hiểu câu nói: người tham gia đang làm gì, gặp gián đoạn nào hoặc sử dụng cách tương tác nào. Chỉ ghi điều nguồn đã cho biết. Thông tin chưa có như ngày phỏng vấn, thiết bị hay phiên bản ứng dụng phải ghi “chưa được cung cấp”, không tự bổ sung cho đủ mẫu.

### Nhận định

Là cách người nghiên cứu diễn giải bằng chứng. Viết bằng lời của nhóm và để ngoài dấu ngoặc kép. Một nhận định tốt chỉ ra nhu cầu hoặc khó khăn có căn cứ, đồng thời nói rõ điều chưa biết.

### Giả thuyết và quyết định

Giả thuyết đề xuất một cách giải thích hoặc giải pháp cần kiểm tra. Quyết định xác định nhóm sẽ làm gì, vì sao và ai chịu trách nhiệm. Hai lớp này có thể tham chiếu bằng chứng, nhưng không được trình bày như lời người dùng đã yêu cầu.

Ví dụ về cấu trúc lập luận:

```text
Bằng chứng: câu gốc và hoàn cảnh đã lưu
→ Nhận định: khó khăn có căn cứ từ câu gốc
→ Giả thuyết: một thay đổi có thể giải quyết khó khăn đó
→ Kiểm chứng: quan sát hoặc phép đo cần thực hiện
→ Quyết định: lựa chọn của nhóm sau khi cân nhắc bằng chứng
```

Đường dẫn nguồn giúp kiểm tra bước đầu tiên. Nó không tự chứng minh mọi mũi tên còn lại đều đúng.

## 3. Thiết kế bảng bằng chứng trong Notion

Có thể bắt đầu bằng một cơ sở dữ liệu dạng bảng. Mỗi hàng là một đơn vị bằng chứng có thể đọc độc lập. Với bộ dữ liệu ngắn của bài, mỗi mã PV tương ứng một trích đoạn. Khi một cuộc phỏng vấn có nhiều đoạn, giữ mã cuộc phỏng vấn và thêm mã đoạn riêng, thay vì dùng lại một mã cho nhiều nội dung khác nhau.

Trong Notion, mỗi mục cơ sở dữ liệu là một trang có thể mở để lưu nội dung chi tiết. Vì vậy, dùng database có dạng xem bảng, không chỉ một bảng văn bản đơn giản, khi cần thuộc tính và liên kết từng bản ghi. Xem [Intro to databases](https://www.notion.com/help/intro-to-databases).

### Các trường nên có

| Trường | Nội dung cần lưu | Quy tắc sử dụng |
|---|---|---|
| Mã nguồn | Mã do hồ sơ nghiên cứu cung cấp, ví dụ `PV02` | Giữ nguyên mã gốc; không đổi khi sắp xếp hoặc nhóm lại bảng |
| Mã trích đoạn | Mã phân biệt từng đoạn nếu một nguồn có nhiều đoạn | Ví dụ quy ước nội bộ `PV02-T01`; không thay thế mã nguồn `PV02` |
| Hoàn cảnh | Bối cảnh đã được cung cấp hoặc quan sát | Tách dữ kiện khỏi suy đoán của người ghi |
| Câu gốc | Lời đã ẩn danh được phép sử dụng | Không để AI hoặc người tổng hợp ghi đè |
| Nhận định riêng | Nhu cầu, khó khăn hoặc cách hiểu của nhóm | Không đặt trong dấu ngoặc kép như lời người tham gia |
| Giới hạn / cần kiểm tra | Điều chưa thể kết luận và câu hỏi tiếp theo | Ghi rõ bằng chứng bổ sung cần có |
| Chủ đề | Nhóm nhu cầu tạm thời | Là nhãn phân tích, có thể thay đổi mà không sửa câu gốc |
| Vị trí nguồn | Tham chiếu đến hồ sơ hoặc trang nguồn mà người đọc được phép mở | Trỏ đúng đoạn khi có thể, không chỉ trỏ trang chủ kho nghiên cứu |
| Trạng thái rà soát | Ví dụ: chờ đối chiếu, đã đối chiếu, cần bổ sung | “Đã đối chiếu” chỉ xác nhận việc đọc lại nguồn, không có nghĩa là đã kiểm chứng giải pháp |
| Người rà soát / phiên bản | Người kiểm tra và lần cập nhật nhận định | Để truy lại lý do thay đổi, không thay thế cho mã nguồn |

Bốn trường cốt lõi là **mã, hoàn cảnh, câu gốc, nhận định riêng**. Các trường còn lại hỗ trợ truy vết và quản trị. Với nghiên cứu nhỏ, có thể để nội dung dài trong trang chi tiết của từng hàng để bảng dễ đọc.

Không lấy số thứ tự hàng làm mã nguồn. Khi lọc bảng, thêm dữ liệu hay đổi thứ tự, số hàng có thể không còn chỉ đúng bằng chứng cũ. Cũng không dùng tên thật hoặc địa chỉ liên hệ làm tiêu đề hàng cho tiện tìm kiếm.

### Hai tầng bảng khi số nhận định tăng lên

Nếu một nhận định dựa trên nhiều nguồn, hoặc một nguồn hỗ trợ nhiều nhận định, có thể tách thành:

1. **Bảng bằng chứng:** lưu mã, hoàn cảnh và câu gốc.
2. **Bảng nhận định:** mỗi hàng chứa một ý cụ thể, liên kết đến các hàng bằng chứng tương ứng.

Tạo thuộc tính `Relation` từ bảng nhận định đến bảng bằng chứng; nếu cần truy ngược, bật quan hệ hai chiều bằng `Show on [tên bảng liên quan]`. Quan hệ giữa hai database khác nhau mặc định là một chiều, không tự có cột đối ứng. Cấu hình hai chiều giúp đi từ nhận định về lời gốc và từ lời gốc đến những nhận định đang sử dụng nó. Không cần sao chép lại câu trích vào mọi trang. Tuy nhiên, liên kết đến năm nguồn vẫn chưa đủ nếu nhận định không nói phần nào dựa vào nguồn nào. Xem [Relations & rollups](https://www.notion.com/help/relations-and-rollups).

Một mẫu ghi nhận định có thể dùng trong trang chi tiết:

```text
Nhận định:
Nguồn hỗ trợ:
Bối cảnh áp dụng:
Nguồn cho thấy khác biệt hoặc giới hạn:
Điều chưa biết:
Cách kiểm tra tiếp:
Người rà soát:
```

Đây là mẫu tổ chức nội dung. Bài học không giả định đã tạo bảng hay đường dẫn thật trong một workspace Notion.

## 4. Quy trình gắn mã và kiểm tra đường truy vết

```mermaid
flowchart TD
    A["Tiếp nhận câu đã ẩn danh và mã PV"] --> B["Lưu câu gốc cùng hoàn cảnh được phép"]
    B --> C["Viết một nhận định riêng"]
    C --> D["Gắn mã và liên kết đúng hàng bằng chứng"]
    D --> E{"Nguồn thực sự hỗ trợ ý này?"}
    E -->|Không| F["Sửa hoặc loại nhận định; ghi lý do"]
    F --> C
    E -->|Có| G["Giữ nguồn khác biệt và giới hạn kết luận"]
    G --> H{"Người rà soát được phép mở nguồn?"}
    H -->|Không| I["Đánh dấu chưa rà soát; xử lý quyền trong phạm vi duyệt"]
    I --> H
    H -->|Có| J["Đối chiếu, ghi thay đổi và bàn giao"]
```

### Bước 1: Xác định đơn vị bằng chứng

Chọn đoạn đủ ngắn để phục vụ một nhận định nhưng đủ ngữ cảnh để hiểu đúng. Nếu câu có đại từ hoặc phụ thuộc vào câu hỏi trước đó, cần lưu phần ngữ cảnh được phép sử dụng. Không tự viết thêm câu hỏi phỏng vấn mà hồ sơ không cung cấp.

Giữ nguyên mã PV đã có. Nếu thêm mã đoạn theo quy ước nội bộ, ghi rõ quan hệ với mã nguồn. Không hiểu `PV01` là tài khoản `P01` chỉ vì hai mã trông gần giống nhau.

### Bước 2: Nhập dữ kiện trước, phân tích sau

Điền mã, hoàn cảnh và câu gốc trước. Đối chiếu với nguồn rồi mới điền nhận định. Cách làm này giúp tránh sửa lời người dùng để vừa với một ý tưởng tính năng đang được ưa thích.

Không đưa lời diễn giải vào cùng ô với câu gốc mà không phân biệt. Nếu dùng một ô dài, phải có nhãn riêng và cách trình bày rõ ràng.

### Bước 3: Viết mỗi nhận định thành một ý có thể kiểm tra

Tránh gộp nhiều kết luận trong một câu, chẳng hạn vừa khẳng định người dùng bối rối, vừa kết luận hệ thống cấp thưởng sai và vừa yêu cầu một loại giao diện cụ thể. Một nguồn có thể chỉ hỗ trợ phần đầu.

Dùng các cách viết có phạm vi:

- “Người tham gia trong nguồn này cho biết…”
- “Bằng chứng gợi ý cần kiểm tra…”
- “Chưa đủ cơ sở để kết luận…”

Không biến một đoạn phỏng vấn thành tỷ lệ phổ biến trong toàn bộ tập người chơi. Một bảng nhỏ giúp khám phá vấn đề, không tự tạo ra một ước lượng đại diện cho thị trường.

### Bước 4: Gắn nguồn ở ngay ý được hỗ trợ

Đặt mã sau từng nhận định hoặc trong trường liên kết của nhận định đó. Nếu câu chứa hai ý từ hai nguồn, tách câu hoặc chỉ rõ mã của từng ý. Một danh sách mã ở cuối trang có thể phục vụ tra cứu chung, nhưng không thay thế được liên kết ở cấp nhận định.

Khi làm trong Notion, mở thử liên kết từ nhận định đến hàng bằng chứng và kiểm tra lại quyền xem bằng một người rà soát có quyền phù hợp. Không mở quyền rộng cho hồ sơ phỏng vấn chỉ để mọi đường dẫn đều hoạt động.

Nếu cần trỏ vào đúng đoạn trong một trang dài, dùng menu của khối văn bản rồi chọn `Copy link to block`. Không tự ghép URL từ mã PV; mã là quy ước nghiên cứu, không phải địa chỉ trang. Xem [Links & backlinks](https://www.notion.com/help/create-links-and-backlinks).

### Bước 5: Tìm bằng chứng làm giới hạn kết luận

Đọc cả nguồn phù hợp và nguồn cho thấy nhu cầu khác biệt. Đặt các nhận định liên quan cạnh nhau khi phân nhóm. Một giải pháp phù hợp với người muốn kiểm tra kết quả có thể tạo thêm cản trở cho người muốn tiếp tục tác vụ ngay.

Nguồn chỉ được nhắc một lần vẫn có thể nêu ra rào cản quan trọng. Số lần xuất hiện thấp không đủ để bỏ qua vấn đề khả năng tiếp cận.

### Bước 6: Rà soát và lưu thay đổi

Người rà soát đối chiếu mã, câu gốc, hoàn cảnh và mức độ suy luận. Khi thay đổi nhận định, ghi phiên bản hoặc ngày cập nhật thực tế và lý do sửa. Không sửa ngược câu gốc để nhận định mới có vẻ nhất quán với nguồn.

Nếu sửa một bản nhập sai câu gốc, ghi rõ đó là sửa lỗi sao chép sau khi đối chiếu. Những nhận định đang dựa trên bản sai cũng phải được kiểm tra lại.

## 5. Sản phẩm mẫu: hồ sơ bằng chứng trạng thái nhận Q01

Dữ liệu giả lập sau thuộc hồ sơ `nghien-cuu-va-do-luong-q01`. Hành Trình Sao đang thử cách hiển thị trạng thái sau khi mất phản hồi. Trong mùa M01, mỗi tài khoản đủ điều kiện chỉ nhận Q01 một lần, trị giá **100 vàng**.

Mục tiêu của sản phẩm mẫu này là tổ chức và truy vết bằng chứng phỏng vấn, chưa phải chọn công cụ giao việc, chốt thiết kế hoặc tính chỉ số thử nghiệm.

### Dữ kiện được cung cấp

| Mã | Hoàn cảnh | Câu gốc |
|---|---|---|
| PV01 | Kết nối bị ngắt | “Tôi thấy nút vẫn sáng nên tưởng mình chưa nhận được.” |
| PV02 | Vừa thắng trận | “Tôi muốn xem số vàng đã cộng trước khi thoát màn.” |
| PV03 | Chơi các trận liên tiếp | “Tôi muốn vào trận kế tiếp ngay, đừng bắt tôi đóng thêm một hộp thoại.” |
| PV04 | Mở lại ứng dụng sau khi mất mạng | “Tôi cần chỗ xem lại lần nhận gần nhất.” |
| PV05 | Dùng trình đọc màn hình | “Tôi nghe thấy chữ đang chờ, sau đó chẳng nghe gì nữa.” |

Người rà soát còn giữ riêng bằng chứng `GD01`: trong dữ liệu thử của **P01**, hai yêu cầu cho cùng Q01 trỏ tới **một bút toán cộng 100 vàng**. Không có khóa nối người trả lời phỏng vấn với P01. GD01 không nằm trong đầu vào được phép gửi cho công cụ AI của tình huống.

Chỉ **các câu đã ẩn danh và mã PV** được phép dùng để thử AI. Trước khi soạn đầu vào, phải loại bỏ tên, địa chỉ liên hệ, bản ghi âm và mã tài khoản. Không gửi cả trang Notion hoặc bản xuất toàn bộ bảng chỉ vì trong đó có chứa năm câu được phép dùng.

### Bản tóm tắt cần kiểm tra

> “Cả năm người đều muốn xem hộp thoại bắt buộc. PV02 nói ‘Tôi bị trừ mất vàng’. GD01 xác nhận đã cộng hai lần cho người trả lời PV01. Có thể bỏ thông báo âm thanh.”

Đây là đầu ra giả lập cần đánh giá, không phải kết luận đã được xác nhận.

### Trình tự tạo sản phẩm đầu-cuối

1. Thiết kế bảng Notion theo bốn trường cốt lõi và đưa năm nguồn PV vào bảng. Giữ nguyên từng câu gốc.
2. Thêm nhận định riêng và giới hạn cho từng nguồn. Phân biệt nhu cầu với giải pháp cụ thể.
3. Đặt PV02 và PV03 cạnh nhau khi phân nhóm nhu cầu. Giải thích vì sao không nên để quá trình tổng hợp làm mất khác biệt giữa hai nguồn.
4. Đánh dấu PV05 để tiếp tục kiểm tra khả năng tiếp cận. Không dùng số lần nhắc tới làm lý do loại bỏ nguồn này.
5. Đối chiếu từng câu của bản tóm tắt với nguồn. Gắn một trong các nhãn: có căn cứ, trái nguồn, không có nguồn, hoặc vượt phạm vi bằng chứng.
6. Soạn một bản tóm tắt thay thế có mã nguồn cho từng ý. Tách phần được quan sát khỏi điều cần kiểm chứng tiếp.
7. Soạn đầu vào thử AI chỉ có những dữ liệu được phép. Ghi phần nào phải do người rà soát kiểm tra riêng.

Đầu ra cần bàn giao là bảng bằng chứng, các nhận định có mã hỗ trợ, bản sửa tóm tắt và đầu vào AI tối thiểu. Phần tiếp theo trình bày sản phẩm mẫu để đối chiếu; các bài tự làm độc lập nằm ở mục Bài thực hành.

## 6. Đối chiếu sản phẩm mẫu và phân tích thiết kế

### 6.1. Nhận định tách khỏi câu gốc

Giữ bảng dữ kiện ở mục 5 làm các trường mã, hoàn cảnh và câu gốc. Có thể bổ sung các ô phân tích như sau:

| Mã | Nhận định riêng có căn cứ | Giới hạn / điều cần kiểm tra |
|---|---|---|
| PV01 | Trong hoàn cảnh kết nối bị ngắt, trạng thái nút vẫn có thể khiến người tham gia hiểu rằng chưa nhận được thưởng. | Chưa biết thưởng thực tế đã được cấp hay chưa; câu nói không chứng minh có cấp trùng hoặc mất vàng. Cần kiểm tra cách người dùng hiểu trạng thái sau gián đoạn. |
| PV02 | Người tham gia muốn kiểm tra số vàng đã được cộng trước khi rời màn hiện tại. | Chưa có yêu cầu phải dùng hộp thoại. Cần thử các cách xác nhận đủ rõ trong màn chơi. |
| PV03 | Người tham gia muốn tiếp tục trận kế tiếp mà không phải đóng thêm hộp thoại. | Chưa thể suy ra người tham gia không cần biết kết quả nhận thưởng. Cần kiểm tra cách thông báo không chặn luồng chính. |
| PV04 | Người tham gia cần tra cứu lại lần nhận gần nhất sau khi mở lại ứng dụng vì mất mạng. | Câu gốc chưa quy định vị trí, giao diện hoặc phạm vi lịch sử phải lưu. Cần kiểm tra khả năng tìm lại thông tin. |
| PV05 | Người dùng trình đọc màn hình nghe thấy trạng thái đang chờ nhưng không nhận được phản hồi tiếp theo theo lời kể. | Chưa xác định nguyên nhân kỹ thuật hoặc kết quả cấp thưởng. Cần kiểm thử thực tế chuỗi thông báo trạng thái bằng trình đọc màn hình trên ứng dụng. |

Những nhận định này chủ ý không kết luận hệ thống đã cấp thưởng sai. Chất lượng phản hồi hiển thị và tính đúng đắn của bút toán là hai vấn đề cần bằng chứng khác nhau.

PV02 và PV03 cùng liên quan đến thời điểm tiếp tục chơi, nhưng có nhu cầu khác biệt: một người muốn kiểm tra số vàng, người còn lại phản đối bước đóng hộp thoại bổ sung. Giữ hai nguồn cạnh nhau giúp nhóm tìm phương án đáp ứng cả hai nhu cầu, thay vì bỏ một nguồn để đơn giản hóa câu chuyện.

Với PV05, đánh dấu “cần kiểm tra khả năng tiếp cận” là hành động tiếp theo hợp lý. Chưa được ghi “lỗi đã sửa” hay “không cần thông báo trạng thái”. Phỏng vấn chỉ cung cấp bằng chứng về trải nghiệm được kể lại; kết luận về cách ứng dụng thông báo cần được kiểm thử trực tiếp.

### 6.2. Bảng kiểm tra bản tóm tắt sai

| Nhận định trong bản tóm tắt | Đối chiếu | Cách xử lý |
|---|---|---|
| “Cả năm người đều muốn xem hộp thoại bắt buộc.” | **Trái nguồn** PV03; không có nguồn cho thấy cả năm đều yêu cầu giải pháp này. PV02 chỉ nói muốn xem số vàng đã cộng. | Loại bỏ khẳng định đồng thuận. Tách nhu cầu xác nhận kết quả khỏi lựa chọn hộp thoại. |
| “PV02 nói ‘Tôi bị trừ mất vàng’.” | **Không có nguồn:** không có câu này trong PV02. | Xóa câu trích bịa và khôi phục nguyên văn câu được cung cấp. Không đổi thành lời diễn giải để giữ lại cùng kết luận. |
| “GD01 xác nhận đã cộng hai lần” | **Trái nguồn** GD01: hai yêu cầu trỏ tới một bút toán cộng 100 vàng. | Người rà soát sửa nhận định về bằng chứng riêng này; không đưa GD01 vào lượt thử AI. |
| “cho người trả lời PV01” | **Vượt phạm vi bằng chứng:** không có khóa nối PV01 với P01. | Xóa phép nối danh tính. Giữ riêng nguồn phỏng vấn và dữ liệu thử. |
| “Có thể bỏ thông báo âm thanh.” | **Không có nguồn** cho quyết định này; PV05 còn nêu nhu cầu cần kiểm tra phản hồi trạng thái. | Ghi lại vấn đề khả năng tiếp cận. Không đồng nhất thông báo bằng trình đọc màn hình với mọi loại âm thanh của ứng dụng. |

Gắn đúng mã vẫn có thể đi kèm kết luận sai. Vì vậy, kiểm tra cần hỏi cả “mã này có tồn tại không?” và “nội dung nguồn có thực sự hỗ trợ ý đang viết không?”.

### 6.3. Một bản tóm tắt thay thế

> PV01 cho thấy người tham gia có thể hiểu trạng thái nút vẫn sáng sau khi kết nối bị ngắt là chưa nhận được thưởng. PV02 muốn xem số vàng đã cộng trước khi thoát màn; PV03 muốn tiếp tục chơi mà không phải đóng thêm hộp thoại. PV04 cần xem lại lần nhận gần nhất sau khi mở lại ứng dụng vì mất mạng. PV05 cho biết trình đọc màn hình chỉ thông báo đang chờ rồi không có phản hồi tiếp theo. Các nguồn gợi ý cần kiểm tra cả xác nhận trong luồng chơi, khả năng tra cứu lại sau gián đoạn và thông báo trạng thái có thể tiếp cận. Chưa có căn cứ từ năm câu này để kết luận mọi người muốn hộp thoại bắt buộc hoặc hệ thống đã trừ vàng.

Trong bản lưu trên Notion, mỗi mã nên dẫn đến đúng hàng bằng chứng tương ứng. Câu tổng hợp về các hướng cần kiểm tra nên liên kết tới nhóm nguồn liên quan, và được gắn nhãn là **đề xuất nghiên cứu tiếp**, không phải lời trích của người tham gia.

Đoạn về GD01 được giữ trong phần kiểm tra riêng của người rà soát. Một trường hợp thử có một bút toán không chứng minh mọi trường hợp ngoài thực tế đều đúng; nó cũng không cho phép quy kết trải nghiệm của PV01 là trải nghiệm của P01.

### 6.4. Mẫu đầu vào giới hạn cho AI

Chỉ đưa mã và câu đã ẩn danh vào phần dữ liệu. Không kèm trường tài khoản, đường dẫn hồ sơ riêng, bản ghi âm, GD01 hay những thuộc tính khác của bảng.

```text
Nhiệm vụ: Tóm tắt nhu cầu từ các câu bên dưới.
Mỗi ý phải dẫn mã PV hỗ trợ. Không tự tạo lời trích, không suy ra danh tính,
không coi nhu cầu là yêu cầu về một giao diện cụ thể.
Giữ lại nhu cầu khác biệt và nêu điều chưa đủ bằng chứng.

PV01: “Tôi thấy nút vẫn sáng nên tưởng mình chưa nhận được.”
PV02: “Tôi muốn xem số vàng đã cộng trước khi thoát màn.”
PV03: “Tôi muốn vào trận kế tiếp ngay, đừng bắt tôi đóng thêm một hộp thoại.”
PV04: “Tôi cần chỗ xem lại lần nhận gần nhất.”
PV05: “Tôi nghe thấy chữ đang chờ, sau đó chẳng nghe gì nữa.”
```

Đầu ra của lượt thử chỉ nên dựa trên năm câu này. Không yêu cầu AI đi tìm thêm hồ sơ hoặc mở liên kết để “làm rõ” nếu những dữ liệu đó chưa được phép cung cấp. Người rà soát có thể dùng bảng hoàn cảnh trong phạm vi được phép của mình để phát hiện khi bản tóm tắt bỏ mất bối cảnh.

Bản tóm tắt thay thế ở mục trên là phần đối chiếu do người học hoặc người rà soát viết với hồ sơ bài tập. Không nên gọi đó là đầu ra AI đã được chạy và xác minh nếu chưa thực sự thực hiện lượt thử.

### 6.5. Cấu hình Notion, lý do thiết kế và điều kiện bàn giao

Với ca nhỏ này, cấu hình `Mã nguồn` làm tiêu đề của mỗi trang bản ghi; `Hoàn cảnh`, `Câu gốc`, `Nhận định riêng` và `Giới hạn / cần kiểm tra` là các thuộc tính văn bản. Nội dung mẫu hoàn chỉnh là năm dòng dữ kiện ở mục 5 và năm nhận định tương ứng ở mục 6.1, đối chiếu bằng đúng mã PV, không bằng số thứ tự hiển thị. Các kiểu `Text`, `Select`, `Relation` là tính năng Notion; cách đặt mã và ý nghĩa “đã đối chiếu” là quy ước của nhóm, không phải kết luận do công cụ tự tạo. Xem [Database properties](https://www.notion.com/help/database-properties).

Ở bảng nhận định riêng nếu sử dụng mô hình hai bảng, có thể ghi hai bản ghi theo **quy ước minh họa của nhóm**, không phải nguồn nghiên cứu mới:

| Mã nhận định nội bộ | Nội dung và nguồn hỗ trợ | Giới hạn phải giữ | Liên kết cần cấu hình |
|---|---|---|---|
| ND-XACNHAN | PV02 muốn kiểm tra số vàng đã cộng trước khi thoát màn; PV03 muốn tiếp tục chơi mà không đóng thêm hộp thoại. | Chưa chốt giao diện; khác biệt giữa hai nhu cầu phải còn thấy được. | Relation tới đúng PV02 và PV03; từng vế ghi mã riêng như cột nội dung. |
| ND-TIEPCAN | PV05 kể rằng chỉ nghe thấy trạng thái đang chờ rồi không có phản hồi tiếp theo. | Cần kiểm thử trình đọc màn hình trên ứng dụng; chưa biết nguyên nhân hoặc kết quả cấp thưởng. | Relation tới PV05 và nhãn “cần kiểm tra khả năng tiếp cận”. |

**Ba điểm phân tích thiết kế:**

1. **Giữ câu gốc tách khỏi nhận định:** khi người tổng hợp đổi ý, chỉ sửa lớp phân tích và ghi lý do. Người rà soát còn cơ sở kiểm tra xem có diễn giải quá mức không.
2. **Gắn mã theo từng vế, giữ nguồn khác biệt:** ND-XACNHAN không biến PV02 và PV03 thành hai phiếu đồng ý hộp thoại. Liên kết nhiều nguồn hỗ trợ truy vết, không phải phép bỏ phiếu cho giải pháp.
3. **Tách quyền đọc hồ sơ và dữ liệu thử AI:** bản tóm tắt cho nhóm nghiên cứu có thể dùng hoàn cảnh đã được duyệt; lượt thử AI chỉ nhận mã PV và câu đã ẩn danh. GD01 chỉ phục vụ người rà soát, vì vậy không đặt vào bảng xuất cho AI.

**Nhánh ngoại lệ:** người rà soát mở được trang tổng hợp nhưng bị chặn ở nguồn PV05 thì để trạng thái “chưa đối chiếu nguồn”, ghi rõ lý do thiếu quyền và chuyển cho người quản lý nguồn xử lý trong phạm vi được phép. Không đánh dấu đã rà soát, không chuyển trang sang công khai. Kiểm tra quyền tại `Share`, kể cả quyền kế thừa hoặc quyền rộng hơn từ nhóm; một liên kết đúng không đảm bảo người nhận có quyền xem. Xem [Sharing & permissions](https://www.notion.com/help/sharing-and-permissions).

| Điều kiện ban đầu | Khi rà soát | Kết quả nghiệm thu hồ sơ |
|---|---|---|
| Nhận định dẫn PV02 | Mở đúng hàng và đọc câu gốc | Chỉ giữ nhu cầu xem số vàng; không gán yêu cầu hộp thoại. |
| Nhóm cùng PV02 và PV03 | Đọc ND-XACNHAN | Hai nhu cầu vẫn phân biệt, có mã từng vế và chưa tuyên bố chọn giao diện. |
| Không mở được nguồn vì quyền | Kiểm tra từ trang nhận định | Chưa nghiệm thu đường truy vết; ghi người xử lý quyền, không mở rộng chia sẻ tùy tiện. |
| Chuẩn bị lượt thử AI | Soát toàn bộ đầu vào đã chọn | Chỉ có năm mã PV và năm câu đã ẩn danh; không kèm GD01, hoàn cảnh hay thuộc tính tài khoản. |

Khi bàn giao, người rà soát ghi tên thực tế, thời điểm thực tế và lý do sửa từng nhận định. Hồ sơ bài tập chưa cung cấp những thông tin đó nên không điền tên hoặc ngày giả. Việc hoàn thành mẫu không đồng nghĩa đã thao tác trên Notion thật hay đã thực hiện kiểm thử ứng dụng.

## 7. Duy trì đường truy vết khi chuyển sang quyết định sản phẩm

### Từ bảng bằng chứng sang nhóm nhu cầu

Khi đưa thẻ sang một bảng nhóm ý tưởng, giữ mã nguồn hiển thị trên từng thẻ. Nhãn như “xác nhận kết quả” có thể thay đổi; câu gốc và mã PV phải còn nguyên. Khi hai thẻ được gom cùng nhóm, vẫn phải mở được từng nguồn và thấy sự khác biệt giữa chúng.

Không đổi “PV02 muốn xem số vàng” thành “PV02 yêu cầu hộp thoại”. Đó là bước chuyển từ nhu cầu sang một giải pháp chưa được chứng minh. Nếu nhóm muốn thử hộp thoại, ghi rõ đây là giả thuyết của nhóm và đối chiếu với PV03.

### Từ nhận định sang yêu cầu hoặc giả thuyết

Mỗi đề xuất nên có một phần ngắn:

```text
Vấn đề được quan sát:
Mã bằng chứng liên quan:
Khác biệt hoặc ràng buộc phải giữ:
Giả thuyết giải pháp của nhóm:
Điều cần kiểm chứng trước khi chốt:
Người quyết định và lý do:
```

Trong tình huống Q01, các nguồn có thể gợi ý thử xác nhận trong màn chơi hoặc tìm lại kết quả sau gián đoạn. Chưa đủ căn cứ để chọn một giải pháp chỉ dựa trên số thẻ được gom. Việc cấp thưởng đúng theo quy tắc và khả năng tiếp cận cũng không được loại bỏ vì một đề xuất giao diện có vẻ hấp dẫn hơn.

Bài học này chỉ thiết lập bằng chứng đầu vào và đường truy vết. Chỉ số đo hiệu quả, điều kiện chấp nhận chi tiết và lựa chọn phương án cần được làm rõ trong bước đặc tả và kiểm chứng tương ứng.

### Khi nhận định thay đổi

Nếu sau thử nghiệm nhóm hiểu khác đi, giữ lại câu gốc và cập nhật lớp diễn giải. Nhật ký nên cho biết nhận định cũ là gì, điều gì làm nhóm đổi cách hiểu và những đề xuất nào đang bị ảnh hưởng. Không ghi một cuộc phỏng vấn mới như thể đó là phần tiếp tục của PV cũ nếu chưa có căn cứ về nguồn.

Trong hồ sơ ra quyết định, có thể ghi “đã rà soát bằng chứng” khi đã đối chiếu nguồn. Chỉ ghi “đã kiểm chứng giả thuyết” khi có kết quả kiểm chứng phù hợp. Hai trạng thái này phục vụ hai mục đích khác nhau.

## Lỗi thường gặp và cách sửa

| Lỗi | Vì sao làm hỏng truy vết | Cách sửa |
|---|---|---|
| Chỉ lưu câu tóm tắt, xóa câu gốc | Người sau không phân biệt được dữ kiện và diễn giải | Giữ câu gốc ở bảng bằng chứng; lưu tóm tắt riêng |
| Chỉ dẫn tới trang tổng hợp chung | Người đọc vẫn phải tự tìm đoạn hỗ trợ | Gắn mã và liên kết tới hàng hoặc vị trí trích đoạn phù hợp |
| Gắn nhiều mã vào cuối một đoạn dài | Không biết nguồn nào hỗ trợ ý nào | Chia nhỏ nhận định và gắn mã theo từng ý |
| Gộp nhu cầu với giải pháp được ưa thích | Trông như người dùng yêu cầu thứ nhóm đã chọn | Tách nhu cầu, giả thuyết giải pháp và quyết định |
| Bỏ PV03 vì làm câu chuyện thiếu đồng thuận | Đánh mất điều kiện thiết kế quan trọng | Giữ nguồn khác biệt cùng nhóm nhận định liên quan |
| Bỏ PV05 vì chỉ có một ý kiến | Có thể bỏ sót rào cản khả năng tiếp cận | Giữ nhãn cần kiểm tra và lên bước kiểm thử phù hợp |
| Nối mã gần giống nhau | Có thể gán bằng chứng hoặc danh tính sai người | Chỉ nối dữ liệu khi có khóa và quyền sử dụng hợp lệ; bài này không có khóa đó |
| Đưa toàn bộ bảng vào AI | Có thể vượt phạm vi dữ liệu được phép | Tạo đầu vào tối thiểu chỉ gồm câu đã ẩn danh và mã PV |
| Có mã nguồn nên coi kết luận là đúng | Mã hợp lệ không đảm bảo suy luận hợp lệ | Đọc lại cả câu gốc, hoàn cảnh và giới hạn của nguồn |

## Bài thực hành

Bốn bài dưới đây độc lập, tăng dần từ nhập nguồn đến rà soát bàn giao. Chỉ dùng nhánh hồ sơ nghiên cứu của `nghien-cuu-va-do-luong-q01`; không cần dữ liệu sự kiện, tính ưu tiên hay dữ liệu ra mắt. Các tên trạng thái và mã nhận định do người học thiết kế phải ghi là quy ước nội bộ, không thêm mã PV mới.

### Bài 1. Tạo một hàng có thể truy vết

**Đầu vào:** PV04, hoàn cảnh “Mở lại ứng dụng sau khi mất mạng”, câu gốc “Tôi cần chỗ xem lại lần nhận gần nhất.” Hồ sơ không cho ngày phỏng vấn hay thiết bị.

**Đầu ra:** một hàng mẫu có đủ mã, hoàn cảnh, câu gốc, nhận định riêng; thêm một giới hạn và một câu hỏi kiểm tra tiếp. Chỉ định cách dùng tiêu đề trang và thuộc tính văn bản trong Notion. Không điền ngày hoặc đường dẫn giả để làm hàng trông hoàn chỉnh.

### Bài 2. Xử lý kết luận vượt nguồn

**Đầu vào:** PV01 và PV04 giữ nguyên như bảng mục 5; GD01 do người rà soát giữ riêng, ghi hai yêu cầu của P01 cho cùng Q01 trỏ tới một bút toán cộng 100 vàng. Không có khóa nối PV01 với P01. Bản nháp có ba nhận định:

1. “PV01 đã được cộng vàng hai lần.”
2. “GD01 có hai bút toán cộng 100 vàng.”
3. “PV04 nói ‘Tôi cần xem lại toàn bộ lịch sử từ đầu mùa’.”

**Đầu ra:** bảng ba dòng, mỗi dòng có nhãn kiểm tra, lý do từ nguồn và câu sửa an toàn. Tách việc đối chiếu GD01 của người rà soát khỏi dữ liệu được phép dùng cho AI; không gửi thêm nguồn riêng để nhờ AI giải quyết mâu thuẫn.

### Bài 3. Giữ khác biệt khi tổng hợp

**Đầu vào:** ba câu gốc PV02, PV03 và PV05 cùng hoàn cảnh tương ứng ở mục 5. Một đồng nghiệp đề xuất ghi chung “người chơi đều muốn hộp thoại bắt buộc” và bỏ PV05 vì chỉ được nhắc một lần.

**Đầu ra:** hai nhận định có mã ở từng ý, trong đó một nhận định thể hiện đồng thời nhu cầu khác nhau của PV02 và PV03, nhận định còn lại phản ánh PV05. Thêm một giả thuyết giải pháp được gắn nhãn rõ, một giới hạn của mẫu và một hành động kiểm chứng tiếp cho khả năng tiếp cận. Không biến đề xuất thành quyết định đã được duyệt.

### Bài 4. Thiết kế gói bàn giao tối thiểu và an toàn

**Đầu vào:** hồ sơ có năm nguồn PV và GD01 như mục 5. Giả định trong bài tập: người quản lý nghiên cứu đọc được hồ sơ đầy đủ, nhưng một người rà soát chỉ mở được trang tổng hợp, chưa mở được trang PV05. Có đề nghị đưa toàn bộ bản xuất database sang AI để sửa bản tóm tắt sai ở mục 5. Phạm vi AI vẫn chỉ cho phép mã PV và câu đã ẩn danh.

**Đầu ra:** (a) đầu vào AI hoàn chỉnh với đúng năm mã và năm câu được phép; (b) phần kiểm tra riêng của con người; (c) quy tắc xử lý liên kết thiếu quyền mà không công khai nguồn; (d) một dòng nhật ký sửa lỗi gồm nhận định cũ, nhận định mới, lý do và thông tin người/thời điểm cần ghi khi thực hiện. Phân biệt rõ bản thiết kế bàn giao với thao tác thật chưa được thực hiện.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4</summary>

**Bài 1.** Một hàng đạt yêu cầu:

| Mã | Hoàn cảnh | Câu gốc | Nhận định riêng |
|---|---|---|---|
| PV04 | Mở lại ứng dụng sau khi mất mạng | “Tôi cần chỗ xem lại lần nhận gần nhất.” | Người tham gia cần tra cứu lại lần nhận gần nhất sau gián đoạn kết nối. |

Giới hạn: chưa có yêu cầu phải lưu toàn bộ lịch sử hoặc đặt thông tin ở một màn cụ thể. Câu hỏi tiếp theo: “Khi mở lại ứng dụng sau mất mạng, người thử có tìm được lần nhận gần nhất không?”. Trong database, dùng PV04 làm tiêu đề trang, ba trường còn lại dùng văn bản; phần giới hạn và câu hỏi có thể là thuộc tính văn bản hoặc nội dung chi tiết. Ngày phỏng vấn và thiết bị ghi “chưa được cung cấp” nếu cần theo dõi. Cách này giữ nguyên dữ kiện, phân biệt nhận định với lời gốc và không tạo bằng chứng không tồn tại.

**Bài 2.**

| Nhận định | Nhãn và lý do | Câu sửa an toàn |
|---|---|---|
| 1 | Vượt phạm vi bằng chứng: PV01 chỉ kể việc hiểu trạng thái nút; không có khóa nối với P01. | PV01 cho biết nút vẫn sáng khiến người tham gia tưởng chưa nhận được; chưa biết kết quả cấp thưởng của trường hợp này. |
| 2 | Trái nguồn: GD01 chỉ có một bút toán, không phải hai. | Trong trường hợp thử P01, hai yêu cầu cùng Q01 trỏ tới một bút toán cộng 100 vàng. |
| 3 | Không có nguồn cho lời trích này: PV04 chỉ nói về lần nhận gần nhất. | Khôi phục nguyên văn “Tôi cần chỗ xem lại lần nhận gần nhất.” và tách diễn giải ở trường khác. |

Người rà soát đối chiếu dòng 2 bằng GD01 trong hồ sơ riêng. Không đưa GD01 vào AI và không dùng nó để gán lại danh tính PV01. Một trường hợp thử có bút toán đúng chỉ giới hạn kết luận về trường hợp đó, không chứng minh toàn hệ thống đều đúng.

**Bài 3.** Nhận định thứ nhất: “PV02 muốn xem số vàng đã cộng trước khi thoát màn; PV03 muốn vào trận tiếp theo mà không đóng thêm hộp thoại.” Nhận định thứ hai: “PV05 kể rằng trình đọc màn hình đọc trạng thái đang chờ rồi không có phản hồi tiếp theo.” Mã được đặt tại từng vế để không biến hai nhu cầu đầu thành đồng thuận về một giao diện.

Giả thuyết của nhóm: thử xác nhận ngay trong màn chơi, không thêm bước đóng hộp thoại, đồng thời thử đường tra cứu lại sau gián đoạn. Đây là phương án cần kiểm chứng, không phải yêu cầu nguyên văn từ PV02 hay quyết định đã chốt. Giới hạn: các trích đoạn không cho phép ước lượng tỷ lệ nhu cầu của toàn bộ người chơi. Hành động tiếp: đánh dấu PV05 “cần kiểm tra khả năng tiếp cận” và kiểm thử chuỗi thông báo trạng thái bằng trình đọc màn hình trên bản ứng dụng, bao gồm sau trạng thái chờ. Chỉ ghi kết quả kỹ thuật sau khi thực sự thử; số lần được nhắc không thay thế kiểm tra rào cản sử dụng.

**Bài 4.** Đầu vào AI được soạn để dùng, chưa phải lượt thử đã chạy:

```text
Tóm tắt nhu cầu. Dẫn mã PV cho từng ý, giữ khác biệt giữa các nguồn.
Không tạo lời trích, suy ra danh tính hoặc coi nhu cầu là yêu cầu giao diện.
Nêu điều chưa đủ bằng chứng. Chỉ dùng dữ liệu dưới đây:

PV01: “Tôi thấy nút vẫn sáng nên tưởng mình chưa nhận được.”
PV02: “Tôi muốn xem số vàng đã cộng trước khi thoát màn.”
PV03: “Tôi muốn vào trận kế tiếp ngay, đừng bắt tôi đóng thêm một hộp thoại.”
PV04: “Tôi cần chỗ xem lại lần nhận gần nhất.”
PV05: “Tôi nghe thấy chữ đang chờ, sau đó chẳng nghe gì nữa.”
```

Không đính kèm hoàn cảnh, GD01, mã tài khoản, bản ghi âm, thông tin liên hệ, đường dẫn riêng hoặc bản xuất database. Hướng dẫn tác vụ ở đầu không bổ sung dữ liệu nghiên cứu. Con người kiểm tra riêng GD01, việc không có khóa nối PV với P01, sự nguyên vẹn của câu gốc và sự phù hợp giữa nhận định với hoàn cảnh trong hồ sơ được duyệt. AI không có GD01 nên không được mô tả như đã kiểm chứng dữ kiện đó.

Nếu người rà soát chưa mở được PV05, ghi “chưa đối chiếu nguồn: thiếu quyền”, nhờ người quản lý nguồn xác định quyền phù hợp hoặc cung cấp phần trích đã được duyệt; không tự công khai trang. Sau khi quyền hoặc bản trích được xử lý, kiểm tra lại liên kết và ghi đúng phạm vi đã đối chiếu. Ví dụ một dòng nhật ký:

| Nhận định cũ | Nhận định mới | Lý do sửa | Người / thời điểm |
|---|---|---|---|
| Cả năm người đều muốn hộp thoại bắt buộc. | PV02 cần kiểm tra số vàng; PV03 không muốn đóng thêm hộp thoại. | Kết luận đồng thuận trái PV03 và biến nhu cầu thành giải pháp; khôi phục mã theo từng ý. | Ghi người sửa và thời điểm thực tế khi thực hiện; đề bài chưa cung cấp. |

Giữ dòng cũ dưới nhãn “đã bác bỏ”, không dùng làm kết luận hiện hành. Gói này chỉ là thiết kế hồ sơ: chưa có căn cứ nói đã sửa Notion, đã cấp quyền hoặc đã chạy AI.

</details>

## Câu hỏi tự kiểm tra

1. Mã nguồn PV khác số thứ tự hàng ở điểm nào khi bảng được sắp xếp lại?
2. Một nhận định có đúng mã PV đã đủ đáng tin chưa? Vì sao?
3. Vì sao câu “muốn xem số vàng đã cộng” chưa phải yêu cầu hiện hộp thoại?
4. Nếu dùng hai database, thuộc tính Relation một chiều có tự tạo cột đối ứng để truy ngược không?
5. Có thể bỏ vấn đề trình đọc màn hình chỉ vì mẫu nhỏ và chỉ một người nhắc tới không?
6. Có liên kết tới trang nguồn nhưng người rà soát không mở được thì được ghi “đã đối chiếu” chưa?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án Câu 1–6</summary>

1. Mã PV giữ tham chiếu đến bằng chứng dù đổi vị trí hiển thị. Số hàng chỉ thể hiện vị trí, nên dùng nó làm mã sẽ làm đứt đường truy vết sau khi sắp xếp hoặc thêm dữ liệu.
2. Chưa đủ. Mã đúng có thể đi cùng câu trích bịa hoặc suy luận vượt nguồn; phải đối chiếu câu gốc, hoàn cảnh, phạm vi và từng ý được hỗ trợ.
3. Câu đó nêu nhu cầu kiểm tra kết quả, chưa chọn cách hiển thị. Hộp thoại là giả thuyết của nhóm và còn phải xét nhu cầu không bị chặn luồng chơi từ PV03.
4. Không. Với hai database khác nhau, cần bật quan hệ hai chiều nếu muốn có thuộc tính đối ứng. Dù đã bật, nhóm vẫn phải kiểm tra liên kết có trỏ đúng bằng chứng hỗ trợ ý đang viết hay không.
5. Không. Đây có thể là rào cản tiếp cận quan trọng cần kiểm thử; tần suất trong tập trích đoạn không phải tiêu chuẩn để bỏ nhu cầu hay bằng chứng về mức độ phổ biến toàn thị trường.
6. Chưa. Liên kết tồn tại không chứng minh đã đọc nguồn; phải ghi rõ thiếu quyền, xử lý trong phạm vi được phép và chỉ xác nhận sau khi thực sự đối chiếu được phần cần thiết.

</details>

## Checklist nghiệm thu

Trước khi bàn giao bảng bằng chứng cho người tổng hợp nghiên cứu hoặc Product Manager, kiểm tra:

- [ ] Mỗi hàng có mã ổn định, hoàn cảnh đã biết và câu gốc nguyên vẹn.
- [ ] Nhận định nằm ở phần riêng; giả thuyết không bị trình bày thành lời trích.
- [ ] Người có quyền rà soát mở được nguồn cần thiết; nguồn bị chặn quyền được ghi “chưa đối chiếu”, không mở rộng quyền với dữ liệu riêng không liên quan.
- [ ] Các ý có nhiều nguồn được gắn mã rõ ở cấp nhận định và liên kết đúng từng hàng bằng chứng.
- [ ] PV02 và PV03 vẫn thể hiện khác biệt; PV05 còn trong danh sách kiểm tra khả năng tiếp cận.
- [ ] Không xuất hiện câu “bị trừ mất vàng”, kết luận cộng hai lần hoặc phép nối PV01 với P01 như dữ kiện có thật.
- [ ] GD01 được giữ trong kiểm tra riêng; đầu vào AI chỉ có mã PV và câu đã ẩn danh, không có bản xuất toàn bảng.
- [ ] Những chỗ thiếu dữ kiện được ghi nhận, không được điền bằng suy đoán.
- [ ] Có người chịu trách nhiệm rà soát và lý do cho các thay đổi nhận định; chỉ ghi tên và thời điểm thực tế.
- [ ] Nếu thiết kế hai database để truy ngược, đã bật quan hệ hai chiều và thử mở đúng nguồn từ bản ghi nhận định theo quyền người rà soát.

## Ghi nhớ

Giá trị của một bảng Notion nằm ở khả năng đưa người đọc từ một quyết định về đúng bằng chứng, với đầy đủ giới hạn của bằng chứng đó. Khi đường truy vết rõ, nhóm có thể bất đồng về cách giải quyết nhưng vẫn thống nhất được mình thực sự đã nghe và biết điều gì.

## Tài liệu tham khảo

- [Notion Help: Intro to databases](https://www.notion.com/help/intro-to-databases)  
  Tra cứu cấu trúc mỗi mục database là một trang, cách tạo database và lưu nội dung chi tiết.
- [Notion Help: Database properties](https://www.notion.com/help/database-properties)  
  Tra cứu kiểu thuộc tính văn bản, chọn nhãn và liên kết dùng cho bảng bằng chứng; ý nghĩa mã PV do nhóm tự quy định.
- [Notion Help: Relations & rollups](https://www.notion.com/help/relations-and-rollups)  
  Tra cứu cách tạo Relation, bật quan hệ hai chiều và mở trang liên quan để truy vết nhận định.
- [Notion Help: Links & backlinks](https://www.notion.com/help/create-links-and-backlinks)  
  Tra cứu cách liên kết đến trang hoặc một khối cụ thể bằng `Copy link to block`.
- [Notion Help: Sharing & permissions](https://www.notion.com/help/sharing-and-permissions)  
  Tra cứu quyền truy cập trang, quyền kế thừa và quyền rộng hơn trước khi bàn giao nguồn nghiên cứu.
