# Xử lý thông điệp đến lặp mà không tạo thêm lượt hoặc khoản phí

> **Trọng tâm bài học:** Đối chiếu ba lớp độc lập: lần thẻ đến, ý định đã được xác nhận và kết quả được phép tính. **Nguyên tắc cốt lõi:** Một ý định được chấp nhận chỉ đóng góp một lần vào đúng loại mục và quan hệ của nó; lần lặp vẫn được giữ làm bằng chứng, còn phần chưa rõ phải được trình bày riêng.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt số lần đến, số ý định được chấp nhận, số mục lượt và tổng điểm mô phỏng.
2. Giải thích vì sao trùng hồ sơ, trùng lịch hẹn và lặp ý định trao đổi là các vấn đề khác nhau.
3. Viết bất biến “tính hoặc liên kết một lần” cho từng loại đối tượng nghiệp vụ.
4. Phân loại một tập thẻ thành việc mới, lần lặp đã xác nhận và trường hợp chưa đủ căn cứ.
5. Đối chiếu bảng tổng kết với bằng chứng để phát hiện đếm thừa hoặc liên kết thừa.
6. Nêu giới hạn của quyết định khi không xác định được ý định, đối tượng hoặc phạm vi chấp nhận.


> **Phạm vi bài học:** Phân tích bất biến nghiệp vụ của liên thông dữ liệu: một ý định nghiệp vụ đã được chấp nhận chỉ được tính hoặc liên kết một lần. Toàn bộ ví dụ dùng thẻ lớp học hư cấu, nhãn không mang nội dung và điểm không quy đổi. “Lượt” là mục đếm trong mô hình học tập; “khoản phí” chỉ là tên gọi được mô phỏng bằng điểm, không phải khoản tiền. Không có dữ liệu người bệnh thật, cấu trúc thông điệp, hướng dẫn triển khai hay quyết định chăm sóc, thu tiền, chẩn đoán hoặc điều trị.

**Quy ước chung:** Mọi thẻ trong bài đều là thẻ hư cấu **niêm phong**. Người học chỉ dùng nhãn ngoài và bảng quy ước do giảng viên cung cấp riêng, không mở thẻ, không suy đoán nội dung bên trong và không nối bài tập với dữ liệu hay hoạt động thực tế.

## 1. Vấn đề nghiệp vụ: đến nhiều lần không có nghĩa là phát sinh nhiều việc

Trong trao đổi giữa các bộ phận, cùng một ý định nghiệp vụ có thể được nhìn thấy nhiều lần. Bài học này gọi mỗi lần được nhìn thấy là một **lần đến**. Lần đến là dấu vết của việc trao đổi; nó không tự chứng minh rằng một công việc mới đã phát sinh.

Ví dụ trên bàn thực hành, thẻ **MÂY** được đặt vào khay ba lần. Quy ước đề bài đã xác định cả ba lần đều nói về một mục lượt duy nhất. Nếu bảng tổng kết tăng ba lượt, bảng đã đếm số lần xuất hiện của thẻ thay vì đếm kết quả nghiệp vụ được chấp nhận.

Tương tự, thẻ **SỎI** đại diện cho một mục 7 điểm gắn với mục lượt đó. Thẻ xuất hiện hai lần không làm nghĩa vụ mô phỏng trở thành 14 điểm. Giá trị 7 ở đây là điểm bài tập, không có đơn vị tiền tệ và không dùng để suy ra giá dịch vụ hay quyền lợi bảo hiểm.

Điểm khó không phải là nhận ra hai tờ giấy giống nhau. Điểm khó là trả lời đúng ba câu hỏi:

- Các lần đến có thật sự cùng nói về một ý định nghiệp vụ đã được xác nhận không?
- Kết quả nghiệp vụ nào đã được ghi nhận cho ý định đó?
- Lần đến đang xét có làm thay đổi kết quả được phép đếm hay chỉ bổ sung bằng chứng trao đổi?

**Tính một lần** trong bài có nghĩa là giữ nguyên kết quả đã được chấp nhận khi cùng ý định xuất hiện lại. Nó không có nghĩa là xóa mọi lần đến, bỏ qua mọi khác biệt hoặc từ chối mọi việc mới của cùng một hồ sơ.

## 2. Giữ riêng những đối tượng dễ bị đánh đồng

Trong mô hình vận hành cơ sở y tế, những đối tượng sau có quan hệ với nhau nhưng không thay thế nhau:

| Đối tượng | Ý nghĩa trong mô hình lớp học | Không được suy ra chỉ từ việc thẻ xuất hiện lại |
|---|---|---|
| Hồ sơ người bệnh | Bìa hồ sơ giả lập để phân biệt một chủ thể trong tình huống | Tự gộp hai bìa hoặc tạo một bìa mới |
| Lịch hẹn | Mục dự kiến dành cho một hoạt động | Một mục lượt đã thực sự được ghi nhận |
| Lượt khám | Mục lượt độc lập được đề bài xác nhận | Mỗi lần trao đổi là thêm một lượt |
| Chỉ định dịch vụ | Mục công việc riêng được đề bài cho trước | Mỗi lần thấy lại là thêm một công việc |
| Kết quả | Mục đầu ra liên quan đến một công việc, có thể có các bản được phân biệt | Bản điều chỉnh là một mục kết quả không liên quan đến bản trước |
| Mục điểm mô phỏng khoản phí | Mục điểm phục vụ đối chiếu trong bài tập | Thêm điểm chỉ vì một thẻ được chuyển lại |

