# Xây dựng opportunity solution tree từ kết quả đến cơ hội và thử nghiệm

> **Trọng tâm bài học:** Xây dựng chuỗi kết quả → cơ hội → giải pháp → giả định → thử nghiệm để giải thích vì sao nhóm chọn bước đầu tư tiếp theo. **Nguyên tắc cốt lõi:** Mỗi đường nối là một giả thuyết cần bằng chứng, không phải bằng chứng nhân quả; kết quả kiểm tra phải có khả năng khiến nhóm điều chỉnh hoặc dừng phương án.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Viết một kết quả sản phẩm đủ rõ để làm gốc cây.
- Chuyển ghi chép nghiên cứu thành cơ hội, thay vì chép yêu cầu tính năng lên cây.
- Tạo nhiều hướng giải quyết cho cùng một cơ hội.
- Nhận diện giả định rủi ro và chọn thử nghiệm phù hợp.
- Dùng bằng chứng mới để cập nhật nhánh đang ưu tiên và phần việc tiếp theo.

Một nhóm sản phẩm có thể có hàng chục ý tưởng nhưng vẫn không trả lời được: **Vì sao ý tưởng này đáng làm trước, và nó giúp người dùng thay đổi điều gì?** Opportunity solution tree, viết tắt là OST, giúp nhóm nối một kết quả mong muốn với những nhu cầu chưa được đáp ứng, các cách giải quyết và bằng chứng cần thu thập tiếp theo.