Một hồ sơ có thể có nhiều lịch hẹn hoặc nhiều lượt hợp lệ. Một lượt có thể liên quan đến nhiều công việc độc lập. Một kết quả có thể có bản điều chỉnh. Vì thế, quy tắc “cùng hồ sơ thì chỉ đếm một lần” là sai phạm vi.

Ngược lại, hai lần đến được gắn với hai nhãn trao đổi khác nhau vẫn có thể cùng chỉ một ý định. Nhãn khác nhau không tự chứng minh rằng được phép tạo hai lượt hoặc hai mục điểm.

Khi phân tích, cần tách hai câu:

- **Đang nhận diện điều gì?** Một lần đến hay một ý định nghiệp vụ?
- **Đang bảo vệ điều gì?** Số lượt, quan hệ giữa các mục hay điểm mô phỏng?

Nếu câu trả lời không nhất quán, cùng một quy tắc có thể bảo vệ đúng ở bảng này nhưng gây đếm thừa ở bảng khác.

## 3. Ba lớp cần đối chiếu độc lập

### 3.1. Lớp bằng chứng lần đến

Lớp này trả lời: đề bài đã ghi nhận bao nhiêu lần thẻ xuất hiện và mỗi lần được phân loại ra sao?

Nó giữ lịch sử quan sát. Một lần lặp đã xác nhận vẫn là một lần đến có ý nghĩa đối chiếu. Không nên làm biến mất bằng chứng chỉ để tổng số trông gọn hơn.

### 3.2. Lớp quyết định nghiệp vụ

Lớp này trả lời: các lần đến thuộc ý định nào, ý định đó đã được chấp nhận hay còn chưa rõ?

Việc kết luận hai lần đến là cùng một ý định phải dựa trên căn cứ do tình huống cho trước hoặc quyết định đã được người có quyền xác nhận. Trong lớp học, giảng viên cung cấp căn cứ đó. Người học không suy đoán từ độ giống nhau của nhãn thẻ.

### 3.3. Lớp kết quả được tính

Lớp này trả lời: những mục nào thực sự được phép đưa vào tổng lượt, tổng điểm và các quan hệ đã chấp nhận?

Các tổng này không được lấy trực tiếp từ số lần đến. Một lần đến chưa rõ cũng không được âm thầm chuyển thành một mục mới chỉ để hoàn tất bảng.

Ba lớp có thể có số lượng khác nhau mà vẫn đúng. Chẳng hạn, tám lần đến có thể chỉ chứng minh bốn ý định đã chấp nhận, trong đó hai ý định tạo hai mục lượt và hai ý định tạo hai mục điểm.

### 3.4. Sơ đồ quan hệ của một bảng đối chiếu

Sơ đồ chỉ mô tả quan hệ giữa các phần của bài làm với dữ kiện đã được giảng viên khóa sẵn. Mũi tên biểu thị căn cứ hoặc đóng góp trong bảng học tập, không phải các bước tiếp nhận hay vận hành thông điệp thật.

```mermaid
flowchart LR
    A["Bằng chứng các lần thẻ đến"] -->|Có căn cứ từ đề bài| B["Ý định được xác nhận"]
    A -->|Chưa đủ căn cứ| C["Danh sách chưa rõ"]
    B -->|Có quyết định| D["Kết quả đã chấp nhận"]
    B -->|Quy chiếu về cùng kết quả| E["Các lần lặp được giải trình"]
    E --> D
    D --> F["Mục lượt độc lập"]
    D --> G["Mục điểm không quy đổi"]
    F --> H["Quan hệ điểm và lượt đã chấp nhận"]
    G --> H
    F --> I["Bảng tổng có căn cứ"]
    G --> I
    H -->|Không nhân đôi đóng góp| I
    C -->|Công bố riêng phần còn chờ| I
```

Một bảng tổng đầy đủ thể hiện cả kết quả đã chấp nhận lẫn phần chưa rõ, nhưng không cộng phần chưa rõ vào tổng đã chấp nhận. Khi kiểm tra liên kết, chỉ dùng đúng những quan hệ được đề bài cho phép, không tự tạo quan hệ để làm tổng khớp.

## 4. Bất biến “tính hoặc liên kết một lần”

**Bất biến** là điều phải luôn đúng trong mọi kết quả hợp lệ của tình huống, bất kể cùng một thẻ xuất hiện bao nhiêu lần.

### 4.1. Bất biến về mục lượt

Với một ý định tạo mục lượt đã được chấp nhận, số mục lượt được tính cho chính ý định đó là một. Lần đến lặp đã xác nhận không được làm số này tăng lên.

Giới hạn “cho chính ý định đó” rất quan trọng. Một ý định khác đã được xác nhận có thể tạo một mục lượt khác, kể cả khi cả hai cùng thuộc một bìa hồ sơ giả lập.

### 4.2. Bất biến về mục điểm

Một ý định ghi nhận điểm đã được chấp nhận đóng góp đúng phần điểm đã được đề bài xác định. Sự xuất hiện lại của cùng ý định không tạo thêm đóng góp.

Nếu mục SỎI được chấp nhận ở mức 7 điểm thì tổng đóng góp của SỎI là 7 điểm, không phụ thuộc số lần thẻ SỎI xuất hiện. Bất biến này chỉ phục vụ kiểm tra đếm trong lớp học, không mô tả cách lập hóa đơn, thanh toán hay điều chỉnh viện phí thật.

### 4.3. Bất biến về liên kết

Một quan hệ đã được chấp nhận giữa cùng hai mục, với cùng ý nghĩa nghiệp vụ, chỉ tồn tại một lần trong bảng đối chiếu.

Đếm mục đúng nhưng lặp quan hệ vẫn có thể làm báo cáo sai. Ví dụ chỉ có một mục 7 điểm, nhưng mục đó bị đưa vào bảng tổng hợp qua hai quan hệ giống nhau. Bảng cuối có thể hiển thị 14 điểm dù bảng mục điểm ban đầu không có hai dòng độc lập.

Vì vậy phải kiểm tra cả:

- Có thêm mục không được phép hay không.
- Có thêm quan hệ trùng khiến cùng một mục được tính nhiều lần hay không.
- Tổng hợp có dựa trên các mục và quan hệ đã chấp nhận hay không.

### 4.4. Bất biến về kết quả đã chấp nhận

Lần đến được xác nhận là lặp phải quy chiếu về cùng kết quả đã chấp nhận, không tạo một kết quả cạnh tranh với kết quả trước.

Nếu hồ sơ quyết định còn chưa rõ, không được tuyên bố “đã xử lý giống lần trước” trong khi chưa xác định được lần trước nói về mục nào. Đây là vấn đề thiếu căn cứ, không phải bằng chứng rằng lần đến chắc chắn là mới hoặc chắc chắn là lặp.

### 4.5. Bất biến về lịch sử

Bằng chứng cho một lần lặp phải giải thích được nó đã được gắn với quyết định nào. Không xóa quyết định cũ để làm cho một lần đến trông như chưa từng được thấy.

Bảng tổng kết cần cho người rà soát lần theo được từ một mục được tính về quyết định chấp nhận và những lần đến liên quan, nhưng không vì thế mà sao chép thông tin nhạy cảm vào mọi bảng.

## 5. Các trường hợp cần phân biệt trước khi kết luận

| Trường hợp trong bài tập | Kết luận được phép | Điều không được tự suy diễn |
|---|---|---|
| Cùng ý định đã được giảng viên xác nhận, kết quả trước đã rõ | Lần lặp quy về kết quả đã chấp nhận; không cộng thêm mục hoặc điểm | Thẻ đến lại phải có một mục mới cho đủ số lần |
| Hai thẻ thuộc hai ý định độc lập đã được xác nhận | Hai kết quả riêng có thể cùng hợp lệ | Cùng bìa hồ sơ thì phải loại bớt một thẻ |
| Nhãn nhìn giống nhau nhưng không có căn cứ về ý định | Chưa đủ căn cứ để phân loại | Nhìn giống đồng nghĩa với lặp |
| Nhãn khác nhau nhưng căn cứ xác nhận cùng một ý định | Vẫn áp dụng tính một lần | Nhãn khác đồng nghĩa với nghiệp vụ mới |
| Cùng ý định nhưng bằng chứng về nội dung quyết định không thống nhất | Cần người có quyền đối chiếu | Tự chọn một trong hai kết quả theo thứ tự nhìn thấy |
| Có nhiều lần đến trong khi chưa có quyết định được xác nhận | Một nhóm lần đến còn chờ kết luận trong bài tập | Mỗi người xét được quyền tạo một kết quả độc lập |
| Có yêu cầu thay đổi đã được xác nhận là ý định mới | Phân tích quan hệ với kết quả trước như một thay đổi riêng | Dùng nhãn “lặp” để bỏ mất thay đổi |

“Cần đối chiếu” trong bài này chỉ là trạng thái của thẻ học tập. Nó không nói rằng phải dừng cung cấp dịch vụ, ngăn chăm sóc hoặc trì hoãn công việc thực tế.

## 6. Phạm vi chấp nhận phải rõ hơn phạm vi trao đổi

Một lần trao đổi có thể được nhắc đến trong nhiều bảng. Việc “đã nhìn thấy thẻ” không đồng nghĩa với tất cả kết quả liên quan đều đã được chấp nhận.

Ví dụ, mục lượt có thể đã rõ nhưng quan hệ với mục điểm còn chưa được giảng viên xác nhận. Khi đó, bảng bài tập cần thể hiện riêng sự chắc chắn của từng phần. Không được lấy sự tồn tại của mục lượt làm bằng chứng rằng mục điểm cũng đã đúng.

Ngược lại, nếu một kết quả đã được chấp nhận, việc người xem chưa nhìn thấy bằng chứng ở bảng khác không làm kết quả đó tự mất hiệu lực. Cần đối chiếu trạng thái đã có thay vì tạo một kết quả thay thế chỉ vì thiếu sự quan sát.

Các câu hỏi phân tích nên đặt ra là:

- Ý định nào đang được đánh giá, thuộc loại đối tượng nào?
- Ai có quyền xác nhận việc hai lần đến thuộc cùng một ý định trong tình huống?
- Kết quả được chấp nhận là một mục lượt, một mục điểm hay một quan hệ?
- Bằng chứng nào cho thấy kết quả đó đã tồn tại?
- Phần nào còn chưa rõ và đang nằm ngoài tổng được chấp nhận?
- Một thay đổi có được phân biệt với lần xuất hiện lại của ý định cũ hay không?

Đây là câu hỏi về trách nhiệm và ý nghĩa nghiệp vụ. Bài không quy định cấu trúc dữ liệu trao đổi, giao thức hoặc cách xây dựng bộ phận tiếp nhận thông điệp.

## 7. Sản phẩm mẫu: bảng thẻ của lớp Hư Cấu

### 7.1. Dữ kiện cố định

Lớp Hư Cấu dùng một bìa hồ sơ trống mang nhãn **BÌA-X**. Bìa không chứa tên, tuổi, thông tin y tế hay bất kỳ thông tin cá nhân nào. Nhãn chỉ dùng để cho thấy cùng một chủ thể giả lập có thể có nhiều mục lượt độc lập.