Trong quản lý sản phẩm, cây này hỗ trợ việc xác định vấn đề, kiểm chứng giả thuyết, ưu tiên và điều chỉnh lộ trình. Giá trị của nó không nằm ở số lượng ô được vẽ mà ở khả năng giải thích một quyết định bằng chuỗi lập luận có thể kiểm tra. Cấu trúc nền của phương pháp được trình bày bởi tác giả Teresa Torres tại [Product Talk: Opportunity Solution Trees](https://www.producttalk.org/opportunity-solution-trees/).

## 1. Hiểu bốn lớp chính của cây

OST thường được đọc từ trên xuống theo chuỗi sau:

```mermaid
flowchart TD
    KQ["Kết quả sản phẩm mong muốn"] --> O["Cơ hội của người dùng"]
    O --> SA["Giải pháp A"]
    O --> SB["Giải pháp B"]
    O --> SC["Giải pháp C"]
    SA --> AA["Giả định quan trọng của A"]
    SB --> AB["Giả định quan trọng của B"]
    SC --> AC["Giả định quan trọng của C"]
    AA --> EA["Thử nghiệm để học về A"]
    AB --> EB["Thử nghiệm để học về B"]
    AC --> EC["Thử nghiệm để học về C"]
```

Giả định được tách thành nút để lộ rõ điều phải đúng giữa giải pháp và phép kiểm tra. Không bắt buộc mọi nhánh có số lượng giả định như nhau; mỗi thử nghiệm chỉ nên trả lời câu hỏi đã xác định, rồi cập nhật lại nhánh tương ứng.

### 1.1. Kết quả: thay đổi nào cần xảy ra?

Kết quả sản phẩm mô tả một thay đổi có ý nghĩa trong hành vi hoặc trải nghiệm của người dùng, đủ gần với phạm vi nhóm có thể tác động. Nó phải có liên hệ với mục tiêu kinh doanh nhưng không nên chỉ là một danh sách việc cần giao.

- “Ra mắt luồng hướng dẫn mới” là đầu ra công việc.
- “Tăng tỷ lệ người mới hoàn thành tác vụ đầu tiên” là một kết quả sản phẩm có thể đo.
- “Tăng doanh thu toàn công ty” có thể là mục tiêu kinh doanh liên quan, nhưng thường quá rộng để một nhóm dùng làm điểm xuất phát duy nhất cho khám phá.

Không phải cứ chọn một chỉ số là đã có kết quả tốt. Số lượt bấm có thể tăng do giao diện gây nhầm lẫn. Cần giải thích được vì sao hành vi được đo phản ánh giá trị mà người dùng nhận được.

### 1.2. Cơ hội: điều gì đang cản trở hoặc còn thiếu đối với người dùng?

Trong OST, cơ hội thường là nhu cầu, khó khăn hoặc mong muốn có liên quan đến kết quả. Đây không chỉ là “cơ hội thị trường” hay “cơ hội tăng doanh thu” theo nghĩa rộng.

Ví dụ:

> Khi quay lại sau một lần bị ngắt quãng, tôi không nhớ mình đã thực hành đến bước nào.

Câu này mô tả trải nghiệm có thể nghiên cứu. Nó chưa bắt nhóm phải chọn lưu tiến độ tự động, đánh dấu thủ công, nhắc lịch hay một hình thức học khác.

### 1.3. Giải pháp: nhóm có thể đáp ứng cơ hội bằng cách nào?

Giải pháp là một thay đổi cụ thể trong sản phẩm, dịch vụ hoặc cách vận hành. Một cơ hội nên được xem xét qua nhiều phương án đủ khác nhau trước khi nhóm cam kết xây dựng.

Ví dụ, để giúp người học quay lại đúng chỗ, nhóm có thể xem xét:

- Lưu trạng thái và mở lại đúng bước đang dở.
- Cho phép người học tự đánh dấu điểm muốn tiếp tục.
- Chia bài học thành những đơn vị ngắn, độc lập hơn để giảm chi phí bắt đầu lại.

Ba phương án tác động vào những cơ chế khác nhau. Chúng hữu ích hơn ba biến thể màu sắc của cùng một nút “Tiếp tục”.

### 1.4. Thử nghiệm: cần học điều gì trước khi đầu tư thêm?

Giữa giải pháp và thử nghiệm nên có một giả định được viết rõ. Thử nghiệm không chỉ là “cho người dùng xem rồi hỏi có thích không”. Nó phải tạo ra bằng chứng phù hợp với một câu hỏi cụ thể.

Ví dụ:

> Giả định: người học nhận ra đúng bước đang dở khi mở lại bài, nên có thể tiếp tục mà không phải tìm kiếm.

Một tác vụ với nguyên mẫu có thể giúp kiểm tra khả năng nhận biết và sử dụng. Nó chưa đủ để kết luận tính năng sẽ làm tăng tỷ lệ hoàn thành bài trong đời thực.

**Lưu ý về các đường nối:** đường nối trên cây thể hiện quan hệ giả thuyết, không chứng minh quan hệ nhân quả. “Giải pháp này đáp ứng cơ hội này” và “cơ hội này tác động đến kết quả” đều có thể cần bằng chứng bổ sung.

## 2. Ví dụ xuyên suốt và phạm vi của cây

Toàn bộ dữ liệu trong ví dụ dưới đây là **giả định phục vụ học tập**, không phải kết quả nghiên cứu của một sản phẩm thật.

Nhóm phụ trách trải nghiệm người mới của một ứng dụng học kỹ năng văn phòng. Ứng dụng hướng đến người đi làm muốn học qua các buổi thực hành ngắn. Chiến lược sản phẩm nhấn mạnh việc giúp người học sớm làm được một tác vụ hữu ích, thay vì chỉ xem nhiều nội dung.

Nhóm chọn kết quả:

> Tăng tỷ lệ tài khoản người học mới hoàn thành buổi thực hành đầu tiên trong vòng 7 ngày từ 30% lên 42%, trong 8 tuần triển khai và học hỏi.

Để mọi người hiểu cùng một chỉ số, nhóm ghi thêm định nghĩa:

| Thành phần | Quy ước trong ví dụ |
|---|---|
| Đơn vị đo | Một tài khoản người học mới đã xác minh đăng ký |
| Tử số | Số tài khoản trong nhóm đo hoàn thành ít nhất một buổi thực hành trong 7 ngày đầu |
| Mẫu số | Tổng số tài khoản mới hợp lệ trong cùng nhóm đăng ký |
| Hoàn thành buổi | Hoàn tất các bước thực hành bắt buộc và nộp bài kiểm tra cuối buổi đạt tiêu chí đã công bố |
| Loại trừ | Tài khoản nội bộ, tài khoản thử nghiệm và bản ghi được xác định là trùng theo quy tắc thống nhất trước |
| Mức nền minh họa | 120 trong 400 tài khoản đã đủ thời gian quan sát, tương đương 30% |
| Mức đích | 42%, tức tăng 12 điểm phần trăm so với mức nền |
| Điều kiện đọc số | Chỉ dùng nhóm đăng ký đã có đủ 7 ngày để quan sát kết quả |

Tăng từ 30% lên 42% là tăng **12 điểm phần trăm**, tương đương tăng **40% theo tỷ lệ tương đối**. Không dùng hai cách diễn đạt này thay cho nhau.

Đến thời điểm đánh giá sau 8 tuần, không đưa tài khoản mới đăng ký hôm qua vào mẫu so sánh hoàn chỉnh 7 ngày. Có thể theo dõi riêng nhóm chưa đủ thời gian, nhưng phải gắn nhãn rõ.

Nhóm cũng đặt các chỉ số bảo vệ:

- Tỷ lệ lỗi khi nộp bài không tăng bất lợi so với mức nền đã thống nhất.
- Chất lượng bài thực hành không bị hạ tiêu chuẩn chỉ để tăng số người “hoàn thành”.
- Khối lượng liên hệ hỗ trợ liên quan đến tiến độ học không tăng vượt ngưỡng nhóm có thể xử lý.

Trong công việc thật, mỗi chỉ số bảo vệ cần có định nghĩa, mức nền và ngưỡng hành động trước khi chạy thử nghiệm. Trong ví dụ này, chúng mới là các điều kiện cần hoàn thiện, chưa phải bằng chứng tính năng an toàn để phát hành rộng.

Kết quả trên nằm trong phạm vi nhóm trải nghiệm người mới. Những vấn đề như mở rộng sang thị trường quốc gia mới hoặc thay đổi toàn bộ mô hình doanh thu không tự động được thêm vào cây này. Nhóm có thể ghi nhận chúng ở nơi phù hợp và chuyển cho người phụ trách, tránh làm cây mất trọng tâm.

## 3. Bắt đầu bằng một kết quả đủ rõ

Trước khi dán các ghi chú lên bảng, hãy trả lời năm câu hỏi:

1. Nhóm người dùng nào cần có thay đổi?
2. Hành vi hoặc trạng thái nào cần thay đổi?
3. Hiện trạng và cách đo được hiểu thống nhất chưa?
4. Nhóm có khả năng tác động trong khoảng thời gian đang xét không?
5. Điều gì không được đánh đổi để đạt kết quả?

Có thể dùng mẫu:

```text
Với [nhóm người dùng], tăng/giảm [hành vi hoặc trạng thái có ý nghĩa]
từ [mức nền] đến [mức đích] trong [khoảng thời gian],
đo bằng [định nghĩa], đồng thời bảo vệ [điều kiện quan trọng].
```

Nếu chưa có mức nền đáng tin cậy, không tự điền một con số đẹp. Nhóm có thể bắt đầu bằng mục tiêu khám phá và một đầu việc đo lường rõ ràng, chẳng hạn thống nhất sự kiện hoàn thành, kiểm tra dữ liệu và tính mức nền. Khi đó phải ghi “chưa có mức nền”, không trình bày cây như một kế hoạch tác động đã định lượng đầy đủ.

Một cây có một kết quả chính thường dễ thảo luận hơn cây có nhiều mục tiêu cạnh tranh. Nếu vừa muốn tăng tốc độ hoàn thành, vừa tăng độ sâu học tập, vừa giảm chi phí phục vụ, hãy xác định kết quả nào là trọng tâm và đâu là điều kiện bảo vệ hoặc một cây riêng. Không giấu xung đột bằng một câu “tối ưu trải nghiệm tổng thể”.

## 4. Từ nghiên cứu đến cơ hội

### 4.1. Tách quan sát, diễn giải và đề xuất

Ghi chép nghiên cứu thường chứa cả hành vi, suy luận của người nghiên cứu và ý tưởng tính năng. Nếu đưa tất cả lên cùng một tầng, nhóm dễ coi một giải pháp được nhắc đến nhiều là vấn đề đã được xác minh.

| Loại thông tin | Ví dụ minh họa | Cách sử dụng |
|---|---|---|
| Quan sát hoặc lời kể về tình huống cụ thể | “Sau cuộc gọi công việc, tôi quay lại và mở lại từ đầu vì không nhớ đoạn đang làm.” | Giữ ngữ cảnh để tìm nhu cầu phía sau |
| Số liệu hành vi | Nhiều người rời buổi học trước khi nộp bài | Cho biết vị trí cần điều tra, chưa tự giải thích nguyên nhân |
| Diễn giải | Có thể việc bị ngắt quãng làm tăng công sức quay lại | Ghi như giả thuyết cần kiểm tra |
| Yêu cầu tính năng | “Ứng dụng nên có nút lưu.” | Tìm hiểu mục đích và tình huống trước khi đặt vào tầng giải pháp |

Một câu nói sống động không đủ để khẳng định khó khăn phổ biến. Ngược lại, một điểm rơi trong phễu không cho biết người dùng đang cần gì. Hai loại dữ liệu có thể bổ sung cho nhau nhưng không thay thế nhau.

### 4.2. Viết cơ hội bằng trải nghiệm người dùng

Mẫu gợi ý:

```text
Khi [tình huống], [nhóm người dùng] gặp [khó khăn hoặc nhu cầu],
khiến họ [hệ quả liên quan đến kết quả sản phẩm].
```

Ví dụ:

> Khi quay lại buổi thực hành sau một gián đoạn, người học mới không biết mình đã hoàn thành những bước nào, nên phải tìm lại hoặc làm lại trước khi tiếp tục.

Phần hệ quả cần được gắn nhãn nếu mới là suy luận. Có thể viết ngắn hơn trên cây, rồi giữ bản mô tả đầy đủ trong thẻ cơ hội.

| Cách viết chưa tốt | Vấn đề | Cách viết lại |
|---|---|---|
| Thiếu tính năng lưu tự động | Khóa trước vào cách giải quyết | Người học mất công tìm lại vị trí sau khi bị ngắt quãng |
| Người dùng không tương tác | Quá rộng, thiếu tình huống | Người học không chọn được bài phù hợp với trình độ hiện tại |
| Cần tăng tỷ lệ chuyển đổi | Đây là mục tiêu của tổ chức | Người học chưa hiểu buổi đầu sẽ giúp mình làm được tác vụ gì |
| Thêm AI tư vấn lộ trình | Là một phương án giải pháp | Người học chưa biết bắt đầu từ kỹ năng nào cho công việc của mình |
| Người dùng lười học | Quy kết động cơ, khó hành động | Khoảng thời gian rảnh thường ngắn hơn buổi thực hành mà họ dự tính |

Một câu “không có…” không luôn sai. Điểm cần kiểm tra là đối tượng bị thiếu có phải một cách triển khai cụ thể hay không. “Không biết mình đã làm đến đâu” mô tả trạng thái người dùng; “không có thanh tiến độ” đã chọn một thành phần giao diện.

### 4.3. Giữ dấu vết bằng chứng

Một thẻ cơ hội gọn có thể chứa:

```text
Mã: O2.2
Tên: Khó tìm lại điểm tiếp tục sau khi bị ngắt quãng
Nhóm người dùng: Người mới học trên ứng dụng trong các khoảng rảnh
Tình huống: Bắt đầu thực hành, dừng vì việc khác, quay lại sau đó
Bằng chứng: Tham chiếu bản ghi phỏng vấn/quan sát và ngày thu thập
Phản chứng hoặc ngoại lệ: Ai quay lại dễ dàng? Họ làm khác ở đâu?
Liên hệ với kết quả: Có thể làm giảm khả năng hoàn thành trong 7 ngày
Điều chưa biết: Mức độ phổ biến và tác động thực tế đến việc bỏ buổi
Trạng thái: Có dấu hiệu, chưa định lượng mức độ phổ biến
```

Chỉ lưu thông tin cá nhân thực sự cần thiết, dùng mã người tham gia và giới hạn quyền xem ghi chép nhạy cảm. Bản cây chia sẻ rộng không cần chứa tên, số điện thoại hay toàn bộ lời kể riêng tư.

## 5. Phân cấp cơ hội mà không biến cây thành danh mục tính năng

Ở tầng cao, cơ hội có thể rộng. Các cơ hội con làm rõ những hoàn cảnh hoặc khía cạnh cụ thể hơn. Mỗi lần nối hai nút, hãy đọc thành câu: “Khó khăn con này là một phần cụ thể của cơ hội cha”. Nếu câu không hợp lý, cấu trúc cần được xem lại.

Với ví dụ ứng dụng học tập, một phần không gian cơ hội có thể là:

```text
KQ: Tăng tỷ lệ người mới hoàn thành buổi đầu trong 7 ngày
├── O1: Chọn được điểm bắt đầu phù hợp
│   ├── O1.1: Chưa biết bài nào phù hợp với trình độ hiện tại
│   └── O1.2: Chưa hiểu tác vụ thực tế sẽ làm được sau buổi đầu
├── O2: Hoàn thành việc học trong các khoảng rảnh thực tế
│   ├── O2.1: Khó ước lượng có đủ thời gian cho buổi thực hành không
│   └── O2.2: Khó tìm lại điểm tiếp tục sau khi bị ngắt quãng
└── O3: Tự tin thực hiện các bước thực hành
    ├── O3.1: Không biết thao tác vừa làm có đúng yêu cầu không
    └── O3.2: Khi gặp lỗi, không biết cách tự tiếp tục
```

Cấu trúc trên là một cách tổ chức giả thuyết, không phải danh sách đầy đủ mọi nguyên nhân của việc chưa hoàn thành. Một người có thể đồng thời gặp O1 và O2. Các nhánh không nhất thiết độc lập, nên không cộng tỷ lệ người gặp từng nhánh để suy ra tổng thị trường hay tác động.

### Cách xử lý các trường hợp khó

- **Hai cơ hội trùng nhau:** đối chiếu nhóm người dùng, tình huống và nhu cầu. Gộp nếu chỉ khác cách diễn đạt; giữ riêng nếu ngữ cảnh dẫn đến cách giải quyết khác đáng kể.
- **Cơ hội quá rộng:** hỏi người dùng ở thời điểm nào, đang cố làm gì và vướng điều gì cụ thể. Tách nhánh theo trải nghiệm, không chia theo phòng ban nội bộ.
- **Cơ hội quá nhỏ:** xem nó có phải một biểu hiện hoặc một quan sát minh họa của cơ hội lớn hơn không. Không cần tạo một nút riêng cho từng câu trích dẫn.
- **Một cơ hội có vẻ thuộc nhiều cha:** chọn vị trí chính để dễ đọc, thêm tham chiếu phụ và giải thích mối liên hệ. Không nhân đôi thành hai cơ hội rồi tính hai lần.
- **Một giải pháp phục vụ nhiều cơ hội:** ghi một nơi chính và liên kết nơi liên quan. Đừng lấy số đường nối làm điểm ưu tiên.
- **Thiếu dữ liệu ở một nhánh:** ghi rõ giả thuyết chưa có bằng chứng. Khoảng trống trên cây là chỉ dẫn nghiên cứu, không phải chỗ cần điền cho đẹp.

## 6. Chọn một cơ hội để khám phá trước

Nhóm không cần phát triển toàn bộ cây đến cùng một độ sâu. Sau khi nhìn thấy các nhánh chính, chọn một cơ hội có thể tạo ra quyết định hữu ích trong phạm vi hiện tại.

Các câu hỏi hỗ trợ lựa chọn:

| Góc xem xét | Câu hỏi thực tế |
|---|---|
| Liên quan đến kết quả | Nếu đáp ứng nhu cầu này, hành vi mục tiêu có lý do gì để thay đổi? |
| Mức độ khó khăn | Người dùng mất bao nhiêu công sức, thời gian hoặc khả năng hoàn tất công việc? |
| Phạm vi bị ảnh hưởng | Nhu cầu xuất hiện ở nhóm nào và trong bao nhiêu tình huống có liên quan? |
| Chất lượng bằng chứng | Đã thấy hành vi thực tế, chỉ có lời kể hay chỉ là ý kiến nội bộ? |
| Khả năng học nhanh | Có thể giảm bất định quan trọng bằng cách nào với chi phí hợp lý? |
| Phù hợp chiến lược | Cơ hội có phù hợp định vị, năng lực và giới hạn của sản phẩm không? |

Không cần quy mọi thứ thành một điểm số có vẻ chính xác. Nếu dùng điểm số, công khai giả định và độ chắc chắn của từng đầu vào. Tần suất xuất hiện trong một số cuộc phỏng vấn không phải tỷ lệ phổ biến của toàn bộ người dùng.

Trong ví dụ, giả sử nhóm đã nghe nhiều câu chuyện về gián đoạn và có dữ liệu cho thấy một phần người mới quay lại buổi đang dở nhưng chưa hoàn thành. Nhóm chọn **O2.2** để học tiếp vì:

1. Có liên hệ hợp lý với hành vi hoàn thành buổi đầu.
2. Có thể quan sát trực tiếp quá trình quay lại, thay vì chỉ hỏi cảm nhận chung.
3. Có nhiều cách can thiệp khác nhau, kể cả thay đổi cấu trúc bài học.

Lựa chọn này chưa có nghĩa O2.2 là nguyên nhân lớn nhất hoặc sẽ tạo đủ 12 điểm phần trăm cải thiện. Việc cần làm tiếp là kiểm tra những điều còn chưa biết, không phải biến lựa chọn tạm thời thành cam kết lộ trình bất biến.

## 7. Tạo các giải pháp thật sự khác nhau

Đặt câu hỏi: **Có những cơ chế nào giúp người học tiếp tục mà không phải mất công tìm lại?**

| Mã | Phương án | Cơ chế dự kiến | Đánh đổi cần kiểm tra |
|---|---|---|---|
| S1 | Ghi nhận trạng thái và mở lại bước đang dở | Giảm công sức xác định vị trí tiếp tục | Trạng thái lưu có chính xác và dễ hiểu không? |
| S2 | Đánh dấu thủ công điểm muốn quay lại | Cho người học chủ động chọn nơi tiếp tục | Họ có nhớ và muốn thực hiện thao tác đánh dấu không? |
| S3 | Chia buổi thành các đơn vị thực hành ngắn, độc lập hơn | Giảm phần việc bị gián đoạn và chi phí bắt đầu lại | Việc chia nhỏ có làm đứt mạch học hoặc giảm chất lượng không? |

Các phương án này chưa nhất thiết loại trừ nhau. Tuy nhiên, thử cùng lúc cả ba có thể khiến nhóm không biết yếu tố nào tạo ra thay đổi. Nên làm rõ câu hỏi học tập trước khi quyết định kết hợp.

Khi tạo phương án, hãy cho thành viên suy nghĩ độc lập trước khi thảo luận chung để giảm ảnh hưởng của ý tưởng được nói đầu tiên. Có thể mời góc nhìn thiết kế, kỹ thuật, nghiên cứu, dữ liệu và vận hành. Vai trò quản lý sản phẩm là giữ mối nối với kết quả và cơ hội, không phải độc quyền sinh ý tưởng.

Một yêu cầu tính năng từ lãnh đạo hoặc khách hàng quan trọng vẫn có thể được đưa vào tầng giải pháp. Nhóm cần tìm hiểu nó đang được kỳ vọng giải quyết nhu cầu nào. Nếu chưa có bằng chứng về nhu cầu đó, ghi một giả thuyết cơ hội kèm khoảng trống nghiên cứu, không dựng bằng chứng ngược để hợp thức hóa yêu cầu.

## 8. Tách giả định trước khi thiết kế thử nghiệm

Với mỗi giải pháp, hỏi: **Điều gì phải đúng thì giải pháp này mới có ích?** Viết câu có thể bị bác bỏ, thay vì khẩu hiệu như “người dùng sẽ thích trải nghiệm tốt hơn”.

Một số nhóm giả định thường gặp:

- **Giá trị:** người dùng thực sự muốn được đáp ứng nhu cầu theo cách này.
- **Khả năng sử dụng:** họ nhận ra và thực hiện được hành động cần thiết.
- **Khả thi:** nhóm có thể cung cấp trải nghiệm đủ tin cậy trong điều kiện thực tế.
- **Phù hợp kinh doanh và vận hành:** chi phí, chính sách, hỗ trợ và cách kiếm tiền cho phép duy trì giải pháp.
- **Tác động:** nếu trải nghiệm tốt hơn, hành vi gắn với kết quả có thay đổi theo hướng mong muốn không?

Với S1, danh sách giả định minh họa là:

| Mã | Giả định | Điều xảy ra nếu sai |
|---|---|---|
| A1 | Người học hiểu vị trí được mở lại và biết cách tiếp tục | Tính năng có thể lưu đúng nhưng không giúp họ bớt lúng túng |
| A2 | Trạng thái đã lưu phản ánh đúng phần việc thực sự hoàn tất | Mở sai bước làm mất niềm tin hoặc gây làm lại |
| A3 | Công sức tìm lại là một cản trở đáng kể, không chỉ là phiền toái nhỏ | Giải quyết được nhưng kết quả hoàn thành có thể không cải thiện đáng kể |
| A4 | Cơ chế lưu và đồng bộ không tạo rủi ro dữ liệu hoặc chi phí phục vụ quá lớn | Giải pháp có thể không phù hợp để vận hành rộng |

Ưu tiên giả định theo hai câu hỏi: nếu sai thì ảnh hưởng lớn đến đâu, và hiện có bao nhiêu bằng chứng đáng tin? Giả định vừa quan trọng vừa ít bằng chứng thường đáng kiểm tra sớm. Một giả định kỹ thuật làm cả phương án không thể hoạt động có thể cần được kiểm tra trước một thử nghiệm người dùng tốn kém.

Không đếm số giả định “đã xác nhận” để chấm điểm giải pháp. Một giả định thiết yếu còn sai có thể khiến chín giả định thuận lợi khác không còn ý nghĩa.

## 9. Nối giả định với thử nghiệm phù hợp

### 9.1. Chọn cách kiểm tra theo câu hỏi

| Điều chưa biết | Cách thu thập bằng chứng có thể phù hợp | Giới hạn cần nhớ |
|---|---|---|
| Người học thực sự quay lại buổi dở như thế nào? | Phỏng vấn về lần gần nhất kết hợp quan sát hoặc nhật ký học | Lời kể có thể thiếu chi tiết; cần kiểm tra bối cảnh tuyển người |
| Họ có hiểu vị trí tiếp tục trong S1 không? | Tác vụ với nguyên mẫu và một trạng thái học dở cụ thể | Tình huống mô phỏng chưa chứng minh hành vi lâu dài |
| S2 có đòi hỏi thao tác mà người dùng thường quên không? | Quan sát sử dụng trong bối cảnh có gián đoạn | Nhắc người tham gia đánh dấu sẽ làm sai lệch câu hỏi cần học |
| Lưu trạng thái có hoạt động khi đổi thiết bị hoặc mất kết nối không? | Kiểm chứng kỹ thuật với các điều kiện liên quan | Khả thi kỹ thuật chưa chứng minh giá trị người dùng |
| S3 có giữ được khả năng vận dụng kiến thức không? | Thử phiên bản nội dung nhỏ và đánh giá bài thực hành | Phải giữ tiêu chí đánh giá đủ tương đương |
| S1 có làm tăng tỷ lệ hoàn thành trong 7 ngày không? | Thử nghiệm sản phẩm có nhóm so sánh phù hợp, có thể dùng phân nhóm ngẫu nhiên nếu điều kiện cho phép | Cần đủ dữ liệu, đo lường đúng và kiểm soát các thay đổi đồng thời |

Một hình thức thử nghiệm không tự có chất lượng cao hơn hình thức khác. Tác vụ với nguyên mẫu hữu ích cho khả năng sử dụng; thử nghiệm hành vi trên sản phẩm hữu ích cho tác động. Dùng đúng công cụ cho đúng câu hỏi quan trọng hơn việc gọi mọi hoạt động là A/B test.

### 9.2. Viết thẻ thử nghiệm trước khi xem kết quả

Ví dụ thẻ kiểm tra A1:

```text
Mã: E1
Liên kết: KQ → O2 → O2.2 → S1 → A1
Câu hỏi: Người học có hiểu và tiếp tục được từ trạng thái mở lại không?

Người tham gia:
6 người phù hợp nhóm người mới, từng học trong các khoảng rảnh.
Đây là mẫu khám phá khả năng sử dụng, không đại diện thống kê cho toàn bộ khách hàng.

Tình huống:
Người tham gia thực hiện một tác vụ học, bị ngắt giữa chừng theo kịch bản,
sau đó quay lại bản nguyên mẫu có trạng thái tương ứng.
Không hướng dẫn họ bấm vào điều khiển đang được kiểm tra.

Quan sát:
- Có xác định đúng vị trí cần tiếp tục không?
- Có tiếp tục đúng thao tác mà không cần người điều phối trợ giúp không?
- Có hiểu nhầm rằng phần chưa làm đã được hoàn thành không?
- Nếu thất bại, nguyên nhân cụ thể là gì?

Ngưỡng hành động định trước:
Nếu ít nhất 5/6 người tiếp tục đúng mà không được gợi ý và không xuất hiện
hiểu nhầm nghiêm trọng về trạng thái hoàn tất, cân nhắc thử nghiệm tiếp.
Nếu có hiểu nhầm nghiêm trọng, sửa cách thể hiện trạng thái trước khi mở rộng.
Nếu chưa đủ dữ liệu hoặc cách điều phối bị lệch, kết luận chưa đủ bằng chứng.

Phạm vi kết luận:
Chỉ đánh giá khả năng hiểu và thao tác trong tình huống mô phỏng.
Không kết luận tăng tỷ lệ hoàn thành trong 7 ngày từ thử nghiệm này.
```

Ngưỡng 5/6 ở đây là quy tắc quyết định minh họa cho một vòng khám phá nhỏ, không phải mức tin cậy thống kê hay quy tắc chung cho mọi nghiên cứu. Nhóm cần hiểu lý do chọn ngưỡng, mức độ nghiêm trọng của lỗi và người nào chưa được đại diện trong mẫu.

### 9.3. Chuẩn bị thử nghiệm tác động

Nếu S1 vượt qua những kiểm tra cần thiết về khả năng sử dụng và khả thi, nhóm có thể xem xét kiểm tra tác động trong sản phẩm thật. Trước khi chạy, cần thống nhất:

1. Giả thuyết tác động và cơ chế giải thích thay đổi.
2. Ai đủ điều kiện tham gia, phân nhóm ở cấp nào và có nguy cơ ảnh hưởng lẫn nhau không.
3. Nhóm đối chứng nhận trải nghiệm nào và những thay đổi khác có được giữ tương đương không.
4. Chỉ số chính, chỉ số bảo vệ, quy tắc loại trừ và cách kiểm tra chất lượng dữ liệu.
5. Mức thay đổi nhỏ nhất đáng để ra quyết định, số lượng quan sát và thời gian cần thiết.
6. Quy tắc dừng vì lỗi hoặc tổn hại; cách xử lý kết quả chưa rõ.

Không tự chọn số người hoặc thời gian chạy chỉ vì “một tuần có vẻ đủ”. Các quyết định đó phụ thuộc mức nền, độ lớn tác động muốn nhận diện, mức bất định chấp nhận được và lưu lượng thực tế. Với sản phẩm ít người dùng, nhóm có thể cần chấp nhận một kết luận hạn chế hơn và kết hợp nhiều nguồn bằng chứng.

Một chỉ số trung gian như “tìm lại đúng bước” có thể giải thích cơ chế. Tuy nhiên, việc nó tăng không tự chứng minh kết quả “hoàn thành trong 7 ngày” đã tăng. Cũng không nên chỉ so sánh trước và sau rồi quy toàn bộ thay đổi cho tính năng khi nguồn người dùng, nội dung học hoặc mùa vụ đã thay đổi.

Khi thử nghiệm trên người thật, phải làm rõ việc tham gia và sử dụng dữ liệu phù hợp. Không tạo nút giả gây hiểu nhầm về khả năng đã có, thu thập thông tin không cần thiết hoặc hứa một dịch vụ chưa thể cung cấp chỉ để lấy số lượt bấm.

## 10. Sản phẩm mẫu: một nhánh OST và hồ sơ quyết định

Đầu vào của ca giả định là nhóm người mới của ứng dụng học kỹ năng văn phòng ở mục 2: mức nền 120/400 = 30%, mục tiêu 42% trong 8 tuần, chỉ đo tài khoản đã đủ 7 ngày quan sát. Từ câu chuyện quay lại sau gián đoạn và tín hiệu hành vi chưa hoàn thành, nhóm chọn O2.2 để khám phá, chưa tuyên bố đây là nguyên nhân lớn nhất. Sản phẩm đầu ra gồm nhánh có mã truy vết, thẻ E1 ở mục 9.2 và hồ sơ quyết định dưới đây.

Sau các bước trên, nhánh đang được khám phá được biểu diễn như sau:

```text
KQ: Tỷ lệ hoàn thành buổi đầu trong 7 ngày từ 30% lên 42%
└── O2: Hoàn thành việc học trong các khoảng rảnh thực tế
    └── O2.2: Khó tìm lại điểm tiếp tục sau khi bị ngắt quãng
        ├── S1: Lưu trạng thái và mở lại đúng bước
        │   ├── A1: Hiểu và tiếp tục được → E1: Tác vụ với nguyên mẫu
        │   ├── A2: Trạng thái đáng tin → E2: Kiểm chứng kỹ thuật
        │   └── A3: Cản trở đủ lớn → E3: Quan sát thực tế và đo tác động
        ├── S2: Đánh dấu thủ công điểm quay lại
        │   └── Giả định: Người học chủ động đánh dấu trước gián đoạn
        └── S3: Đơn vị thực hành ngắn, độc lập hơn
            └── Giả định: Chia nhỏ vẫn giữ được chất lượng học
```

E3 là một hướng thu thập bằng chứng cần được tách thành kế hoạch cụ thể trước khi chạy, không phải một thí nghiệm duy nhất đã được thiết kế xong. Các giả định khác của S1, S2 và S3 cũng có thể tiếp tục được bổ sung. Cây chỉ cần đủ chi tiết để hỗ trợ quyết định hiện tại, không cần diễn tả mọi rủi ro trên một màn hình.

Đọc từ dưới lên giúp kiểm tra lập luận:

> Kết quả E1 có thể làm tăng hoặc giảm niềm tin vào A1. Nếu A1 đủ vững cùng các giả định thiết yếu khác, S1 đáng được thử tiếp. Nếu S1 đáp ứng O2.2 trong đời thực và O2.2 thực sự ảnh hưởng đến việc hoàn thành, giải pháp có thể góp phần vào kết quả ở gốc cây.

Chuỗi này làm lộ ra những khoảng nhảy trong suy luận. Một nguyên mẫu dễ dùng không đủ để bỏ qua câu hỏi nhu cầu có quan trọng không; một nhu cầu quan trọng không đảm bảo giải pháp hiện tại đáp ứng được nó.

### Hồ sơ đầu ra hoàn chỉnh cho vòng khám phá E1

| Trường | Nội dung có thể đưa vào nhật ký quyết định |
|---|---|
| Phạm vi | KQ → O2 → O2.2; so sánh S1, S2, S3, chưa cam kết phát hành phương án nào |
| Giả định chọn kiểm tra | A1 của S1: người học nhận ra bước đang dở và tiếp tục đúng; A2–A4 vẫn mở, không mặc nhiên đạt |
| Phép kiểm tra | E1: 6 người mới phù hợp, thực hiện rồi quay lại tác vụ bị gián đoạn trên nguyên mẫu; điều phối viên không gợi ý |
| Quy tắc trước khi chạy | Ít nhất 5/6 tiếp tục đúng và không có hiểu nhầm nghiêm trọng về hoàn tất mới cân nhắc kiểm tra tiếp; sai lệch điều phối thì chưa đủ bằng chứng |
| Kết quả giả định | 5/6 tiếp tục đúng; 1/6 hiểu bước đang mở là đã hoàn thành, bỏ qua phần thực hành bắt buộc |
| Quyết định | Điều chỉnh S1, chưa mở rộng: điều kiện tránh hiểu nhầm nghiêm trọng không đạt dù điều kiện số lượng đạt |
| Cập nhật cây | A1 ghi bằng chứng trái chiều và lỗi cụ thể; giữ O2.2; S2, S3 vẫn là phương án so sánh, không chuyển thành dự án đã duyệt |
| Việc tiếp theo | Người phụ trách thiết kế sửa phân biệt “đang làm/đã hoàn thành”; người phụ trách nghiên cứu kiểm tra lại lỗi trước khi đề xuất thử rộng; kỹ thuật kiểm tra A2 song song nếu phù hợp nguồn lực |
| Giới hạn | Chưa có kết quả tác động lên tỷ lệ hoàn thành 7 ngày; chưa đủ căn cứ khẳng định mục tiêu 42% sẽ đạt hoặc S1 an toàn để triển khai rộng |

Ba lựa chọn thiết kế quan trọng:

1. **Duy trì mã KQ/O/S/A/E:** có thể truy từ quyết định về đúng giả định và bằng chứng, tránh gán kết quả E1 cho A2 về độ chính xác lưu trạng thái.
2. **Giữ ba cơ chế S1–S3 để đối chiếu:** không biến lựa chọn kiểm tra S1 trước thành việc loại hai phương án còn lại bằng ý kiến chủ quan.
3. **Dùng điều kiện kết hợp thay vì chỉ tỷ lệ thành công:** lỗi bỏ qua bài bắt buộc vi phạm chất lượng học, nên 5/6 không đủ cho quyết định tiếp tục như thiết kế ban đầu.

**Nhánh ngoại lệ:** nếu một người được điều phối viên nhắc vị trí cần bấm, phiên đó không đo được khả năng tiếp tục độc lập. Lưu rõ sai lệch và kết luận chưa đủ bằng chứng theo quy tắc E1, sửa cách điều phối rồi bổ sung phiên phù hợp; không xóa phiên bất lợi sau khi xem kết quả để làm đẹp tỷ lệ. Nếu lượt kiểm tra sau không còn lỗi nghiêm trọng, nhóm chỉ chuyển sang phép kiểm tra tiếp theo, chưa tuyên bố đạt kết quả ở gốc cây.

## 11. Cập nhật cây sau khi có bằng chứng mới

Diễn giải chi tiết kết quả E1 trong sản phẩm mẫu:

- 5 trong 6 người tiếp tục đúng mà không được gợi ý.
- Người còn lại hiểu nhầm bước đang mở là bước đã hoàn thành và bỏ qua một phần thực hành quan trọng.

Nếu chỉ nhìn 5/6, nhóm có thể vội đánh dấu “đạt”. Nhưng quy tắc đã viết trước còn yêu cầu không có hiểu nhầm nghiêm trọng. Kết quả phù hợp hơn là: **có tín hiệu thuận lợi về khả năng tiếp tục, nhưng cách thể hiện trạng thái cần sửa trước khi thử rộng hơn**.

Nhóm cập nhật cây:

| Thành phần | Cập nhật |
|---|---|
| A1 | Chưa đủ bằng chứng để chuyển sang thử rộng; ghi rõ hiểu nhầm đã quan sát |
| S1 | Điều chỉnh cách phân biệt “đang làm” và “đã hoàn thành” |
| E1 | Lưu kết quả, giới hạn mẫu và quyết định, không sửa ngưỡng cũ để làm kết quả có vẻ thuận lợi |
| Bước tiếp theo | Chạy vòng kiểm tra có trọng tâm với phần trạng thái vừa sửa |
| O2.2 | Vẫn là cơ hội đang theo đuổi; chưa có bằng chứng mới rằng nhu cầu này không tồn tại |

Sau đó, nếu thử nghiệm tác động cho thấy người dùng tìm lại nhanh hơn nhưng tỷ lệ hoàn thành chưa thay đổi rõ, nhóm nên xem xét:

- Tác động thật có thể nhỏ hơn mức mà lượng dữ liệu hiện tại nhận diện được không?
- Sự kiện hoàn thành có được ghi nhận đúng không?
- Những người hưởng lợi có phải một nhóm nhỏ bị che khuất trong số liệu chung không?
- Sau khi quay lại, họ còn gặp cản trở khác như không hiểu hướng dẫn hay không đủ thời gian không?
- Có nên tiếp tục O2.2, chuyển sang cơ hội khác hay kết hợp một can thiệp khác sau khi có lý do rõ ràng?

Không phân tách dữ liệu tùy ý cho đến khi tìm thấy một nhóm “thắng”. Nếu phát hiện một nhóm tiềm năng sau khi xem kết quả, ghi đó là phát hiện khám phá cần kiểm chứng tiếp.

Một vòng học có thể kết thúc bằng bốn loại quyết định:

1. **Tiếp tục:** bằng chứng đủ cho bước đầu tư kế tiếp, trong phạm vi kết luận cho phép.
2. **Điều chỉnh:** cơ hội vẫn hợp lý nhưng cách giải quyết hoặc một giả định cần thay đổi.
3. **Dừng phương án:** một giả định thiết yếu bị bác bỏ hoặc đánh đổi không chấp nhận được.
4. **Chưa quyết định:** thiết kế kiểm tra hoặc dữ liệu chưa đủ để phân biệt các khả năng.

Dừng một giải pháp không đồng nghĩa phủ nhận cơ hội. Dừng một cơ hội cũng không phủ nhận mục tiêu sản phẩm. Các tầng khác nhau cần được cập nhật theo đúng bằng chứng liên quan.

## 12. Dùng OST để trao đổi ưu tiên và lộ trình

Cây không thay thế nghiên cứu, chiến lược, backlog hay công việc giao hàng. Nó tạo phần giải thích kết nối những hoạt động đó.

Ví dụ một phát biểu lộ trình có thể là:

> Ưu tiên giảm công sức tiếp tục buổi thực hành sau gián đoạn để hỗ trợ kết quả hoàn thành trong 7 ngày. Trước mắt kiểm tra cách thể hiện trạng thái và độ tin cậy của việc lưu. Phương án phát hành sẽ phụ thuộc bằng chứng thu được.

Phát biểu này cho các bên liên quan biết điều nhóm theo đuổi mà chưa hứa trước một tính năng chưa được kiểm chứng. Khi có ràng buộc giao hàng bắt buộc, hãy công khai ràng buộc đó thay vì trình bày nó như một lựa chọn khám phá hoàn toàn mở.

Để cây luôn hữu ích:

- Gắn người phụ trách cập nhật và thời điểm xem lại.
- Cho mỗi cơ hội, giải pháp và thử nghiệm một mã ổn định để nối với tài liệu hoặc backlog.
- Phân biệt rõ nhánh đang khám phá, nhánh tạm dừng và nhánh đã bỏ.
- Đính kèm tóm tắt bằng chứng, giới hạn và quyết định thay vì chỉ dùng màu xanh, đỏ.
- Đọc lại nhánh đang làm khi có kết quả nghiên cứu, kết quả thử nghiệm hoặc thay đổi chiến lược.
- Giữ lịch sử lý do dừng để nhóm không lặp lại cùng một thử nghiệm mà không biết bối cảnh cũ.

Một buổi làm việc chung có thể diễn ra theo trình tự: thống nhất kết quả, chia sẻ bằng chứng, tổ chức cơ hội, chọn một nhánh, tạo phương án, chọn giả định rủi ro, rồi chốt phép kiểm tra tiếp theo. Nếu không đủ bằng chứng để viết cơ hội, kết quả hợp lý của buổi họp có thể là kế hoạch nghiên cứu ngắn, không nhất thiết là một cây hoàn chỉnh.

## Lỗi thường gặp và cách sửa

| Lỗi / cách làm sai | Biểu hiện | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|---|
| Bắt đầu từ tính năng yêu thích | Kết quả và cơ hội đều được viết để dẫn đến một phương án có sẵn | Thiên kiến xác nhận khiến nghiên cứu chỉ hợp thức hóa quyết định cũ | Tách yêu cầu tính năng xuống tầng giải pháp; từ “thiếu nút lưu” tìm lại câu chuyện người học mất điểm tiếp tục |
| Coi cây là bằng chứng nhân quả | Nói chắc chắn nhánh này sẽ làm tăng chỉ số chỉ vì đã có đường nối | Cấu trúc hợp lý bị nhầm với bằng chứng; nhóm hứa tác động chưa kiểm tra | Ghi từng đường nối là giả thuyết cùng mức bằng chứng; đổi “S1 tăng hoàn thành” thành “cần kiểm tra S1 có tác động hay không” |
| Chỉ có một giải pháp cho mỗi cơ hội | Cây trở thành danh sách dự án | Thiếu phương án đối chiếu nên dễ bỏ qua cơ chế rẻ hơn hoặc ít rủi ro hơn | So sánh lưu trạng thái, đánh dấu thủ công và chia nhỏ đơn vị học, không chỉ đổi màu cùng một nút |
| Chọn bằng số phiếu dán giấy | Ý kiến của người trong phòng được xem như dữ liệu khách hàng | Ưu thế tiếng nói nội bộ lấn át nhu cầu thực | Tách biểu quyết ưu tiên thảo luận khỏi bằng chứng; với nhánh được chọn, vẫn ghi bằng chứng còn thiếu và phép kiểm tra |
| Lấy mẫu phỏng vấn làm quy mô thị trường | “4/6 người nói vậy nên hai phần ba khách hàng có vấn đề này” | Mẫu khám phá không đại diện làm ước lượng phạm vi bị sai | Ghi “4/6 trong mẫu đã tuyển”; dùng phát hiện để hình thành giả thuyết và đo mức phổ biến bằng thiết kế phù hợp |
| Thử nghiệm không có quyết định gắn kèm | Thu được nhiều nhận xét nhưng không biết làm gì tiếp | Không có ngưỡng trước nên nhóm dễ diễn giải lại kết quả theo ý muốn | Viết giả định, quan sát, ngưỡng hành động và giới hạn kết luận trước; như E1 có cả điều kiện 5/6 và không hiểu nhầm nghiêm trọng |
| Đồng nhất khả năng dùng với tác động | Nguyên mẫu dễ dùng được xem là bằng chứng tăng giữ chân | Bỏ qua cản trở khác và hành vi dài hạn; đầu tư rộng quá sớm | Kết luận E1 chỉ về khả năng tiếp tục; kiểm tra riêng hành vi hoàn thành 7 ngày và điều kiện bảo vệ |
| Chỉ ghi những gì ủng hộ | Cây luôn xanh, không có ngoại lệ hoặc nhánh bị dừng | Phản chứng bị mất khiến nhóm lặp lại phương án đã thất bại | Lưu lỗi 1/6 bỏ qua thực hành, quyết định điều chỉnh và lý do; không thay ngưỡng cũ để biến lỗi thành đạt |
| Vẽ cây quá lớn rồi bỏ quên | Không ai biết nhánh nào đang hoạt động | Chi phí cập nhật cao khiến cây tách rời công việc thật | Giữ bản tổng quan gọn, phát triển sâu nhánh đang quyết định; ghi người phụ trách và sự kiện kích hoạt xem lại |

## Bài thực hành

Bốn bài dưới đây độc lập, tăng dần từ phân loại đến xử lý biên và thiết kế toàn nhánh. Mọi dữ kiện định lượng đều là giả định phục vụ học tập, không đại diện kết quả sản phẩm thật.

### Bài 1. Phân loại các tầng của cây

Ứng dụng khai chi phí có năm thẻ chưa phân loại:

- T1: Tăng tỷ lệ nhân viên mới gửi thành công báo cáo chi phí đầu tiên trong 7 ngày từ 80/200 = 40% lên 50% trong 6 tuần.
- T2: Khi quay lại biểu mẫu sau cuộc gọi, nhân viên không biết khoản chi nào đã được gửi nên kiểm tra lại từng dòng.
- T3: Hiển thị biên nhận cho từng khoản chi đã gửi.
- T4: Nhân viên nhận biết được trạng thái “đã gửi” và không gửi lại khoản chi đó.
- T5: Cho 6 nhân viên phù hợp xử lý một báo cáo mô phỏng có khoản đã gửi, quan sát việc nhận biết trạng thái mà không gợi ý.

**Đầu ra:** gán mỗi thẻ đúng một vai trò kết quả/cơ hội/giải pháp/giả định/thử nghiệm; nối chuỗi 5 thẻ và nêu một điều phép kiểm tra T5 chưa chứng minh được.

### Bài 2. Xử lý trùng lặp và liên hệ chéo

Một cây khai chi phí có kết quả “giảm báo cáo bị trả lại do thiếu thông tin”, với O-A “khó chuẩn bị chứng từ”, O-A.1 “không biết hóa đơn nào đủ điều kiện” và O-B “khó hoàn tất khai báo khi đang di chuyển”. Nhóm có thêm ba thẻ từ các phiên quan sát:

- N1: Nhân viên không biết hóa đơn taxi cần có thông tin nào để được chấp nhận.
- N2: Khi tàu mất mạng, nhân viên nhập lại khoản chi vì không biết dữ liệu vừa nhập còn được giữ hay không.
- N3: Khi đang di chuyển, nhân viên khó chụp ảnh rõ thông tin trên hóa đơn.

Nhóm còn đề xuất S-X “xem trước ảnh hóa đơn trước khi gửi”, có thể liên quan cả chứng từ và bối cảnh di chuyển.

**Đầu ra:** quyết định gộp hay thêm nút cho N1–N3, nêu cha chính và một liên hệ phụ nếu cần; đặt S-X vào đúng tầng; chỉ ra một suy luận chưa có bằng chứng. Không đếm một người ở hai nhánh thành hai người bị ảnh hưởng.

### Bài 3. Thiết kế phép kiểm tra với điều kiện dừng

Ứng dụng khai chi phí đang cân nhắc S-I “tự đọc tổng tiền trên ảnh hóa đơn”. O-I là “nhập lại thông tin hóa đơn mất công và dễ sai”. Hai giả định còn mở: A-I1 “người dùng nhận biết và sửa được tổng tiền đọc sai” và A-I2 “dịch vụ đọc ảnh đủ chính xác trong điều kiện ảnh thực tế”. Trong bài này, kiểm tra kỹ thuật A-I2 đã có kế hoạch riêng; bạn phụ trách rủi ro sử dụng A-I1.

Nhóm có 6 người phù hợp để kiểm tra nguyên mẫu với dữ liệu giả, có hóa đơn đọc đúng và hóa đơn cố ý đọc sai. Không gửi khoản chi thật. Kết quả giả định để đối chiếu sau khi viết kế hoạch: cả 6 hoàn tất luồng, nhưng 2 người xác nhận số tiền sai mà không nhận ra.

**Đầu ra:** viết thẻ kiểm tra A-I1 có câu hỏi, cách làm không gợi ý, quan sát, ngưỡng định trước và giới hạn; xác định lỗi nghiêm trọng và quy tắc dừng; sau đó đưa quyết định từ kết quả. Giải thích vì sao “6/6 hoàn tất” không giải quyết A-I1 hay A-I2.

### Bài 4. Tổng hợp từ ghi chép đến quyết định

Tiếp tục sử dụng tình huống giả định của ứng dụng học kỹ năng văn phòng trong bài. Nhóm đang theo đuổi kết quả tăng tỷ lệ hoàn thành buổi đầu trong 7 ngày từ 30% lên 42%.

Bạn có ba ghi chép bổ sung, tất cả đều là dữ liệu minh họa:

1. Một người học kể rằng họ thường có khoảng 15 phút rảnh, nhưng không biết buổi thực hành sẽ cần bao lâu nên để dành và quên quay lại.
2. Một người học đề nghị “có thông báo mỗi tối”, sau đó giải thích rằng lịch làm việc thay đổi và họ chưa tìm được khoảng học phù hợp.
3. Một người học mở lại bài dở, tìm được vị trí tiếp tục nhưng dừng vì không hiểu thông báo lỗi của bài tập.

Hãy thực hiện:

1. Viết ít nhất hai cơ hội từ các ghi chép, không chứa tên tính năng cụ thể.
2. Đặt từng cơ hội vào cây; giải thích nên thêm nhánh mới hay dùng nhánh đã có.
3. Chọn một cơ hội và đề xuất ba giải pháp có cơ chế khác nhau.
4. Với một giải pháp, viết hai giả định quan trọng, chọn giả định cần kiểm tra trước và giải thích lý do.
5. Viết thẻ thử nghiệm gồm câu hỏi, đối tượng, cách làm, quan sát, ngưỡng hành động và giới hạn kết luận.
6. Nêu một kết quả thử nghiệm khiến bạn đổi hướng, thay vì chỉ mô tả kết quả mong muốn.

Không suy ra tỷ lệ phổ biến từ ba ghi chép. Không tính chúng như ba người đại diện cho toàn bộ người dùng, cũng không tự gán số liệu tác động cho các giải pháp.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án và lập luận cho Bài 1–4</summary>

**Bài 1.** T1 là kết quả, T2 là cơ hội, T3 là giải pháp, T4 là giả định khả năng sử dụng, T5 là thử nghiệm. Chuỗi là T1 → T2 → T3 → T4 → T5: biên nhận được kỳ vọng làm giảm bất định về trạng thái gửi, từ đó có thể hỗ trợ gửi thành công. T5 chưa chứng minh tỷ lệ gửi thành công trong 7 ngày tăng lên 50%, vì mẫu nhỏ và tác vụ mô phỏng chỉ kiểm tra nhận biết trạng thái, không đo tác động thực tế.

**Bài 2.** Gộp N1 vào O-A.1 như một tình huống chứng từ cụ thể, trừ khi nghiên cứu tiếp cho thấy quy tắc taxi tạo nhu cầu khác đáng kể. Thêm N2 dưới O-B với tên “không biết dữ liệu nhập còn được giữ khi mất mạng”; chưa viết “thiếu tự lưu” vì đó là giải pháp. N3 có thể đặt dưới O-A là “khó có ảnh chứng từ đọc được”, thêm liên hệ phụ đến O-B vì hoàn cảnh di chuyển làm khó hơn. Đặt S-X ở tầng giải pháp dưới nhu cầu về ảnh đọc được, không nhân đôi thành hai giải pháp để cộng điểm. Quan sát N2 chưa chứng minh dữ liệu thực sự mất; cần kiểm tra trạng thái lưu và điều người dùng nhìn thấy. Cách tổ chức khác chấp nhận được nếu nêu rõ quan hệ cha–con và không tính trùng.

**Bài 3.** Một thẻ kiểm tra phù hợp:

| Thành phần | Nội dung gợi ý |
|---|---|
| Liên kết / câu hỏi | O-I → S-I → A-I1: người dùng có phát hiện và sửa đúng tổng tiền đọc sai trước khi xác nhận không? |
| Đối tượng / đầu vào | 6 người thường khai chi phí; mỗi người xử lý bộ hóa đơn giả có ảnh và kết quả nhận dạng đã cài sẵn, gồm trường hợp sai tổng tiền |
| Cách làm | Giao tác vụ kiểm tra và chuẩn bị gửi báo cáo trong môi trường mô phỏng; không nói trước trường nào sai, không chỉ nơi cần kiểm tra; không có gửi tiền hoặc khoản chi thật |
| Quan sát | Đối chiếu từng tổng tiền với ảnh, ghi số lỗi phát hiện/sửa đúng, xác nhận sai không nhận biết và lần cần trợ giúp |
| Ngưỡng trước khi xem kết quả | Quy tắc minh họa: ít nhất 5/6 tự sửa được mọi lỗi tổng tiền đã cài và không ai xác nhận sai mà không nhận ra mới cân nhắc vòng kiểm tra tiếp; không phải ngưỡng thống kê áp dụng chung |
| Điều kiện dừng | Xác nhận sai tổng tiền mà không nhận ra là lỗi nghiêm trọng: không chuyển sang sử dụng thật, lưu lỗi và sửa cơ chế kiểm tra/xác nhận trước khi thử lại |
| Kết luận sau kết quả | Điều chỉnh S-I vì 2 người xác nhận sai. “6/6 hoàn tất” đo kết thúc luồng, không đo tính đúng hay khả năng nhận biết lỗi |
| Giới hạn | Kết quả chỉ liên quan A-I1 trong mô phỏng; đầu vào cài sẵn không đo độ chính xác dịch vụ A-I2, cũng chưa đo thời gian tiết kiệm trong công việc thật |

**Bài 4.** Có thể đối chiếu sáu yêu cầu như sau:

- Ghi chép 1 phù hợp với O2.1: khó ước lượng khả năng hoàn thành trong khoảng rảnh. “Hiển thị thời lượng” có thể là giải pháp, không phải tên cơ hội.
- Ghi chép 2 có thể gợi ý cơ hội về việc tìm thời điểm học phù hợp, nằm dưới O2 nếu có đủ bằng chứng. “Thông báo mỗi tối” mới là yêu cầu giải pháp; lịch thay đổi còn đặt câu hỏi liệu nhắc cố định có phù hợp không.
- Ghi chép 3 phù hợp với O3.2: không biết tự tiếp tục khi gặp lỗi. Nó cho thấy việc tìm đúng vị trí chưa đủ để bảo đảm hoàn thành.
- Với O2.1, ba hướng giải quyết có thể là ước lượng thời lượng theo bài, cung cấp phiên học ngắn theo khoảng rảnh, hoặc cho trải nghiệm thử một đơn vị trước khi chọn buổi đầy đủ. Cần kiểm tra riêng cách ước lượng, chất lượng học và mức phù hợp, không mặc định hướng nào tốt nhất.
- Một giả định đáng kiểm tra có thể là người học hiểu ước lượng thời lượng theo đúng nghĩa. Nếu họ hiểu nó là cam kết chính xác cho mọi trình độ, nhóm cần chỉnh cách thể hiện trước khi dùng nó để thúc đẩy quyết định bắt đầu.
- Một kết quả khiến đổi hướng có thể là người học hiểu đúng thời lượng nhưng vẫn không bắt đầu vì chưa thấy nội dung liên quan đến công việc. Khi đó nên xem lại O1 hoặc thu thập thêm bằng chứng, thay vì tiếp tục tối ưu cách hiển thị thời gian.

Để hoàn tất yêu cầu 4, với phương án ước lượng thời lượng, viết hai giả định: **A-T1** người học hiểu đây là khoảng tham khảo, không phải cam kết chính xác; **A-T2** ước lượng phản ánh thời gian thực hành của nhóm trình độ mục tiêu. Có thể kiểm tra A-T1 sớm bằng nguyên mẫu vì hiểu sai có thể khiến quyết định bắt đầu học dựa trên kỳ vọng sai; A-T2 cần dữ liệu thời gian thực hành, không được suy ra từ câu trả lời thích/không thích.

Một thẻ thử nghiệm cho yêu cầu 5: **E-T1, O2.1 → ước lượng thời lượng → A-T1.** Tuyển 6 người mới thường học trong khoảng rảnh ngắn. Cho họ chọn bài cho khoảng rảnh 15 phút với nguyên mẫu ghi “ước lượng 10–20 phút”, rồi yêu cầu giải thích lựa chọn; không giải thích ý nghĩa con số trước. Quan sát họ có nhận ra khả năng vượt 15 phút và không coi đó là cam kết hay không. Quy tắc minh họa viết trước: ít nhất 5/6 diễn giải đúng và không ai quyết định dựa trên niềm tin được bảo đảm hoàn tất trong 15 phút mới cân nhắc kiểm tra tiếp; nếu có hiểu sai đó thì điều chỉnh cách thể hiện, nếu điều phối gợi ý thì ghi chưa đủ bằng chứng. Phép kiểm tra chỉ đánh giá cách hiểu, chưa chứng minh thời lượng ước lượng chính xác hay tỷ lệ hoàn thành tăng. Kết quả phản chứng ở gợi ý cuối giúp nhóm xem lại cơ hội liên quan thay vì tối ưu vô hạn một thành phần giao diện.

Không có một cây duy nhất đúng cho bài tập. Cách làm tốt phải giữ được dữ kiện gốc, phân biệt bằng chứng với suy luận và nêu được điều gì sẽ làm thay đổi quyết định.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “thiếu thanh tiến độ” khác với “không biết mình đã hoàn thành bước nào” khi đặt tên cơ hội?
2. Một đường nối S1 → O2.2 có ý nghĩa gì, và nó chưa chứng minh điều gì?
3. Nếu 4 trong 6 người được phỏng vấn nói về cùng một khó khăn, có thể ghi “hai phần ba toàn bộ khách hàng gặp khó khăn” không? Vì sao?
4. Vì sao một kết quả nguyên mẫu thuận lợi vẫn chưa đủ để kết luận tỷ lệ hoàn thành trong 7 ngày đã tăng?
5. Điều gì có thể xảy ra nếu chỉ có một giải pháp dưới mỗi cơ hội, dù cây có rất nhiều nhánh?
6. Nếu chưa có mức nền đáng tin cậy hoặc một nhóm tài khoản chưa đủ 7 ngày quan sát, nên thể hiện điều đó thế nào trước khi đánh giá mục tiêu?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án và giải thích cho Câu 1–6</summary>

1. “Thanh tiến độ” chọn sẵn thành phần giao diện nên thuộc tầng giải pháp; “không biết đã làm bước nào” mô tả trạng thái cần đáp ứng và cho phép nhiều cách giải quyết. Tên cơ hội phải giữ không gian lựa chọn mở.
2. Đường nối ghi giả thuyết rằng S1 có thể đáp ứng O2.2. Nó chưa chứng minh đáp ứng được trong thực tế hay O2.2 làm thay đổi kết quả gốc; từng mối nối cần bằng chứng phù hợp.
3. Không. Đây là tần suất trong mẫu được tuyển với phạm vi và thiên lệch riêng, không phải ước lượng đại diện toàn thị trường. Ghi số quan sát cùng giới hạn, rồi thiết kế nghiên cứu phù hợp nếu cần đo độ phổ biến.
4. Nguyên mẫu đo khả năng hiểu/thao tác trong bối cảnh mô phỏng, chưa đo hoàn thành dài hạn, độ tin cậy triển khai hoặc cản trở khác. Cần phép kiểm tra tác động với đo lường và so sánh phù hợp.
5. Cây dễ trở thành danh sách dự án đã chọn sẵn, thiếu đối chiếu cơ chế và rủi ro. Nhiều nhánh không bù được việc không xem xét phương án khác cho cùng một nhu cầu.
6. Ghi rõ chưa có mức nền và việc cần làm để thiết lập, không tự điền số; tách nhóm chưa đủ thời gian, chưa đưa vào mẫu kết quả 7 ngày hoàn chỉnh. Cả hai cách bảo vệ việc so sánh khỏi thiếu dữ liệu hoặc cửa sổ quan sát không tương đương.

</details>

## Checklist nghiệm thu

- [ ] Gốc cây nêu nhóm người dùng, hành vi mục tiêu, mức nền/mức đích và thời gian; chỗ thiếu dữ liệu được đánh dấu rõ.
- [ ] Định nghĩa chỉ số có tử số, mẫu số, loại trừ và cửa sổ 7 ngày; nhóm chưa đủ thời gian được tách riêng.
- [ ] Mỗi cơ hội đang ưu tiên mô tả tình huống và nhu cầu, không gài tên tính năng như “thêm nút lưu”.
- [ ] Thẻ cơ hội có dấu vết bằng chứng, phản chứng và phần diễn giải chưa kiểm tra; bản chia sẻ không chứa định danh cá nhân không cần thiết.
- [ ] Quan hệ cơ hội cha–con đọc thành câu hợp lý; cơ hội liên hệ nhiều nhánh có cha chính và không bị đếm hai lần.
- [ ] Cơ hội được chọn có nhiều phương án khác cơ chế, cùng đánh đổi rõ ràng, thay vì chỉ nhiều biến thể giao diện.
- [ ] Giải pháp đang xem xét nối tới giả định có thể bị bác bỏ; thứ tự kiểm tra dựa trên hậu quả nếu sai và mức bằng chứng.
- [ ] Thẻ thử nghiệm ghi đối tượng, cách làm, quan sát, ngưỡng quyết định và giới hạn trước khi thu kết quả; có cách ghi sai lệch điều phối.
- [ ] Quy tắc xử lý lỗi nghiêm trọng và điều kiện bảo vệ chất lượng học được kiểm tra riêng, không che bằng tỷ lệ thành công chung.
- [ ] Nhật ký kết quả nêu quyết định, giới hạn, thay đổi trên cây, người phụ trách và bước kiểm tra tiếp; không gán tác động sản phẩm từ phép thử khả năng sử dụng.

## Kết luận

Opportunity solution tree giúp nhóm giữ một chuỗi suy nghĩ rõ ràng: **muốn tạo kết quả gì, nhu cầu nào có liên quan, có những cách đáp ứng nào và cần học điều gì để chọn bước tiếp theo**. Cây tốt cho phép nhìn thấy cả bằng chứng lẫn khoảng trống. Sau mỗi vòng học, nhóm có thể giải thích vì sao tiếp tục, điều chỉnh hoặc dừng một nhánh mà vẫn bám vào giá trị cho người dùng và mục tiêu sản phẩm.

## Tài liệu tham khảo

1. [Teresa Torres / Product Talk — Opportunity Solution Trees: Visualize Your Discovery to Stay Aligned and Drive Outcomes](https://www.producttalk.org/opportunity-solution-trees/).
   Nguồn gốc phương pháp; tra cấu trúc kết quả–cơ hội–giải pháp–kiểm tra giả định, cách chọn cơ hội và cập nhật cây.
2. [Teresa Torres / Product Talk — Discovering Solutions: Quickly Determine Which Ideas Will Work (And Which Won’t)](https://www.producttalk.org/discovering-solutions/).
   Tra cách nối phỏng vấn khám phá cơ hội với kiểm tra giả định khi đánh giá giải pháp; không dùng nghiên cứu nhu cầu để thay cho bằng chứng về phương án.
3. [Alex Osterwalder / Strategyzer — Validate Your Ideas with the Test Card](https://www.strategyzer.com/library/validate-your-ideas-with-the-test-card).
   Tra bốn thành phần giả thuyết, phép kiểm tra, đo lường và ngưỡng của thẻ thử nghiệm; bài học bổ sung giới hạn kết luận và xử lý sai lệch cho tình huống OST.