Giảng viên đã xác nhận trước các ý nghĩa sau. Các nhãn thẻ là nhãn mờ, không chứa hay mã hóa thông tin:

| Thẻ | Quy ước riêng của tình huống | Kết quả được phép tính |
|---|---|---|
| MÂY | Một ý định độc lập, thuộc BÌA-X | Một mục lượt |
| SỎI | Một ý định điểm, gắn với mục lượt của MÂY | Một mục 7 điểm |
| LÁ | Một ý định độc lập khác, cũng thuộc BÌA-X | Một mục lượt khác |
| GỖ | Một ý định điểm khác, gắn với mục lượt của LÁ | Một mục 5 điểm |
| MỰC | Chưa đủ căn cứ xác định ý định | Chưa có kết quả được chấp nhận |

Bảng này là dữ kiện giảng viên cung cấp để chấm bài, không phải cấu trúc hay nội dung của thông điệp trong một hệ thống thật.

Tập quan sát có tám lần đến:

| Dòng quan sát | Thẻ được nhìn thấy | Phân loại theo dữ kiện đã cho | Đóng góp mới vào bảng đã chấp nhận |
|---|---|---|---|
| 1 | MÂY | Lần đầu của ý định đã xác nhận | Một mục lượt |
| 2 | MÂY | Lặp ý định của MÂY | Không thêm |
| 3 | SỎI | Lần đầu của ý định điểm đã xác nhận | Một mục 7 điểm, một quan hệ với MÂY |
| 4 | SỎI | Lặp ý định của SỎI | Không thêm mục, điểm hoặc quan hệ |
| 5 | MÂY | Lặp ý định của MÂY | Không thêm |
| 6 | LÁ | Ý định độc lập khác đã xác nhận | Một mục lượt khác |
| 7 | GỖ | Lần đầu của ý định điểm khác đã xác nhận | Một mục 5 điểm, một quan hệ với LÁ |
| 8 | MỰC | Chưa đủ căn cứ | Chưa đưa vào tổng đã chấp nhận |

### 7.2. Bảng kết quả đúng

Kết quả của tình huống là:

- **8 lần đến** được giữ làm bằng chứng quan sát.
- **4 ý định được chấp nhận**: MÂY, SỎI, LÁ, GỖ.
- **3 lần lặp đã xác nhận**: hai lần đến thêm của MÂY và một lần đến thêm của SỎI.
- **1 lần đến chưa rõ**: MỰC.
- **2 mục lượt**: một từ MÂY, một từ LÁ.
- **2 mục điểm**, đóng góp tổng cộng **12 điểm không quy đổi**.
- **2 quan hệ điểm–lượt đã chấp nhận**: SỎI với MÂY, GỖ với LÁ.

Phép đối chiếu số lần đến là **8 = 4 + 3 + 1**. Đây là phép phân loại các lần đến của riêng tập dữ kiện này, không phải công thức dùng chung khi một ý định có cấu trúc khác.

Phép đối chiếu điểm là **12 = 7 + 5**. Không nhân điểm với số lần xuất hiện và không cộng thêm qua một quan hệ bị lặp.

MỰC không được tính là việc mới nhưng cũng không bị kết luận là thẻ thừa. Bảng kết quả phải nói rõ vẫn còn một trường hợp chưa xác định, thay vì che nó bằng một tổng trông có vẻ hoàn tất.

### 7.3. Vì sao các kết quả khác là sai?

**Bảng có 4 mục lượt:** người làm bài đã đếm ba lần MÂY và một lần LÁ. Sai vì đã lấy số lần đến làm số kết quả.

**Bảng có 19 điểm:** người làm bài đã cộng SỎI hai lần, rồi cộng GỖ một lần: 7 + 7 + 5. Sai vì ý định SỎI chỉ được đóng góp một lần.

**Bảng chỉ có 1 mục lượt:** người làm bài loại LÁ vì cùng BÌA-X với MÂY. Sai vì đã dùng danh tính chủ thể thay cho danh tính ý định.

**Bảng có 2 mục lượt và 12 điểm nhưng không có dòng chờ:** tổng được chấp nhận có thể đúng, nhưng báo cáo chưa đầy đủ vì đã làm mất tình trạng chưa rõ của MỰC.

**Bảng có 2 mục điểm nhưng tổng là 19 điểm:** cần kiểm tra quan hệ được dùng trong bảng tổng hợp. Có thể SỎI bị tính qua hai quan hệ tương đương dù chỉ tồn tại một mục SỎI.

### 7.4. Gói bàn giao và lý do thiết kế

Sản phẩm đầu ra hoàn chỉnh của người học gồm bảng tám dòng quan sát ở trên, bảng kết quả đúng, danh sách quan hệ và phần còn chờ dưới đây. Đây là phiếu đối chiếu của lớp học, không phải mẫu thông điệp hay bản ghi sử dụng trong cơ sở y tế.

| Thành phần bàn giao | Nội dung được chấp nhận | Bằng chứng đối chiếu |
|---|---|---|
| Danh sách mục lượt | MÂY; LÁ | Hai ý định độc lập được giảng viên xác nhận, dù cùng BÌA-X |
| Danh sách mục điểm | SỎI: 7 điểm; GỖ: 5 điểm | Mỗi ý định điểm chỉ có một đóng góp, tổng 12 |
| Danh sách quan hệ | SỎI với MÂY; GỖ với LÁ | Hai quan hệ đã xác nhận; không thêm quan hệ từ lần lặp |
| Giải trình các lần lặp | Dòng 2 và 5 quy về MÂY; dòng 4 quy về SỎI | Ba lần lặp vẫn hiện diện trong tám dòng quan sát |
| Phần còn chờ | Dòng 8: MỰC chưa được xác định ý định | Không đưa vào tổng, không kết luận thẻ thừa, chỉ giảng viên xác nhận bổ sung |
| Kết luận giới hạn | 2 mục lượt, 2 mục điểm, 12 điểm, 2 quan hệ; còn 1 lần đến chưa rõ | Không tuyên bố toàn bộ tình huống đã được phân loại xong |

**Bốn điểm phân tích thiết kế:**

1. **Tách bằng chứng khỏi đóng góp:** Tám lần quan sát được giữ nguyên để giải thích được ba lần không sinh thêm kết quả. Nếu chỉ giữ bốn ý định, người xem không biết các lần còn lại đã được phân loại ra sao.
2. **Giữ đúng đơn vị ý định:** MÂY và LÁ không bị gộp theo BÌA-X vì đề đã xác nhận hai việc độc lập. Thiết kế này chống đếm thiếu, không chỉ chống đếm thừa.
3. **Kiểm tra mục và quan hệ riêng:** SỎI không được cộng lại qua quan hệ tương đương thứ hai; có một mục điểm không tự bảo đảm tổng hợp đúng.
4. **Công bố mức chắc chắn:** MỰC có dòng chờ riêng để tổng 12 điểm không bị hiểu nhầm là mọi thẻ đã có kết luận. Không tự chia 12 điểm cho các bên vì đề không cung cấp dữ kiện phân chia.

**Tiêu chí nghiệm thu dạng Cho trước – Khi – Thì:**

| Cho trước | Khi đối chiếu bài làm | Thì kết quả phải thể hiện |
|---|---|---|
| Tám dòng quan sát và quy ước cố định | Xét ba lần lặp đã xác nhận | Vẫn đủ tám dòng bằng chứng; chỉ có 2 mục lượt và 12 điểm |
| Hai ý định MÂY, LÁ độc lập nhưng cùng BÌA-X | Xét danh sách mục lượt | Giữ cả hai mục; không gộp bìa, không loại một mục |
| Hai mục điểm và hai quan hệ đã cho | Xét tổng điểm | Chỉ 7 + 5 = 12; quan hệ không tạo đóng góp mới |
| MỰC chưa rõ ý định | Xét kết luận cuối | Công bố 1 dòng chờ, không thêm mục, không mặc định loại bỏ |

**Nhánh ngoại lệ của chính tình huống:** Với MỰC, đầu ra dừng ở kết luận “chưa đủ căn cứ” cho riêng thẻ đó; các kết quả MÂY, SỎI, LÁ, GỖ vẫn được giữ vì đã có căn cứ độc lập. Phiếu gửi giảng viên chỉ nêu dòng quan sát còn chờ và thiếu xác nhận ý định, không yêu cầu mở thẻ hay bổ sung thông tin cá nhân. Khi chưa có dữ kiện mới, đáp án không tự chọn việc mới, lần lặp hoặc thay đổi.

## 8. Thay đổi hợp lệ không phải lần lặp

Trong phạm vi vận hành được mô phỏng, một thay đổi có thể liên quan đến điều đã được ghi nhận trước đó. Chẳng hạn, đề bài có thể cho biết một mục công việc đã được hủy hoặc một mục kết quả có bản điều chỉnh.

Không được mặc định mọi thông tin nói đến cùng một mục đều là lặp. Cần phân biệt:

- **Xuất hiện lại của cùng ý định:** không làm tăng số mục hay số điểm đã chấp nhận.
- **Một ý định thay đổi độc lập đã được xác nhận:** phải được nhận diện như thay đổi, có liên hệ với quyết định trước.
- **Một phiên bản kết quả khác:** phải phân biệt bản cũ và bản mới, không làm mất dấu vết liên hệ.
- **Trường hợp chưa rõ:** chưa có đủ căn cứ để chọn một trong các loại trên.

Bài này không chỉ cách hủy dịch vụ, hoàn tiền hay điều chỉnh kết quả thật. Mục đích là tránh hai lỗi phân tích đối xứng: đếm lại việc cũ và bỏ mất thay đổi mới.

Tương tự, xử lý lần đến lặp không phải là quy trình gộp hồ sơ người bệnh trùng. Gộp hồ sơ liên quan đến việc xác định hai hồ sơ có cùng một chủ thể hay không, đòi hỏi phạm vi quyết định và dấu vết riêng. Không được âm thầm coi hai bìa là một chỉ để làm cho số lượt khớp.

## 9. Quyền xác nhận và bằng chứng tối thiểu

Trong lớp học, người làm bài được quyền phân loại theo dữ kiện đã cung cấp; giảng viên là người xác nhận khi căn cứ thiếu hoặc mâu thuẫn. Có thể phân vai như sau:

| Vai trò hư cấu | Trách nhiệm trong bài tập | Giới hạn |
|---|---|---|
| Người ghi nhận | Ghi số lần đến và nhãn thẻ được quan sát | Không tự quyết ý định khi đề chưa cho |
| Người đối chiếu | Kiểm tra các bất biến và liên hệ với kết quả đã chấp nhận | Không tự hợp nhất bìa hoặc tự thay điểm |
| Giảng viên | Xác nhận ý nghĩa và phạm vi quyết định của thẻ chưa rõ | Không biến ví dụ thành quyết định nghiệp vụ thật |
| Người xem tổng kết | Xem tổng được chấp nhận và phần còn chờ | Không cần biết thông tin cá nhân vì tình huống không có dữ liệu đó |

Một giải trình đủ dùng cần làm rõ: loại ý định, kết quả được chấp nhận, căn cứ gắn lần lặp với kết quả đó, và phần nào còn chưa xác định. Không cần sao chép nội dung cá nhân hay nội dung y tế để chứng minh phép đếm.

Nếu mô hình lớp học chia điểm thành nhiều phần trách nhiệm giả lập, sự xuất hiện lại của một thẻ không được tự nhân đôi bất kỳ phần nào. Tuy nhiên, tình huống hiện tại không cho dữ kiện phân chia nên người học không được tự gán điểm cho người bệnh, bên bảo hiểm hay một bên thứ ba. Đây là giới hạn dữ kiện, không phải kết luận về trách nhiệm thanh toán thật.

## 10. Tiêu chí chấp nhận ở mức nghiệp vụ

Có thể dùng các tiêu chí sau để đánh giá bảng kết quả của lớp Hư Cấu:

1. Khi một ý định đã được xác nhận xuất hiện lại, số mục lượt, mục điểm và quan hệ thuộc ý định đó không tăng.
2. Các lần xuất hiện thêm vẫn được thể hiện trong bằng chứng quan sát và có căn cứ quy chiếu về kết quả đã chấp nhận.
3. Một ý định độc lập khác được xác nhận không bị loại chỉ vì cùng bìa hồ sơ.
4. Nhãn giống nhau hoặc khác nhau không tự thay thế căn cứ xác nhận ý định.
5. Một trường hợp chưa rõ được tách khỏi tổng đã chấp nhận và được trình bày như phần còn chờ kết luận.
6. Một thay đổi đã được xác nhận không bị bỏ qua bằng cách gắn nhãn “lặp”.
7. Tổng điểm được tính từ các đóng góp đã chấp nhận, không từ số lần thẻ đến và không qua quan hệ bị nhân đôi.
8. Quyết định cuối có thể giải thích được mà không bổ sung thông tin cá nhân, chi tiết chăm sóc hoặc dữ liệu giao tiếp thực tế.

Đây là tiêu chí cho kết quả học tập, không phải hướng dẫn chạy thử hay vận hành một hệ thống liên thông thật.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả trong bài tập | Cách sửa cụ thể |
|---|---|---|
| Chỉ đánh dấu “đã thấy” cho toàn bộ tình huống | Không xác định kết quả và phạm vi chấp nhận; mục lượt đã rõ có thể che mất mục điểm chưa rõ | Ghi riêng từng kết quả và căn cứ của nó. Sai: có mục lượt nên toàn bộ đã xong → Đúng: mục lượt có căn cứ, mục điểm còn chờ nếu chưa được xác nhận |
| Nhãn mới luôn được coi là việc mới | Đồng nhất hình thức nhãn với ý định; hai nhãn cùng ý định có thể tạo hai đóng góp | Dùng quy ước giảng viên, không dùng khác biệt nhãn làm căn cứ. Khi đề xác nhận hai nhãn cùng ý định, quy về cùng kết quả đã chấp nhận |
| Không chắc thì đếm thêm rồi sửa sau | Biến thiếu thông tin thành kết quả chắc chắn; bảng khác có thể dựa vào một tổng sai | Đưa MỰC vào phần chưa rõ, giữ nguyên tổng 12 điểm đã có căn cứ; không thêm đóng góp suy đoán |
| Xóa lần lặp để bảng trông gọn | Mất bằng chứng giải trình; xóa lần đến cũng không sửa được quan hệ trùng | Giữ đủ tám dòng quan sát và ghi ba lần lặp quy về đâu, đồng thời đối chiếu mục, quan hệ và tổng hợp |
| Mọi thứ cùng bìa hồ sơ đều bị coi là trùng | Dùng chủ thể thay cho ý định; loại nhầm việc độc lập gây đếm thiếu | Giữ MÂY và LÁ thành hai mục lượt theo đề; không âm thầm coi hai bìa là một hoặc loại LÁ vì cùng BÌA-X |
| Đếm đúng số mục điểm nhưng chỉ kiểm tra bảng mục | Bỏ qua quan hệ trùng; một mục SỎI có thể bị cộng qua hai quan hệ tương đương | Đối chiếu danh sách quan hệ được chấp nhận và đóng góp của từng ý định. Sai: SỎI góp 14 điểm qua hai quan hệ → Đúng: SỎI chỉ góp 7 điểm trong tổng 12 |

## Bài thực hành

Không cộng dữ kiện các bài dưới đây vào lớp Hư Cấu ở mục Sản phẩm mẫu. Mỗi bài là một tập độc lập; điểm đều không quy đổi.

### Bài 1 (A) — Tách lần đến khỏi kết quả

Giảng viên cho biết thẻ **CÁT** đại diện cho một ý định tạo mục lượt. Thẻ xuất hiện bốn lần. Thẻ **NẮNG** đại diện cho một ý định ghi nhận 6 điểm, gắn với mục lượt của CÁT, và xuất hiện ba lần. Mọi lần xuất hiện cùng nhãn trong bài này đều đã được xác nhận là cùng ý định. Không có thẻ khác.

Hãy nêu số lần đến, số ý định được chấp nhận, số lần lặp, số mục lượt, số mục điểm và tổng điểm. Giải thích vì sao số mục không bằng số lần đến.

### Bài 2 (B) — Cùng bìa nhưng khác việc

Hai thẻ **ĐÁ** và **BỤI** cùng liên quan đến bìa trống **BÌA-Y**. Giảng viên xác nhận đây là hai ý định tạo mục lượt độc lập. Mỗi thẻ xuất hiện một lần. Người học thứ nhất kết luận chỉ nên có một lượt để tránh trùng hồ sơ.

Hãy chỉ ra đơn vị phân biệt đang bị dùng sai và nêu kết quả được phép tính. Bài không có căn cứ nào để gộp hoặc thay đổi bìa hồ sơ.

### Bài 3 (C) — Tổng đúng có đủ không?

Thẻ **GIẤY** được xác nhận là một ý định 8 điểm và xuất hiện hai lần. Thẻ **VẢI** xuất hiện một lần nhưng chưa có căn cứ xác định ý định. Bảng tổng kết ghi “8 điểm, hoàn tất” và không nhắc đến VẢI.

Hãy đánh giá riêng tính đúng của tổng đã chấp nhận và tính đầy đủ của báo cáo. Nêu điều còn thiếu mà không tự gán ý nghĩa cho VẢI.

### Bài 4 (D) — Một mục nhưng hai quan hệ

Bảng mục chỉ có một mục **NƯỚC** trị giá 4 điểm. Có hai quan hệ cùng ý nghĩa giữa NƯỚC và cùng một mục lượt. Báo cáo đi theo các quan hệ và hiển thị 8 điểm. Giảng viên xác nhận chỉ có một ý định điểm hợp lệ.

Hãy nêu bất biến bị vi phạm và giải thích vì sao kiểm tra số dòng mục điểm thôi chưa đủ.

### Bài 5 (E) — Thiết kế phiếu tổng hợp có giới hạn

Tập thẻ niêm phong độc lập có quy ước: **TRĂNG** và **SAO** là hai ý định tạo mục lượt khác nhau, cùng bìa trống BÌA-Z. **CỒN** là một ý định 9 điểm không quy đổi, chỉ gắn với mục lượt TRĂNG. **SƯƠNG** chưa được xác định ý định. Tập quan sát gồm TRĂNG ba lần, SAO một lần, CỒN hai lần, SƯƠNG một lần; các lần cùng nhãn TRĂNG hoặc CỒN đã được giảng viên xác nhận là cùng ý định. Không có quan hệ hay phân chia điểm nào khác.

Thiết kế phiếu đầu ra gồm: (a) bảng số lần đến, ý định được chấp nhận, lần lặp và phần chưa rõ; (b) danh sách mục lượt, mục điểm và quan hệ; (c) tổng điểm; (d) hai tiêu chí nghiệm thu, một cho cùng bìa khác ý định và một cho SƯƠNG. Nêu vai trò được xác nhận phần chưa rõ và giới hạn kết luận của người học.

## Đáp án gợi ý

<details>
<summary>Mở sau khi tự làm các bài độc lập</summary>

**Bài 1 (A):** Có 7 lần đến; 2 ý định được chấp nhận; 5 lần lặp; 1 mục lượt; 1 mục điểm; tổng 6 điểm. CÁT đóng góp một mục lượt dù xuất hiện bốn lần; NẮNG đóng góp một mục 6 điểm dù xuất hiện ba lần. Năm lần xuất hiện thêm không tạo kết quả mới.

**Bài 2 (B):** Đơn vị bị dùng sai là bìa hồ sơ. Hai ý định độc lập đã được xác nhận cho phép tính 2 mục lượt. Bài không cung cấp vấn đề trùng hồ sơ và không cho phép thay đổi danh tính chủ thể.

**Bài 3 (C):** Tổng đã chấp nhận là 8 điểm và không được cộng lại vì GIẤY xuất hiện hai lần. Tuy nhiên, câu “hoàn tất” không có căn cứ vì VẢI còn chưa rõ. Cần thể hiện 1 lần lặp của GIẤY và 1 trường hợp VẢI chờ xác nhận ý định; không tự tính VẢI và không tự loại nó.

**Bài 4 (D):** Vi phạm bất biến về liên kết: cùng mục điểm và cùng mục lượt, với cùng ý nghĩa đã chấp nhận, chỉ được liên kết một lần để phục vụ phép đếm đó. Bảng mục có một dòng chưa bảo đảm báo cáo đúng nếu cùng đóng góp bị đi qua hai quan hệ. Kết quả hợp lệ của bài là 4 điểm, không phải 8 điểm.

**Bài 5 (E):** Phiếu có 7 lần đến, 3 ý định được chấp nhận (TRĂNG, SAO, CỒN), 3 lần lặp (hai của TRĂNG, một của CỒN), 1 lần chưa rõ (SƯƠNG); đối chiếu 7 = 3 + 3 + 1. Có 2 mục lượt TRĂNG và SAO, 1 mục CỒN gồm 9 điểm, 1 quan hệ CỒN với TRĂNG; tổng 9 điểm không quy đổi. Tiêu chí thứ nhất: cho trước hai ý định độc lập cùng BÌA-Z, khi đối chiếu mục lượt thì phải giữ cả hai, không gộp theo bìa. Tiêu chí thứ hai: cho trước SƯƠNG chưa rõ, khi công bố phiếu thì phải có một dòng chờ, không cộng hoặc tự loại bỏ nó. Giảng viên xác nhận khi có căn cứ bổ sung; người học không mở thẻ, tự chia điểm hay tuyên bố mọi lần đến đã được phân loại. Phiếu như vậy đúng vì tách kết quả được tính khỏi bằng chứng và mức chắc chắn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao số lần đến không thể tự dùng làm số mục lượt?
2. “Cùng bìa hồ sơ” khác “cùng ý định” ở điểm nào?
3. Một mục điểm duy nhất có đủ bảo đảm tổng điểm không bị tăng sai không? Vì sao?
4. Phạm vi chấp nhận của mục lượt và mục điểm có nhất thiết giống nhau không?
5. Điều gì sai khi báo cáo không nhắc phần chưa rõ dù tổng đã chấp nhận là đúng?
6. Vì sao một thay đổi đã được xác nhận không nên bị gắn nhãn lần lặp?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Lần đến là bằng chứng quan sát, không phải quyết định công nhận việc mới. Một ý định đã được chấp nhận có thể xuất hiện nhiều lần nhưng chỉ tạo một đóng góp thuộc đúng phạm vi của nó.
2. Bìa phân biệt chủ thể giả lập, còn ý định phân biệt công việc được chấp nhận. Một chủ thể có thể có hai việc độc lập, vì vậy không được loại một việc chỉ vì cùng bìa.
3. Không. Hai quan hệ tương đương có thể khiến cùng mục điểm đi vào tổng hai lần; phải đối chiếu cả mục, quan hệ và đóng góp tổng hợp.
4. Không nhất thiết. Đề có thể xác nhận mục lượt nhưng chưa xác nhận mục điểm hoặc quan hệ; việc chắc chắn ở phần này không thay căn cứ cho phần kia.
5. Báo cáo che mất giới hạn của kết luận và khiến người xem tưởng mọi thẻ đã được phân loại. Phần chưa rõ phải hiện riêng, không cộng vào tổng đã chấp nhận cũng không biến mất.
6. Một thay đổi độc lập đã được xác nhận có ý nghĩa khác với sự xuất hiện lại của việc cũ. Gọi nó là lặp có thể làm mất quan hệ thay đổi hoặc phiên bản, dù bài chỉ yêu cầu phân biệt khái niệm chứ không thao tác thay đổi thật.

</details>

## Checklist trước khi xuất bản

- [ ] Tách số lần đến khỏi số kết quả được tính; không dùng trực tiếp tổng quan sát làm tổng lượt.
- [ ] Ghi rõ ý định và loại đối tượng đang đếm cho từng kết quả được chấp nhận.
- [ ] Giữ riêng hai việc độc lập của cùng bìa nếu đề đã xác nhận, không tự gộp hồ sơ.
- [ ] Có căn cứ giảng viên cho mọi kết luận cùng ý định; không suy từ nhãn giống hoặc khác.
- [ ] Lần lặp quy về cùng kết quả đã được chấp nhận và không làm tăng mục hoặc điểm.
- [ ] Giữ đủ bằng chứng quan sát và chỉ rõ các lần lặp quy về kết quả nào.
- [ ] Kiểm tra danh sách quan hệ riêng, không để một đóng góp được tính qua hai quan hệ tương đương.
- [ ] Công bố phần chưa rõ tách khỏi tổng đã chấp nhận và chỉ rõ vai trò được xác nhận bổ sung.
- [ ] Không nhầm thay đổi độc lập hoặc bản điều chỉnh đã được xác nhận với lần xuất hiện lại.
- [ ] Giữ thẻ niêm phong, nhãn mờ và điểm không quy đổi; không thêm dữ liệu cá nhân hoặc tự chia điểm cho các bên khi đề thiếu căn cứ.

## Kết luận

Bảo vệ tính một lần không phải là làm biến mất mọi lần đến giống nhau. Đó là giữ sự nhất quán giữa **ý định đã xác nhận**, **quyết định chấp nhận** và **kết quả được phép tính hoặc liên kết**.

Trong ví dụ, tám lần đến chỉ tạo hai mục lượt và hai mục điểm, tổng 12 điểm, đồng thời vẫn giữ ba lần lặp và một trường hợp chưa rõ để giải thích. Một mô hình phân tích tốt phải chống được cả đếm thừa lẫn đếm thiếu, không lẫn hồ sơ với lượt, không lẫn việc cũ với thay đổi mới, và không biến tình huống học tập thành chỉ dẫn tác nghiệp thực tế.

## Tài liệu tham khảo

Các nguồn dưới đây làm cơ sở đối chiếu về chất lượng dữ liệu, ý nghĩa trao đổi và phân biệt chủ thể. Các bất biến đếm bằng thẻ niêm phong và mọi con số trong bài là mô hình sư phạm riêng, không phải quy tắc do các tổ chức này công bố hay hướng dẫn triển khai hệ thống thật.

1. [ONC — 2025 SAFER Guide: System Management](https://healthit.gov/resources/2025-safer-guide-system-management/). Tra cứu phần giới thiệu về rủi ro hiểu sai ý nghĩa dữ liệu giữa các hệ thống; dùng để đặt yêu cầu giải thích rõ ý nghĩa được chấp nhận, không trích quy trình kỹ thuật.
2. [ONC — 2025 SAFER Guide: Patient Identification](https://healthit.gov/resources/2025-safer-guide-patient-identification/). Tra cứu phạm vi nhận diện người bệnh và hồ sơ để phân biệt vấn đề danh tính chủ thể với vấn đề đếm lặp công việc trong bài.
3. [WHO — Data quality assurance: module 2, discrete desk review of data quality](https://www.who.int/publications/i/item/9789240047389). Tra cứu các chiều đầy đủ và nhất quán nội bộ của dữ liệu; hỗ trợ cách đánh giá báo cáo có tổng đúng nhưng thiếu phần còn chờ.
