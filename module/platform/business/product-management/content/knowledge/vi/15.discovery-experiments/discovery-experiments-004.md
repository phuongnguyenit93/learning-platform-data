# Thử nghiệm concierge để phục vụ thủ công và quan sát nhu cầu

> **Trọng tâm bài học:** Dùng việc phục vụ thủ công, minh bạch để quan sát người dùng có thực sự nhận và sử dụng giá trị trước khi đầu tư xây sản phẩm. **Nguyên tắc cốt lõi:** Chốt giả định, giới hạn hỗ trợ và tiêu chí quyết định trước; ghi cả hành vi, ngoại lệ lẫn công sức, vì người dùng hài lòng với một chuyên gia chưa chứng minh phần mềm tự phục vụ sẽ thành công.

## Mục tiêu học tập

- Phân biệt concierge với phỏng vấn, kiểm thử bản mẫu và Wizard of Oz theo trải nghiệm thực tế của người tham gia.
- Thiết kế một thẻ thử nghiệm có giả định bác bỏ được, phạm vi phục vụ, thời hạn và điều kiện dừng.
- Ghi nhật ký tách biệt hành vi quan sát, lời giải thích, hỗ trợ và diễn giải của nhóm.
- Tính tỷ lệ sử dụng, mua tiếp và công sức với mẫu số cùng cửa sổ quan sát phù hợp.
- Xử lý đầu vào sai, dữ liệu ngoài phạm vi và trường hợp không phát hiện chênh lệch mà không thay tiêu chí sau khi thấy kết quả.
- Đề xuất một bước kiểm chứng tiếp theo có giới hạn dựa trên cả bằng chứng giá trị và chi phí phục vụ.

## Từ một lời hứa sản phẩm đến một dịch vụ có người thật đứng sau

Một nhóm quản lý sản phẩm muốn xây công cụ giúp chủ shop phát hiện đơn hàng bị đối soát sai. Nhóm có thể dành nhiều tuần làm kết nối dữ liệu, màn hình và bộ quy tắc. Nhưng lúc này vẫn chưa rõ: chủ shop có thật sự cần kết quả đó, có cung cấp dữ liệu để nhận kết quả, và có thay đổi cách làm việc sau khi nhận được không?

Thử nghiệm concierge cho phép nhóm cung cấp giá trị ấy bằng công việc thủ công trước. Người phụ trách nhận tệp, đối chiếu dữ liệu, làm rõ ngoại lệ rồi trả kết quả cho khách hàng. Khách hàng biết họ đang được con người phục vụ. Nhóm quan sát không chỉ lời nhận xét mà cả việc người dùng thực sự làm, những lần họ bỏ cuộc và phần hỗ trợ cần thiết để tạo ra kết quả.

Trong quản lý sản phẩm, mục đích không phải chứng minh nhóm phục vụ tận tình. Mục đích là giảm bất định về vấn đề, giá trị và điều kiện sử dụng trước khi đầu tư vào một giải pháp khó đảo ngược.

Sau bài này, người học có thể chọn một giả định phù hợp với concierge, thiết kế một chu trình phục vụ có giới hạn, ghi nhận bằng chứng hành vi và đưa ra quyết định tiếp theo mà không nhầm dịch vụ thủ công thành một sản phẩm đã được kiểm chứng.

## 1. Concierge kiểm chứng điều gì?

**Thử nghiệm concierge** là cách kiểm chứng giả định bằng việc để con người thực hiện một phần hoặc toàn bộ công việc mà sản phẩm dự kiến sẽ làm. Người dùng nhận một kết quả có ích trong bối cảnh thật; nhóm trực tiếp tham gia quá trình cung cấp kết quả để hiểu nhu cầu và cách tạo giá trị.

Ba thành phần cần có:

- **Một công việc thật của người dùng:** có tình huống kích hoạt, đầu vào và kết quả họ cần đạt.
- **Một lời hứa đủ cụ thể:** người dùng hiểu sẽ nhận gì, trong bao lâu và cần đóng góp gì.
- **Một vòng học hỏi có chủ đích:** có giả định, cách ghi bằng chứng, giới hạn thử nghiệm và quyết định sau khi quan sát.

Một dịch vụ thủ công chỉ trở thành thử nghiệm khi nhóm biết mình đang học gì. Nếu mỗi khách được một lời hứa khác nhau, đội ngũ chỉ cố làm mọi người hài lòng và không lưu được đường đi từ nhu cầu đến kết quả, nhóm đang vận hành dịch vụ theo yêu cầu hơn là kiểm chứng giả định sản phẩm.

### Những câu hỏi phù hợp

| Nhóm bất định | Câu hỏi có thể quan sát bằng concierge |
|---|---|
| Vấn đề | Khi nào người dùng thật sự cần xử lý việc này? Hậu quả của việc bỏ qua là gì? |
| Giá trị | Kết quả được giao có giúp họ ra quyết định hoặc hoàn tất công việc không? |
| Hành vi đầu vào | Họ có bỏ thời gian chuẩn bị dữ liệu, đưa bối cảnh và phản hồi không? |
| Quy trình | Những ngoại lệ, phụ thuộc và bước phối hợp nào bị bỏ sót trong ý tưởng ban đầu? |
| Cam kết | Khi biết rõ giá và điều kiện, họ có quay lại hoặc thực hiện thanh toán thật không? |
| Khả năng vận hành ban đầu | Một lần phục vụ cần bao nhiêu công sức và công việc nào có tính lặp lại? |

### Những điều không thể tự suy ra

Kết quả tích cực không tự chứng minh rằng:

- Người dùng sẽ tự thao tác được trên giao diện chưa được xây.
- Một thuật toán sẽ đạt chất lượng tương đương chuyên gia đang phục vụ.
- Sản phẩm có thể thu hút khách với chi phí thấp trên một kênh chưa thử.
- Người dùng sẽ gắn bó dài hạn chỉ vì họ hài lòng trong một đợt phục vụ.
- Mô hình kinh doanh có lãi, hoặc dịch vụ có thể mở rộng mà không giữ lại nhiều nhân lực.

Concierge tạo ra bằng chứng có điều kiện: **những người này, trong bối cảnh này, với mức hỗ trợ này, đã thể hiện những hành vi này**. Khi điều kiện thay đổi, cần kiểm chứng tiếp.

## 2. Phân biệt với các cách khám phá gần nhau

| Cách làm | Người dùng trải nghiệm gì? | Điều thường học được |
|---|---|---|
| Phỏng vấn | Kể lại trải nghiệm và cách làm hiện tại | Bối cảnh, ngôn ngữ, vấn đề và giả định cần kiểm tra |
| Kiểm thử bản mẫu | Tương tác với mô phỏng giao diện hoặc luồng sử dụng | Khả năng hiểu và thao tác trong phạm vi mô phỏng |
| Concierge | Nhận kết quả thật do con người trực tiếp phục vụ, biết có người đứng sau | Nhu cầu thực tế, giá trị đầu ra, quy trình và chi phí phục vụ |
| Wizard of Oz | Trải nghiệm có vẻ tự động trong khi một phần được vận hành thủ công phía sau | Phản ứng với trải nghiệm giống sản phẩm tự động |
| Dịch vụ vận hành thường xuyên | Nhận dịch vụ theo cam kết kinh doanh | Có thể cung cấp dữ liệu học hỏi, nhưng không mặc nhiên là một thử nghiệm có giới hạn |

Ranh giới nằm ở trải nghiệm và thông tin người dùng được biết, không nằm ở việc nhóm gọi bản thử là “MVP”. Trong bài này, concierge phải minh bạch về yếu tố con người. Nếu muốn che giấu người vận hành để kiểm tra trải nghiệm tự động, đó là một thiết kế khác, cần đánh giá riêng về sự đồng ý, rủi ro và cách giải thích sau thử nghiệm.

Không nên chọn concierge chỉ vì “không cần lập trình”. Nếu bất định chính là khả năng xử lý đồng thời hàng triệu sự kiện hoặc độ chính xác của một công nghệ chưa có, phục vụ thủ công không giải đáp được câu hỏi trọng tâm đó.

## 3. Bắt đầu từ giả định có thể sai

Lấy tình huống xuyên suốt sau. Đây là ví dụ học tập giả định, không phải dữ liệu thị trường.

> Nhóm đang tìm hiểu một dịch vụ đối soát dành cho chủ shop trực tuyến tự quản lý đơn hàng và thường phải đối chiếu báo cáo giao hàng hằng tuần. Người dùng gửi hai tệp đã lược bỏ thông tin cá nhân. Nhóm đối chiếu thủ công và trả một danh sách chênh lệch cần kiểm tra, kèm lý do để chủ shop tự quyết định bước xử lý.

Không đặt giả định kiểu “chủ shop thích công cụ đối soát thông minh”. Câu đó chưa cho biết hành vi nào là bằng chứng và khi nào nhóm phải thừa nhận mình đoán sai.

Một giả định tốt hơn:

> Với chủ shop đang tự đối soát hằng tuần và đã gặp khó khăn gần đây, danh sách chênh lệch có lý do sẽ đủ hữu ích để họ sử dụng trong kỳ đối soát hiện tại; một số người sẽ mua lần tiếp theo ở mức giá được công bố trước.

Tách giả định thành các câu hỏi nhỏ:

1. **Tần suất và mức độ vấn đề:** có kỳ đối soát thật trong thời gian nghiên cứu không?
2. **Khả năng tiếp cận đầu vào:** họ có xuất được dữ liệu mà không cần giao mật khẩu không?
3. **Giá trị đầu ra:** họ có dùng danh sách để xử lý công việc hay chỉ khen cách trình bày?
4. **Mức độ phụ thuộc vào người phục vụ:** giá trị nằm ở danh sách hay ở việc một chuyên gia giải thích từng dòng?
5. **Nhu cầu lặp lại và trả tiền:** khi kỳ tiếp theo đến, họ có tiếp tục bằng hành động không?

Ưu tiên một hoặc hai câu hỏi chính trong một đợt. Có thể ghi nhận thêm phát hiện, nhưng không được thay tiêu chí chính sau khi thấy kết quả rồi tuyên bố thử nghiệm thành công theo tiêu chí mới.

### Xác định bằng chứng bác bỏ

Trước khi bắt đầu, viết cả những gì sẽ khiến nhóm thay đổi ý kiến:

- Nhiều người nói đây là vấn đề lớn nhưng không gửi được tệp dù có một kỳ đối soát thật.
- Người dùng nhận danh sách nhưng vẫn làm lại hoàn toàn theo cách cũ.
- Kết quả chỉ có ích sau nhiều cuộc gọi diễn giải riêng cho từng shop.
- Người dùng quay lại khi miễn phí nhưng từ chối một mức giá cụ thể.

Mỗi kết quả có thể có nhiều nguyên nhân. Chẳng hạn, không gửi tệp có thể do quy trình xuất dữ liệu quá khó hoặc thiếu tin tưởng, không nhất thiết do vấn đề không quan trọng. Thử nghiệm cần giúp phân biệt các nguyên nhân đó thay vì gán ngay một nhãn “không có nhu cầu”.

## 4. Thiết kế một dịch vụ nhỏ nhưng đủ thật

### 4.1. Chọn người tham gia đúng hoàn cảnh

Tuyển theo công việc và tình huống, không chỉ theo nhãn rộng như “người kinh doanh online”. Ví dụ, một đợt nhỏ có thể tìm chủ shop:

- Tự chịu trách nhiệm đối soát thay vì giao toàn bộ cho một bộ phận khác.
- Có một kỳ đối soát cần thực hiện trong thời gian thử nghiệm.
- Có thể xuất hai nguồn dữ liệu cần đối chiếu.
- Chấp nhận thử quy trình có người phục vụ và đồng ý với cách dùng dữ liệu đã thông báo.

Hỏi về lần đối soát gần nhất và yêu cầu đầu vào thật phù hợp sẽ có giá trị hơn câu hỏi “anh/chị có thích ý tưởng này không?”. Tuyển từ bạn bè hoặc người đang có quan hệ thân thiết vẫn có thể giúp thử quy trình, nhưng phải đánh dấu nguồn tuyển. Không coi sự hợp tác của họ là bằng chứng đại diện cho một thị trường rộng hơn.

Không có một cỡ mẫu concierge đúng cho mọi bài toán. Quy mô ban đầu phụ thuộc mức rủi ro, sự khác nhau giữa người dùng và năng lực phục vụ. Một nhóm nhỏ có thể đủ để lộ bước vướng và ngoại lệ; không đủ để ước lượng chính xác tỷ lệ chuyển đổi của toàn thị trường.

### 4.2. Chuẩn hóa lời hứa

Trong ví dụ, lời mời cần nêu rõ:

> Đây là đợt thử nghiệm có người đối chiếu dữ liệu thủ công. Bạn gửi hai tệp theo mẫu đã lược bỏ thông tin cá nhân. Trong hai ngày làm việc, nhóm trả danh sách chênh lệch có giải thích. Bạn tự kiểm tra trước khi dùng kết quả; nhóm không đăng nhập tài khoản, liên hệ đơn vị giao hàng hay thực hiện giao dịch thay bạn. Lần đầu miễn phí; nếu muốn sử dụng tiếp, giá một lần là 49.000 đồng và chỉ thực hiện sau khi bạn xác nhận.

Con số, thời hạn và chính sách trong đoạn này là giả định của bài học. Trong thử nghiệm thật, nhóm phải chọn điều kiện có thể đáp ứng và thống nhất trước khi tuyển.

Lời hứa cần tránh:

- Nói “tự động hoàn toàn” khi thực tế có người xử lý.
- Cam kết tìm ra mọi sai lệch khi nhóm chưa biết giới hạn chất lượng.
- Dùng tên hoặc uy tín của đối tác chưa chấp thuận tham gia.
- Hứa phí thấp rồi chỉ thông báo chi phí bắt buộc sau khi người dùng đã giao dữ liệu.

### 4.3. Định nghĩa một chu trình từ đầu đến cuối

```mermaid
flowchart TD
    A["Có kỳ đối soát thật"] --> B["Nhận lời mời và biết điều kiện"]
    B --> C{"Đồng ý tham gia?"}
    C -->|Không| D["Kết thúc, không thu tệp"]
    C -->|Có| E["Chuẩn bị, lược bỏ dữ liệu nhạy cảm và gửi tệp"]
    E --> F{"Đầu vào đúng phạm vi?"}
    F -->|Không| G["Tạm dừng, xử lý dữ liệu ngoài phạm vi và đề nghị tệp sửa"]
    G --> E
    F -->|Có| H["Đối chiếu thủ công, ghi ngoại lệ và thời gian"]
    H --> I["Giao danh sách cùng giới hạn kết quả"]
    I --> J["Quan sát cách sử dụng và xác nhận kết quả công việc"]
    J --> M["Theo dõi yêu cầu chủ động và đề nghị trả phí cùng điều kiện"]
    M --> K{"Đủ kỳ theo dõi?"}
    K -->|Chưa| L["Gắn nhãn còn chờ, không chấm là thất bại"]
    L --> M
    K -->|Đủ| N["Tổng hợp bằng chứng, công sức và quyết định vòng tiếp"]
    E -->|Rút lui| O["Dừng ca và xử lý dữ liệu theo thỏa thuận"]
    H -->|Rút lui| O
```

Sơ đồ có 15 nút, bao gồm cả nhánh không đồng ý, đầu vào sai và rút lui. Nhánh gửi lại chỉ tiếp tục khi người tham gia vẫn đồng ý; nhóm không lưu bản dữ liệu ngoài phạm vi để tiện dùng sau. Với tệp sai định dạng, thiếu mã đối chiếu, kết quả bị phản đối hoặc phát sinh thông tin cá nhân, ghi rõ lý do dừng và người chịu trách nhiệm xử lý. Những nhánh này thường chứa bài học quan trọng hơn luồng trơn tru.

### 4.4. Đặt giới hạn để không biến nghiên cứu thành cứu hỏa

Một thỏa thuận vận hành tối thiểu nên xác định:

| Hạng mục | Quyết định cần ghi trước |
|---|---|
| Đầu vào | Hai loại tệp nào, giới hạn kích thước và cách che thông tin nhạy cảm |
| Đầu ra | Một danh sách chênh lệch; có lý do, mức chắc chắn và mục cần chủ shop xác minh |
| Hỗ trợ | Hướng dẫn chuẩn nào được cung cấp, nhắc tối đa mấy lần |
| Ngoại lệ | Trường hợp nào tạm dừng, trả lại dữ liệu hoặc từ chối xử lý |
| Năng lực | Số người tối đa đang phục vụ, ngân sách thời gian và người chịu trách nhiệm |
| Chấm dứt | Khi nào hết đợt, xử lý các ca đang dở và dữ liệu còn lại ra sao |

Đừng cố giữ trải nghiệm “hoàn hảo” bằng công sức không giới hạn. Nếu một ca cần vượt trần hỗ trợ, có thể giúp trong phạm vi an toàn đã thống nhất nhưng phải ghi nhận rõ phần vượt đó. Không âm thầm coi ca được giải cứu là một lần sử dụng độc lập thành công.

## 5. Quan sát hành vi mà không dẫn dắt kết quả

Người phục vụ có hai vai: tạo giá trị và quan sát. Nếu chỉ phục vụ, nhóm dễ bỏ mất bằng chứng. Nếu chỉ quan sát, nhóm có thể để người dùng mắc kẹt vô ích. Cần một cách hỗ trợ nhất quán và ghi lại mọi thay đổi so với cách đó.

### Ghi bốn lớp thông tin

1. **Bối cảnh:** người dùng đang ở bước nào, thời hạn nào khiến họ cần kết quả?
2. **Hành vi quan sát được:** đã gửi gì, mở gì, sửa gì, đưa ra quyết định nào?
3. **Lời giải thích của người dùng:** họ nói vì sao hành động hoặc không hành động?
4. **Diễn giải của nhóm:** giả định nào được ủng hộ hoặc cần thử thêm?

Không gộp lớp 2 và lớp 4. “Người dùng gửi tệp sau lần nhắc thứ hai” là quan sát. “Người dùng rất cần sản phẩm” là một diễn giải chưa đủ căn cứ.

Một dòng nhật ký có thể như sau:

| Trường | Bản ghi ví dụ |
|---|---|
| Mã người tham gia | SHOP-07, không dùng tên thật trong bảng phân tích |
| Tình huống | Đối soát kỳ tuần này, đang có một khoản chưa giải thích được |
| Hành vi | Gửi đủ tệp sau một lần nhắc; tự mở danh sách và đánh dấu ba dòng cần kiểm tra |
| Hỗ trợ | 12 phút hướng dẫn xuất tệp, 8 phút giải thích cách đọc kết quả |
| Lời người dùng | “Tôi cần biết dòng nào nên xem trước, không cần thêm một bảng dài.” |
| Diễn giải tạm | Ưu tiên thứ tự xử lý có thể quan trọng hơn số lượng cảnh báo |
| Việc kiểm tra tiếp | Quan sát xem người khác có cùng khó khăn khi đọc danh sách không |

Đây cũng là dữ liệu giả định. Mục đích là minh họa cách tách bằng chứng khỏi cách hiểu.

### Câu hỏi sau khi giao kết quả

Ưu tiên câu hỏi bám vào việc vừa xảy ra:

- “Bạn đã dùng dòng nào trong danh sách để làm việc tiếp? Có thể mô tả bước đó không?”
- “Phần nào bạn bỏ qua? Vì sao?”
- “Nếu không có danh sách này, hôm nay bạn sẽ xử lý thế nào?”
- “Bạn phải kiểm tra lại điều gì trước khi tin kết quả?”
- “Ở kỳ tiếp theo, điều gì sẽ khiến bạn chọn hoặc không chọn cách này?”

Tránh dùng câu hỏi gợi ý như “dịch vụ này giúp bạn tiết kiệm rất nhiều thời gian đúng không?”. Nếu đo thời gian tiết kiệm, cần hiểu cách đo trước đây có tương đương không. Con số người dùng nhớ lại là ước tính tự báo cáo, không phải phép đo khách quan về tác động.

## 6. Đo đúng: từ quan tâm đến giá trị và công sức

Trước khi chạy, đặt tên sự kiện và mẫu số. “Tỷ lệ thành công 80%” không có nghĩa nếu chưa biết thành công là gửi tệp, nhận kết quả hay hoàn tất công việc.

Một bộ đo nhỏ cho ví dụ gồm:

| Chỉ số | Định nghĩa vận hành |
|---|---|
| Bắt đầu sử dụng | Người đã đồng ý và gửi đủ hai tệp hợp lệ / người đủ điều kiện được mời |
| Được phục vụ | Người đã nhận đầu ra theo cam kết / người bắt đầu |
| Sử dụng có ý nghĩa | Người thực hiện ít nhất một bước đối soát dựa trên đầu ra / người nhận đầu ra |
| Quay lại | Người chủ động yêu cầu lần tiếp theo / người đã tới kỳ quan sát tiếp theo theo định nghĩa |
| Mua tiếp | Người hoàn tất thanh toán thật ở giá đã công bố / người đủ điều kiện được đề nghị cùng điều kiện |
| Công sức vận hành | Tổng phút xử lý, trao đổi, sửa lỗi và kiểm tra / số lần phục vụ |
| Chất lượng | Loại và mức độ lỗi, khiếu nại, phải làm lại và tác động tới công việc |

Theo dõi số tuyệt đối bên cạnh tỷ lệ. Với nhóm rất nhỏ, thêm hoặc bớt một người đã làm tỷ lệ thay đổi đáng kể.

**Quay lại cần có cơ hội quay lại.** Nếu một người chưa tới kỳ đối soát tiếp theo, không tự động ghi họ là “không quay lại”. Có thể chờ đến một mốc theo dõi chung, hoặc tách nhóm đủ thời gian quan sát khỏi nhóm còn chờ. Cũng phải phân biệt người chủ động quay lại với người chỉ phản hồi sau nhiều lần được nhóm nhắc.

**Giá trị không chỉ là được giao kết quả.** Một danh sách được gửi đúng hẹn nhưng không được dùng chưa chứng minh người dùng đạt giá trị. Đồng thời, không có chênh lệch nào để xử lý không nhất thiết là thất bại: người dùng có thể coi xác nhận “không thấy vấn đề trong phạm vi kiểm tra” là có ích. Trường hợp đó cần một định nghĩa kết quả phù hợp, không đổi cách chấm điểm tùy tiện sau thử nghiệm.

### Chọn ngưỡng quyết định trước

Với một đợt minh họa gồm 12 người bắt đầu, nhóm có thể đặt điều kiện học hỏi:

- Ít nhất 8 người dùng đầu ra vào một bước công việc cụ thể.
- Sau khi cả 12 người đều có kỳ theo dõi 14 ngày, ít nhất 4 người mua lần tiếp theo ở giá 49.000 đồng.
- Mọi lần nhắc, hỗ trợ ngoài quy trình, lỗi và thời gian xử lý đều được ghi.
- Nếu xảy ra sự cố nghiêm trọng về dữ liệu, dừng tiếp nhận để xử lý thay vì cố hoàn thành chỉ tiêu.

Các số này là **ngưỡng minh họa do nhóm đặt**, không phải chuẩn ngành và không tạo ra ý nghĩa thống kê. Đạt ngưỡng chỉ cho phép một quyết định có giới hạn, chẳng hạn đầu tư vào thử nghiệm tiếp theo; không phải kết luận có thể mở rộng kinh doanh ngay.

## 7. Đọc một kết quả có cả tín hiệu tốt và giới hạn

Giả sử đợt concierge thu được số liệu sau:

| Quan sát | Kết quả giả định |
|---|---:|
| Chủ shop đủ điều kiện được mời | 20 |
| Người đồng ý và gửi đủ tệp | 12 |
| Người nhận được đầu ra | 12 |
| Người dùng đầu ra vào một bước công việc cụ thể | 8 |
| Người chủ động yêu cầu lần tiếp theo trong 14 ngày | 5 |
| Người thanh toán thật cho lần tiếp theo, giá 49.000 đồng | 4 |
| Tổng thời gian phục vụ 12 lần đầu, gồm cả hỗ trợ và sửa lỗi | 600 phút |

Để các mẫu số so sánh được, trong ví dụ này cả 12 người đã có đủ 14 ngày theo dõi và đều được thông báo cùng điều kiện mua tiếp. Bốn người mua là một phần trong năm người yêu cầu lần tiếp theo. Những lần phục vụ đã trả phí là các lần tiếp theo, không nằm trong 600 phút của 12 lần đầu miễn phí.

### Các phép tính mô tả

- Bắt đầu sử dụng trên số được mời: `12 / 20 = 60%`.
- Sử dụng có ý nghĩa trên số nhận đầu ra: `8 / 12 ≈ 66,7%`.
- Yêu cầu lần tiếp theo: `5 / 12 ≈ 41,7%`.
- Mua tiếp trên nhóm được đề nghị: `4 / 12 ≈ 33,3%`.
- Hoàn tất mua trên nhóm đã yêu cầu lần tiếp theo: `4 / 5 = 80%`.
- Công sức trung bình cho lần đầu: `600 / 12 = 50 phút/lần`.

Hai tỷ lệ `4/12` và `4/5` không mâu thuẫn nhưng trả lời hai câu hỏi khác nhau. Chỉ báo cáo 80% sẽ che mất những người không muốn quay lại.

### Có thể kết luận gì?

Trong nhóm được phục vụ, có bằng chứng hành vi rằng một số chủ shop dùng đầu ra và một số sẵn sàng mua tiếp ở điều kiện đã thử. Hai ngưỡng minh họa về sử dụng và mua tiếp đều đạt. Đây là lý do để đào sâu phân khúc, nguyên nhân mua và phần giá trị cần giữ lại.

Tuy nhiên, chưa biết:

- Tám người không bắt đầu gặp vấn đề ở nhu cầu, niềm tin hay chuẩn bị dữ liệu.
- Bốn người không dùng đầu ra có phải vì kết quả không hữu ích, không đúng thời điểm hay quá khó hiểu.
- Người mua đang mua công cụ đối soát hay mua sự an tâm vì có một người chuyên môn hỗ trợ.
- Các shop được tuyển qua một kênh khác có hành xử tương tự không.

Không có nhóm so sánh và phân bổ phù hợp nên không được diễn giải tỷ lệ này thành mức tăng do sản phẩm gây ra so với cách làm cũ.

### Kiểm tra sơ bộ kinh tế đơn vị

Giả sử để lập một mô hình chi phí ban đầu, nhóm dùng:

- Chi phí lao động quy đổi: 180.000 đồng/giờ, tức 3.000 đồng/phút.
- Chi phí trực tiếp khác ước tính: 20.000 đồng/lần.
- Thời gian giả định cho một lần tiếp theo: tạm lấy 50 phút, bằng trung bình lần đầu.
- Giá bán thử: 49.000 đồng/lần.

Khi đó:

```text
Chi phí lao động ước tính = 50 × 3.000 = 150.000 đồng/lần
Chi phí trực tiếp ước tính = 150.000 + 20.000 = 170.000 đồng/lần
Chênh lệch giá - chi phí trực tiếp = 49.000 - 170.000 = -121.000 đồng/lần
```

Đây là **mô hình giả định cho lần mua tiếp**, không phải báo cáo lãi lỗ thực tế của đợt thử. Chưa đo thời gian những lần mua tiếp; lần đầu có thể tốn hướng dẫn nhiều hơn, còn những ca khó có thể tốn nhiều hơn trung bình. Mô hình cũng chưa tính đầy đủ chi phí xây sản phẩm, tìm khách và chi phí chung.

Với các giả định trên, riêng giới hạn hòa vốn trực tiếp cho lao động là:

```text
Số phút tối đa = (49.000 - 20.000) / 3.000
               ≈ 9,67 phút, tức khoảng 9 phút 40 giây/lần
```

Đó là trần trước các chi phí chưa tính, không phải mục tiêu lợi nhuận. Khoảng cách giữa 50 phút và dưới 10 phút rất lớn. Nhóm cần chứng cứ về phần có thể giảm công sức, thay đổi phạm vi, thử giá khác hoặc lựa chọn một mô hình dịch vụ khác. Không thể chỉ nói “sau này tự động hóa sẽ rẻ”.

## 8. Chuyển việc phục vụ thành hiểu biết về sản phẩm

Chia nhật ký vận hành thành các loại công việc:

| Loại công việc | Ví dụ | Hướng kiểm chứng tiếp |
|---|---|---|
| Lặp lại theo quy tắc rõ | Chuẩn hóa tên cột, ghép mã đơn, tính chênh lệch | Thử tự động hóa hẹp rồi so kết quả với dữ liệu đã kiểm tra |
| Cần phán đoán ngữ cảnh | Hai mã khác nhau có cùng chỉ một đơn không? | Thu thập ngoại lệ và kiểm tra giới hạn của quy tắc |
| Cần phối hợp con người | Hỏi lại chủ shop về một khoản điều chỉnh | Thiết kế cơ chế xác nhận thay vì giả định bỏ được con người |
| Phát sinh vì cách phục vụ hiện tại | Trao đổi nhiều lần do tệp hướng dẫn không rõ | Sửa đầu vào hoặc lời hứa trước khi xây thêm tính năng |
| Giá trị nằm ở tư vấn | Người dùng cần quyết định thứ tự xử lý, không chỉ phát hiện lỗi | Thử đầu ra ưu tiên hoặc mô hình có người hỗ trợ |

Một cơ hội tự động hóa cần gắn với **đầu vào, quy tắc, ngoại lệ, chất lượng chấp nhận được và công sức có thể tiết kiệm**. Danh sách tính năng không thay thế được phân tích này.

Cũng đừng tự động hóa ngay mọi bước đã quan sát. Có bước chỉ tồn tại vì thử nghiệm dùng email và bảng tính; có bước thể hiện một nhu cầu quan trọng nhưng chưa đủ hiểu để mã hóa. Ưu tiên bước nhỏ, thường gặp, ít rủi ro và kiểm tra được chất lượng.

## Ví dụ hoàn chỉnh: bộ hồ sơ concierge đối soát phiên bản CON-SHOP-v1

Đây là sản phẩm mẫu tổng hợp từ tình huống giả định của bài, không phải kết quả kinh doanh thật. Bộ hồ sơ nối giả định, quy tắc phục vụ, đầu ra cho một shop và quyết định toàn đợt; người học có thể kiểm tra từng bước mà không cần xây phần mềm.

### Thẻ thử nghiệm đã điền

| Thành phần | Quyết định của phiên bản CON-SHOP-v1 |
|---|---|
| Công việc và đối tượng | Chủ shop tự đối soát hằng tuần, có một kỳ thật sắp diễn ra, xuất được hai tệp mà không giao mật khẩu; ghi nguồn tuyển để nhận diện thiên lệch quan hệ. |
| Giả định chính | Danh sách chênh lệch có lý do đủ hữu ích để được dùng vào công việc; có người mua lần tiếp theo ở giá công bố trước. Nếu chỉ được khen nhưng không dùng hoặc không mua, chưa đủ bằng chứng ủng hộ. |
| Quy mô và cơ hội quan sát | Mời 20 người đủ điều kiện; tiếp nhận tối đa 12 ca bắt đầu. Giao kết quả trong hai ngày làm việc từ lúc nhận đủ đầu vào hợp lệ; theo dõi từng người 14 ngày sau khi giao để bao phủ kỳ đối soát tiếp theo. Nếu chưa đủ 14 ngày, báo riêng ca còn chờ. |
| Lời hứa và phí | Công khai việc con người đối chiếu thủ công; lần đầu miễn phí, lần tiếp theo 49.000 đồng sau xác nhận riêng. Chỉ cung cấp danh sách cần kiểm tra, không đảm bảo tìm mọi sai lệch hoặc tự thực hiện giao dịch. |
| Dữ liệu và trách nhiệm | Chỉ nhận mã đơn thay thế và số tiền theo cùng kỳ, cùng đơn vị VND; không nhận tên, điện thoại, địa chỉ hay mật khẩu. Người vận hành kiểm tra, người rà soát kiểm lại phép đối chiếu, chủ shop xác minh kết quả trước khi hành động. |
| Hỗ trợ và trần công sức | Một lần nhắc chuẩn; hướng dẫn xuất tệp tối đa 15 phút và giải thích kết quả tối đa 10 phút, tính trong trần 60 phút/ca gồm xử lý và rà soát. Trần 12 ca là 720 phút phục vụ ban đầu; thời gian tuyển và quản lý nghiên cứu ghi riêng, không coi là miễn phí. Vượt trần thì dừng mở rộng phạm vi, ghi nguyên nhân và thỏa thuận bước tiếp theo. |
| Nhật ký bắt buộc | Mã ca, phiên bản quy trình, mốc đồng ý/gửi/nhận/dùng, số lần nhắc, phút hướng dẫn/xử lý/rà soát/giải thích, ngoại lệ, kỳ theo dõi, yêu cầu chủ động và xác nhận thanh toán. Tách quan sát khỏi diễn giải. |
| Cách chấm giá trị | Có một hành động đối soát được quan sát hoặc mô tả cụ thể dựa trên đầu ra; việc đã gửi báo cáo hoặc nhận lời khen không được tự tính là sử dụng. Nếu không có chênh lệch, xác nhận kết quả để chốt kỳ có thể được tính nếu tiêu chí này đã ghi trước. |
| Ngưỡng học hỏi | Khi 12 người đều đủ kỳ và đều được đề nghị cùng giá: ít nhất 8 người sử dụng đầu ra và ít nhất 4 người thanh toán mua tiếp. Đây là ngưỡng nội bộ minh họa để chọn vòng thử tiếp, không phải kiểm định thống kê hay chuẩn ngành. |
| Dừng và kết thúc | Dừng tiếp nhận khi có sự cố dữ liệu nghiêm trọng; dừng từng ca khi rút lui hoặc chưa sửa được đầu vào. Chỉ người vận hành và rà soát được truy cập tệp trong phạm vi đồng ý; kế hoạch minh họa là xóa tệp làm việc bảy ngày sau khi kết thúc theo dõi từng ca, xử lý rút lui theo thỏa thuận và chỉ lưu tổng hợp không nhận diện người tham gia. |

### Đầu vào và đầu ra một ca phục vụ

SHOP-07 gửi hai tệp cho cùng một kỳ. Tệp A chứa số tiền dự kiến nhận theo sổ shop; tệp B chứa số tiền đã ghi nhận ở báo cáo giao hàng. Đơn vị là đồng; các mã đã thay thế, không chứa dữ liệu định danh. Để tập trung vào nhu cầu, ví dụ chưa có các cột giải thích phí hoặc điều chỉnh, nên chênh lệch chỉ là dấu hiệu cần xác minh.

| Mã đơn | Tệp A: dự kiến nhận | Tệp B: đã ghi nhận |
|---|---:|---:|
| DH-101 | 320.000 | 320.000 |
| DH-102 | 180.000 | 160.000 |
| DH-103 | 250.000 | Không có dòng tương ứng |
| DH-104 | 410.000 | 430.000 |

**Báo cáo giao SHOP-07:** Đã đối chiếu bốn mã trong tệp A với tệp B của cùng kỳ; DH-101 khớp số tiền, ba mã còn lại cần shop kiểm tra như bảng dưới. Công thức chênh lệch là số đã ghi nhận trừ dự kiến; thiếu dòng được ghi là chưa xác định, không tự thay bằng 0. Báo cáo không xác nhận mất tiền hoặc sai sót của bên giao hàng.

| Mã cần kiểm tra | Kết quả đối chiếu | Việc chủ shop cần xác minh |
|---|---|---|
| DH-102 | Chênh lệch -20.000 đồng | Kiểm tra phí hoặc điều chỉnh đã được thống nhất; nhóm chưa có dữ liệu để kết luận nguyên nhân. |
| DH-103 | Thiếu dòng tương ứng, chưa tính chênh lệch | Kiểm tra mã thay thế, kỳ ghi nhận hoặc trạng thái đơn; có thể là lệch kỳ thay vì thiếu thanh toán. |
| DH-104 | Chênh lệch +20.000 đồng | Kiểm tra điều chỉnh hoặc ghi nhận gộp; không tự bù với DH-102 vì khác mã và chưa rõ nguyên nhân. |

Người rà soát kiểm lại đủ bốn mã và dấu phép trừ trước khi giao. SHOP-07 tự mở danh sách và đánh dấu ba dòng cần kiểm tra, đúng loại hành vi ở nhật ký mục 5. Nhật ký ghi 12 phút hướng dẫn, 8 phút giải thích và 30 phút xử lý/rà soát, tổng 50 phút. Việc dùng đầu ra là bằng chứng giá trị trong mức hỗ trợ này, chưa phải bằng chứng shop tự dùng một giao diện không có chuyên gia.

### Quy tắc nghiệm thu và nhánh ngoại lệ

| Given: điều kiện | When: sự kiện | Then: xử lý và bản ghi |
|---|---|---|
| Đã đồng ý, hai tệp cùng kỳ, mã không trùng và số tiền hợp lệ | Bắt đầu xử lý | Đối chiếu từng mã, lưu kết quả khớp/chênh lệch/thiếu, thời gian và rà soát; giao trong hai ngày làm việc theo lời hứa. |
| Tệp thiếu mã, trùng mã hoặc khác kỳ | Kiểm tra đầu vào không đạt | Chưa tính chênh lệch; ghi lỗi và đề nghị bản sửa. Ghi cả độ trễ từ lần gửi đầu, không che việc chưa đạt lời hứa bằng cách chỉ báo thời gian xử lý sau sửa. |
| Phát hiện dữ liệu định danh ngoài phạm vi | Nhận tệp | Tạm dừng sử dụng tệp, giới hạn truy cập và xử lý theo quy trình bảo vệ dữ liệu; đề nghị bản đã lược bỏ, chỉ tiếp tục khi đầu vào và sự đồng ý còn hợp lệ. |
| Các mã đều khớp trong phạm vi kiểm tra | Giao kết quả không có chênh lệch | Vẫn báo phạm vi và giới hạn; chỉ tính giá trị khi shop dùng xác nhận đó để chốt một bước công việc, theo tiêu chí đã đặt. |
| Người dùng phản đối một dòng kết quả hoặc rút lui | Nhận phản hồi | Đánh dấu dòng đang tranh luận, kiểm lại và phát hành bản sửa có dấu vết nếu cần; nếu rút lui thì dừng ca và xử lý dữ liệu theo thỏa thuận, không tự liên hệ đơn vị giao hàng. |

### Vì sao chọn thiết kế này và quyết định đầu-cuối

1. **Đầu ra kèm lý do thay cho nhãn “đơn bị sai”:** dữ liệu thiếu phí và điều chỉnh, nên nêu bước xác minh giúp người dùng hành động mà không biến suy đoán thành kết luận.
2. **Phân biệt thiếu dòng với giá trị 0:** tránh tạo một khoản chênh lệch giả; giữ ngoại lệ làm dữ liệu để thiết kế cơ chế hỏi lại sau này.
3. **Ghi và giới hạn hỗ trợ:** bảo vệ năng lực phục vụ, đồng thời cho thấy bao nhiêu giá trị đang phụ thuộc chuyên gia; không ép coi một ca được hỗ trợ là tự phục vụ thành công.
4. **Theo dõi từng người và giữ nguyên mẫu số:** người chưa đủ kỳ được báo là còn chờ, còn người đủ kỳ nhưng không mua vẫn nằm trong kết quả; nhờ vậy không chỉ chọn nhóm có phản hồi tốt.

Toàn đợt thu được dữ kiện giả định ở mục 7: 12 người bắt đầu/nhận đầu ra, 8 người dùng, 5 người yêu cầu tiếp, 4 người mua và 600 phút cho 12 lần đầu. Kết quả đạt hai ngưỡng học hỏi nhưng mô hình chi phí 170.000 đồng/lần so với giá 49.000 đồng vẫn không phù hợp với giả định 50 phút/lần mua tiếp. Quyết định là **chưa xây hệ thống đầy đủ**, thử một đầu ra chuẩn hóa và đo riêng thời gian phục vụ lặp lại; không tuyên bố có lãi hoặc tăng hiệu quả có quan hệ nhân quả. Kết thúc theo dõi và xử lý dữ liệu như thẻ đã cam kết.

## Lỗi thường gặp và cách sửa

Các sai lệch dưới đây đều có thể khiến nhóm tự tin quá sớm. Phần sửa cần đưa thành quy tắc trước vòng tiếp theo, không chỉ ghi nhận như một hạn chế cuối báo cáo.

| Lỗi và biểu hiện sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể: Sai → Đúng |
|---|---|---|
| 1. Người phục vụ quá giỏi nhưng kết luận phần mềm đã tốt | Chuyên gia hỏi lại, sửa dữ liệu và giải thích bối cảnh tạo ra giá trị mà phần mềm chưa làm được. | “Khách dùng được, có thể bỏ hỗ trợ” → Ghi riêng phút chuyên môn/hỗ trợ; vòng sau cho người khác làm theo quy trình hoặc thử đầu ra chuẩn hóa với hỗ trợ giới hạn. Giá trị giảm là bằng chứng phụ thuộc cần giữ lại, không được giấu. |
| 2. Dùng lời khen hoặc quan hệ thân thiết thay hành vi | Người dùng có thể khen để cảm ơn; nhóm nhầm lịch sự hoặc lời hứa tương lai thành nhu cầu đã được chứng minh. | “Ai cũng thích và sẽ mua” → Ghi nguồn tuyển, việc đã làm và giao dịch thật trước một đánh đổi cụ thể; lời hứa mua không ghi thành doanh thu hoặc đơn xác nhận. |
| 3. Miễn phí nên bỏ qua chi phí tham gia và tự gia hạn | Chuẩn bị dữ liệu vẫn tốn thời gian, niềm tin; đồng ý thử miễn phí không phải đồng ý trả tiền. | “Lần đầu miễn phí nên coi như không tốn gì” → Đo thời gian chuẩn bị, lỗi xuất tệp và bỏ cuộc; thông báo giá/điều kiện trước, chỉ thực hiện lần trả phí khi có xác nhận riêng. |
| 4. Nhắc liên tục rồi gọi đó là quay lại chủ động | Kết quả chứa công sức thúc đẩy của nhóm; xóa người bỏ cuộc khiến tỷ lệ bị thổi phồng. | “Chỉ tính những người trả lời” → Lưu số lần nhắc, kênh và phản hồi; tách yêu cầu chủ động khỏi phản hồi sau nhắc, giữ người đủ kỳ không quay lại trong mẫu số. |
| 5. Mỗi shop được một dịch vụ, giá và đầu ra khác nhau nhưng gộp chung | Cá nhân hóa quá mức làm mất cùng một lời hứa; không biết hành vi đến từ điều kiện nào. | “Gộp mọi phiên bản thành một tỷ lệ” → Gắn phiên bản quy trình và hỗ trợ đặc biệt; đổi đáng kể giá, đầu ra hoặc cách tuyển thì phân tích nhóm riêng trước khi so sánh. |
| 6. Chỉ nhìn trung bình 50 phút và tin tự động hóa sẽ giải quyết | Vài ca rất dài có thể bị che; công sức ngoại lệ chưa chắc mã hóa được nên chi phí mở rộng bị đánh giá thấp. | “Trung bình ổn là đủ” → Xem phút từng ca và lý do phát sinh, tách việc lặp lại khỏi phán đoán; thử giảm công sức một bước cụ thể và kiểm lại chất lượng thay vì tự gán chi phí tương lai. |

## 9. Sự đồng ý và bảo vệ người tham gia là một phần thiết kế

Dịch vụ thật có thể tạo hậu quả thật, dù nhóm gọi đó là thử nghiệm. Cần thông báo rõ phạm vi, trách nhiệm và giới hạn trước khi nhận dữ liệu.

Trong ví dụ đối soát:

- Chỉ thu các cột cần thiết; ưu tiên mã đã thay thế và bỏ tên, số điện thoại, địa chỉ khách hàng.
- Không xin mật khẩu hoặc quyền truy cập tài khoản nếu có thể dùng tệp xuất phù hợp.
- Thông báo ai được xem dữ liệu, mục đích sử dụng và thời điểm xóa đã thống nhất; giới hạn quyền truy cập cho người cần xử lý.
- Nếu ghi âm hoặc ghi hình buổi quan sát, xin sự đồng ý riêng và có phương án không ghi.
- Không dùng dữ liệu nghiên cứu cho mục đích khác chỉ vì đã nhận được tệp.
- Nêu cách rút lui, liên hệ khi có vấn đề và cách xử lý phần việc còn dở.
- Không tự gửi khiếu nại, liên hệ bên thứ ba hoặc thực hiện giao dịch thay chủ shop khi chưa có ủy quyền rõ cho hành động cụ thể.
- Cho phép kiểm tra kết quả; đánh dấu điều chưa chắc thay vì trình bày suy đoán như kết luận chắc chắn.

Nếu nhận nhầm dữ liệu nhạy cảm, dừng xử lý phần đó và thực hiện quy trình bảo vệ dữ liệu của tổ chức. Không cố hoàn thành chỉ tiêu nghiên cứu bằng cách tiếp tục dùng dữ liệu ngoài phạm vi đã đồng ý. Những lưu ý này là nguyên tắc thiết kế thử nghiệm, không thay thế việc đánh giá nghĩa vụ pháp lý hoặc yêu cầu chuyên môn cho tình huống cụ thể.

## 10. Quyết định sau thử nghiệm

Không chỉ có hai lựa chọn “xây sản phẩm” hoặc “bỏ ý tưởng”. Quyết định nên khớp với bất định vừa được làm rõ.

| Kết quả quan sát | Cách hiểu cần kiểm tra | Bước tiếp theo có giới hạn |
|---|---|---|
| Có đầu vào thật, đầu ra được dùng và có mua tiếp | Có tín hiệu giá trị trong điều kiện đã thử | Giữ lời hứa giá trị, kiểm tra một phần tự phục vụ hoặc tự động hóa hẹp |
| Người dùng muốn kết quả nhưng khó chuẩn bị dữ liệu | Rào cản tiếp cận đầu vào có thể đang chặn giá trị | Thử hướng dẫn hoặc đầu vào đơn giản hơn, không kết luận thiếu nhu cầu |
| Được khen nhưng ít người dùng hoặc quay lại | Có thể sai kết quả, thời điểm hoặc mức độ vấn đề | Xem lại các ca bỏ cuộc và nhu cầu thực tế trước khi thêm tính năng |
| Giá trị phụ thuộc nhiều vào tư vấn cá nhân | Có thể phù hợp dịch vụ có người hỗ trợ hơn công cụ tự phục vụ | Thử phạm vi và giá của mô hình đó, hoặc thu hẹp bài toán |
| Có trả tiền nhưng công sức quá cao | Có tín hiệu nhu cầu, chưa có mô hình vận hành phù hợp | Đo công sức lần lặp lại, thử giá/phạm vi hoặc phần tự động hóa cụ thể |
| Đầu ra sai gây tác động không chấp nhận được | Thiết kế hiện tại chưa an toàn | Dừng, xử lý hậu quả và sửa kiểm soát trước khi tiếp tục |

Một kết luận tốt trong ví dụ là:

> Tiếp tục khám phá nhóm chủ shop tự đối soát. Đã có 8/12 người sử dụng đầu ra và 4/12 người mua tiếp ở giá thử. Chưa đầu tư vào hệ thống đầy đủ: công sức lần đầu trung bình 50 phút và chưa biết lần lặp lại tốn bao nhiêu. Vòng kế tiếp kiểm tra một đầu ra chuẩn hóa, ghi riêng thời gian hướng dẫn, xử lý và giải thích, đồng thời quan sát người dùng tự dùng kết quả với hỗ trợ được giới hạn trước.

Câu kết luận này giữ cả bằng chứng ủng hộ lẫn giới hạn. Nó cũng chỉ ra việc phải làm tiếp để giảm bất định thay vì biến “có tín hiệu tốt” thành cam kết xây toàn bộ sản phẩm.

## Bài thực hành

Bốn bài dưới đây độc lập và tăng dần từ chọn giả định đến đo lường, xử lý ngoại lệ và thiết kế tổng hợp. Mọi dữ liệu đều giả định; chỉ viết kế hoạch hoặc phân tích trên giấy, không tự thu thập dữ liệu nhạy cảm hay phục vụ trường hợp có hậu quả cao để hoàn thành bài.

### Bài 1. Chọn một giả định có thể bác bỏ

**Đầu vào:** Sáu chủ cửa hàng nhỏ đang tự kiểm kho mỗi tuần. Cả sáu đều có kỳ kiểm kho trong tuần tới và có thể gửi danh sách mã hàng cùng số lượng đã bỏ thông tin khách hàng. Nhóm muốn biết danh sách hàng cần kiểm tra trước có được dùng hay không; chưa cần kiểm tra giao diện hoặc tốc độ thuật toán.

**Đầu ra:** Viết bốn phần: chọn concierge hay kiểm thử bản mẫu và giải thích; một giả định có nhóm người/tình huống/hành vi; một tiêu chí ủng hộ cùng một hành vi bác bỏ; một câu công khai vai trò con người. Nêu rõ ngưỡng do bạn tự chọn chỉ phục vụ quyết định vòng tiếp, không đại diện thị trường.

### Bài 2. Giữ đúng mẫu số và tách chi phí giả định

**Đầu vào:** Một thử nghiệm concierge độc lập đã giao kết quả cho 10 người. Mới có 6 người đủ 14 ngày theo dõi và được đề nghị cùng giá 59.000 đồng; 4 người chủ động yêu cầu tiếp, trong đó 3 người thanh toán thật. Bốn người còn lại chưa đủ kỳ, chưa được đề nghị trả phí. Tổng công sức 10 lần đầu là 300 phút. Để dự tính cho lần mua tiếp, nhóm tạm dùng mức 30 phút/lần, chi phí lao động 120.000 đồng/giờ và chi phí trực tiếp khác 9.000 đồng/lần; chưa đo công sức lần tiếp theo.

**Đầu ra:** Tính tỷ lệ yêu cầu tiếp, tỷ lệ mua trên nhóm đã được đề nghị, tỷ lệ hoàn tất mua trong nhóm yêu cầu và phút/lần đầu. Ghi rõ 4 ca còn chờ. Tính chi phí trực tiếp giả định và chênh lệch giá trừ chi phí cho một lần tiếp theo, rồi viết một câu quyết định không nhầm mô hình với lãi/lỗ thực tế.

### Bài 3. Xử lý dữ liệu ngoài phạm vi và kết quả không có chênh lệch

**Đầu vào:** Một đợt độc lập chỉ được đồng ý nhận mã thay thế và số tiền. Trước khi chạy, nhóm đã định nghĩa giá trị gồm việc dùng xác nhận không có chênh lệch để chốt kỳ. Ca A gửi nhầm tên và điện thoại khách trong tệp. Ca B gửi đúng phạm vi, tất cả mã đều khớp, sau đó cho biết đã dùng báo cáo để chốt kỳ. Ca C gửi đúng phạm vi nhưng rút lui trước khi xử lý. Không có ủy quyền liên hệ bên giao hàng cho bất kỳ ca nào.

**Đầu ra:** Lập bảng ba dòng, mỗi dòng ghi hành động tiếp theo, bằng chứng tối thiểu được lưu trong phạm vi đồng ý và điều không được làm. Giải thích ca nào có bằng chứng sử dụng đầu ra, ca nào chưa thể chấm, đồng thời đề xuất cách báo trạng thái mà không xóa ca khó khỏi bức tranh nghiên cứu.

### Bài 4. Viết một thẻ thử nghiệm và kết luận có giới hạn

**Đầu vào:** Nhóm phục vụ chủ shop tự đối soát hằng tuần bằng hai tệp đã lược bỏ thông tin cá nhân. Lần đầu miễn phí, trả danh sách có lý do trong hai ngày làm việc; lần tiếp theo 49.000 đồng khi được xác nhận. Mời 20 người đủ điều kiện, 12 người bắt đầu và nhận đầu ra; sau khi cả 12 đủ 14 ngày và được đề nghị cùng điều kiện, có 8 người dùng đầu ra, 5 người yêu cầu tiếp và 4 người mua trong 5 người đó. Tổng công sức 12 lần đầu là 600 phút. Trước đợt, nhóm đặt hai ngưỡng minh họa: ít nhất 8 người dùng và ít nhất 4 người mua tiếp; nếu có sự cố dữ liệu nghiêm trọng thì dừng. Chưa có dữ liệu sử dụng giao diện tự phục vụ hoặc thời gian phục vụ lần mua tiếp.

**Đầu ra:** Hoàn thiện thẻ theo mẫu bên dưới và viết kết luận 3–5 câu, bao phủ đủ sáu nhiệm vụ:

1. Viết một giả định về nhu cầu hoặc giá trị, kèm một hành vi có thể bác bỏ nó.
2. Chọn tiêu chí tuyển, thời điểm sử dụng và phạm vi phục vụ thủ công.
3. Viết lời mời minh bạch, gồm đầu vào, đầu ra, thời hạn, phí và giới hạn.
4. Chọn một chỉ số giá trị, một chỉ số cam kết và một chỉ số công sức; định nghĩa đủ cả tử số lẫn mẫu số nếu là tỷ lệ.
5. Với số liệu ở mục 7, giải thích vì sao `4/5` không thể thay cho `4/12` khi báo cáo mua tiếp.
6. Đề xuất quyết định tiếp theo và nêu ít nhất hai điều chưa được kiểm chứng.

Có thể dùng mẫu sau để ghi kế hoạch:

```text
Công việc người dùng cần hoàn thành:
Đối tượng và tình huống kích hoạt:
Giả định quan trọng nhất:
Hành vi sẽ ủng hộ / bác bỏ giả định:
Lời hứa dịch vụ và điều người dùng biết về phần thủ công:
Đầu vào tối thiểu và phạm vi dữ liệu:
Đầu ra, thời hạn và giới hạn trách nhiệm:
Các bước phục vụ; phần hỗ trợ được phép:
Quy mô, thời gian thử và thời gian theo dõi:
Sự kiện cần ghi; chỉ số và mẫu số:
Ngưỡng quyết định cùng lý do chọn:
Trần công sức, ngân sách và điều kiện dừng:
Cách xử lý rút lui, ngoại lệ và xóa dữ liệu:
Quyết định có thể đưa ra sau thử nghiệm:
Những điều thử nghiệm này không thể kết luận:
```

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

**Bài 1.** Chọn concierge vì bất định là giá trị của một kết quả trong công việc thật, không phải cách bấm trên giao diện. Giả định mẫu: “Với sáu chủ cửa hàng tự kiểm kho tuần tới, danh sách ưu tiên do nhóm làm thủ công giúp họ chọn ít nhất một mã để kiểm trước trong kỳ đó.” Có thể chốt trước ngưỡng 4/6 người dùng như vậy để chuyển sang vòng chuẩn hóa đầu ra; dưới ngưỡng thì xem lại các ca không dùng. Hành vi bác bỏ là nhận danh sách nhưng vẫn chọn hàng hoàn toàn theo cách cũ, không dùng đầu ra. Câu công khai: “Nhóm sẽ trực tiếp đọc dữ liệu và lập danh sách bằng tay; chưa có hệ thống tự động.” Ngưỡng 4/6 là lựa chọn học tập có giới hạn, không phải ước lượng tỷ lệ toàn thị trường.

**Bài 2.** Yêu cầu tiếp là `4/6 ≈ 66,7%`; mua trên nhóm được đề nghị là `3/6 = 50%`; hoàn tất mua trong nhóm yêu cầu là `3/4 = 75%`. Thời gian lần đầu là `300/10 = 30 phút/lần`. Bốn người chưa đủ kỳ phải ghi “còn chờ”, không chấm là không mua và cũng không gộp vào mẫu số đã có cơ hội mua. Lao động là `120.000/60 = 2.000 đồng/phút`; chi phí trực tiếp mô hình là `30 × 2.000 + 9.000 = 69.000 đồng/lần`; chênh lệch là `59.000 - 69.000 = -10.000 đồng/lần`. Có ba giao dịch thật nhưng chưa thể mở rộng: nên đo thời gian lần mua tiếp và kiểm tra phạm vi/giá, vì chi phí đang dựa trên giả định lấy từ lần đầu chứ chưa phải chi phí thực tế của ba giao dịch.

**Bài 3.** Một cách xử lý đạt yêu cầu:

| Ca | Hành động tiếp theo | Bản ghi tối thiểu và giới hạn |
|---|---|---|
| A | Tạm dừng dùng tệp; giới hạn truy cập, xử lý bản ngoài phạm vi theo quy trình tổ chức và đề nghị bản đã lược bỏ trước khi tiếp tục. | Ghi mã ca, loại sự cố, mốc phát hiện và xử lý, không sao chép tên/điện thoại vào nhật ký. Chưa chấm sử dụng; không tự coi việc gửi tệp là đồng ý dùng mọi dữ liệu bên trong. |
| B | Giao xác nhận đúng phạm vi cùng giới hạn; ghi bước chốt kỳ do người dùng mô tả. | Có bằng chứng sử dụng theo định nghĩa đã chốt trước. Không đổi “tất cả mã khớp” thành bảo đảm không có lỗi ngoài hai tệp và không coi một ca là bằng chứng thị trường. |
| C | Dừng ca, xử lý dữ liệu và bản ghi theo thỏa thuận rút lui. | Ghi trạng thái rút lui và mốc trong phạm vi được phép giữ; không tiếp tục đối chiếu. Chưa có kết quả giá trị để chấm. |

Không ca nào được tự liên hệ đơn vị giao hàng. Báo riêng A đang dừng vì đầu vào, B đã sử dụng và C rút lui; tôn trọng việc xóa dữ liệu theo thỏa thuận thay vì giữ thông tin để làm đẹp báo cáo. Cách báo này giữ rõ trạng thái quan sát, không gán mọi ca chưa hoàn tất thành “không có nhu cầu”.

**Bài 4.** Thẻ mẫu có thể chọn giả định danh sách có lý do được dùng trong kỳ đối soát; tuyển người tự đối soát, có kỳ thật và xuất được hai tệp không cần mật khẩu. Lời mời phải nói có người phục vụ thủ công, đầu vào/đầu ra, hai ngày làm việc, lần đầu miễn phí, giá lần sau 49.000 đồng sau xác nhận và không thực hiện giao dịch thay shop. Chốt trước một lần nhắc, trần 60 phút/ca gồm hỗ trợ, tối đa 12 ca; ghi ngoại lệ, người chịu trách nhiệm, phạm vi truy cập và kế hoạch xóa dữ liệu cụ thể đã thông báo. Dùng mẫu thẻ để ghi đủ quy mô, 14 ngày theo dõi từng người, điều kiện rút lui và dừng sự cố; không để các trường này trống trong bài nộp.

Các trường vận hành của một phương án điền cụ thể: mở tiếp nhận trong bảy ngày, mời 20 người và nhận tối đa 12 ca; chỉ tính hai ngày giao kết quả từ khi đủ hai tệp hợp lệ nhưng vẫn ghi độ trễ do đầu vào. Chỉ nhận mã đơn thay thế/số tiền/cùng kỳ, trả bảng mã khớp, chênh lệch và chưa xác định; người vận hành đối chiếu, người rà soát kiểm lại trước giao. Theo dõi 14 ngày từ khi mỗi người nhận báo cáo; một lần nhắc, hướng dẫn tối đa 15 phút và giải thích tối đa 10 phút đều nằm trong trần 60 phút, ngân sách phục vụ đầu là 720 phút, tuyển và quản lý ghi riêng. Chỉ hai vai trên truy cập tệp; xóa tệp làm việc bảy ngày sau kết thúc theo dõi, chỉ lưu tổng hợp không nhận diện trong phạm vi đã đồng ý. Sai mã/kỳ thì dừng yêu cầu sửa; dữ liệu ngoài phạm vi hoặc rút lui thì dừng xử lý và làm theo thỏa thuận bảo vệ/xóa dữ liệu. Đây là các lựa chọn minh họa cần chốt trước khi chạy, không phải những điều được suy ra từ tỷ lệ kết quả.

Bộ đo là sử dụng `8/12 ≈ 66,7%`, mua tiếp `4/12 ≈ 33,3%` và `600/12 = 50 phút/lần đầu`. `4/5 = 80%` chỉ mô tả mua trong nhóm yêu cầu tiếp, không thay thế `4/12` trên cả nhóm được đề nghị. Hai ngưỡng ban đầu đều đạt nhưng giao đủ 12 đầu ra không có nghĩa cả 12 đã nhận giá trị; chỉ có 8 ca sử dụng theo định nghĩa. Bản kết luận mẫu: “Tiếp tục khám phá phân khúc đã thử vì 8/12 người dùng đầu ra và 4/12 người mua tiếp. Chưa cam kết xây hệ thống đầy đủ hoặc mở rộng có lãi. Vòng sau giới hạn hỗ trợ, chuẩn hóa đầu ra và đo thời gian phục vụ lặp lại. Khả năng tự sử dụng giao diện và công sức lần mua tiếp vẫn chưa được kiểm chứng.”

Tự đối chiếu: giả định phải gắn hành vi chứ không chỉ lời khen; mẫu số và cơ hội lặp lại phải rõ. Nhu cầu trả tiền khác khả năng có lãi, và bước tiếp theo cần giải đáp bất định còn lại thay vì mặc định thêm tính năng.

</details>

## Câu hỏi tự kiểm tra

1. Ranh giới quan trọng giữa concierge và Wizard of Oz là gì khi cả hai đều có người vận hành phía sau?
2. Vì sao giao đúng hạn một báo cáo chưa đủ để ghi “người dùng nhận giá trị”?
3. Quan sát “gửi tệp sau hai lần nhắc” khác diễn giải “rất cần sản phẩm” ở điểm nào?
4. Điều gì bị bỏ sót nếu một concierge làm tốt được dùng để kết luận giao diện tự phục vụ sẽ thành công?
5. Vì sao không được đổi ngưỡng thành công sau khi thấy kết quả, dù ngưỡng mới có vẻ hợp lý hơn?
6. Một ca vượt trần hỗ trợ nhưng cuối cùng hài lòng nên được ghi và diễn giải thế nào?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. Concierge công khai việc con người trực tiếp phục vụ; Wizard of Oz cho trải nghiệm có vẻ tự động dù phía sau còn thủ công. Khác biệt nằm ở điều người tham gia trải nghiệm và được biết, nên không thể chỉ đổi tên mà bỏ qua thiết kế về sự đồng ý và rủi ro.
2. Giao báo cáo là hoàn thành hoạt động của nhóm. Giá trị cần bằng chứng người dùng sử dụng kết quả để làm một bước công việc theo định nghĩa trước, vì họ có thể nhận tệp nhưng không mở hoặc làm lại theo cách cũ.
3. Câu thứ nhất là hành vi kèm mức hỗ trợ có thể kiểm tra trong nhật ký; câu thứ hai là cách hiểu về động cơ. Nhiều lần nhắc có thể phản ánh khó xuất tệp hoặc thiếu tin tưởng, nên cần tìm nguyên nhân thay vì gộp quan sát thành kết luận nhu cầu.
4. Chưa kiểm chứng khả năng hiểu giao diện, tự chuẩn bị đầu vào và xử lý ngoại lệ không có chuyên gia. Phần giá trị tạo bởi tư vấn có thể biến mất khi chuyển sang phần mềm, nên cần một thử nghiệm kế tiếp đúng bất định đó.
5. Chọn ngưỡng sau kết quả khiến nhóm dễ hợp thức hóa điều mình muốn tin và mất khả năng bị bác bỏ. Có thể ghi phát hiện mới rồi đặt tiêu chí cho vòng sau, nhưng phải báo kết quả vòng hiện tại theo tiêu chí đã chốt.
6. Lưu toàn bộ phút hỗ trợ, phần vượt và lý do, gắn nhãn ca được hỗ trợ đặc biệt. Sự hài lòng vẫn là quan sát có ích nhưng không chứng minh quy trình chuẩn tạo cùng giá trị trong trần công sức; cần thử điều chỉnh phạm vi hoặc mức hỗ trợ ở vòng riêng.

</details>

## Checklist nghiệm thu

- [ ] Giả định ghi rõ phân khúc, tình huống kích hoạt, hành vi quan sát và điều có thể bác bỏ.
- [ ] Lời mời công khai phần phục vụ thủ công, đầu vào/đầu ra, thời hạn, giá và xác nhận riêng cho lần trả phí.
- [ ] Tiêu chí tuyển bảo đảm có kỳ công việc thật trong thời gian thử; nguồn tuyển được ghi để nhận diện thiên lệch.
- [ ] Phạm vi dữ liệu tối thiểu, quyền xem, thời điểm xóa và cách rút lui được thông báo, đồng ý trước khi nhận tệp.
- [ ] Luồng phục vụ có người chịu trách nhiệm, rà soát chất lượng và nhánh tạm dừng cho đầu vào sai hoặc dữ liệu ngoài phạm vi.
- [ ] Nhật ký phân biệt quan sát/lời giải thích/diễn giải; ghi mọi lần nhắc, hỗ trợ đặc biệt, phút xử lý và sửa lỗi.
- [ ] Mỗi tỷ lệ có số tuyệt đối, tử số, mẫu số và kỳ theo dõi; ca chưa đủ kỳ được báo riêng, không biến mất khỏi trạng thái đợt thử.
- [ ] Định nghĩa sử dụng đầu ra có bước công việc cụ thể và quy tắc đã chốt cho kết quả không có chênh lệch.
- [ ] Ngưỡng học hỏi, trần công sức và điều kiện dừng an toàn được ghi trước; báo riêng khi đổi phiên bản quy trình hoặc giá.
- [ ] Kết luận tách tín hiệu trả tiền khỏi kinh tế đơn vị, nêu điều chưa kiểm chứng và chọn bước thử tiếp có giới hạn.

## Kết luận

Concierge đặt người làm sản phẩm vào nơi giá trị thật được tạo ra: giữa đầu vào chưa hoàn hảo, nhu cầu có thời điểm và những quyết định người dùng phải đưa ra. Phục vụ thủ công giúp nhìn rõ công việc và ngoại lệ trước khi cố định chúng thành phần mềm.

Giá trị học được chỉ đáng tin khi nhóm minh bạch về cách phục vụ, ghi cả công sức lẫn hành vi, giữ người bỏ cuộc trong bức tranh phân tích và giới hạn kết luận theo điều kiện đã thử. Mục tiêu không phải chứng minh có thể chiều lòng một vài khách hàng, mà là tìm ra lời hứa sản phẩm đáng giữ lại và giả định tiếp theo cần kiểm chứng.

## Tài liệu tham khảo

1. [Strategyzer — Testing Business Ideas: Book Summary and Key Takeaways](https://www.strategyzer.com/library/testing-business-ideas-book-summary): Tra cứu concierge trong kiểm chứng giao dịch cốt lõi và cách giảm bất định trước khi xây giải pháp; không dùng số liệu minh họa trong bài học như dữ liệu của nguồn này.
2. [Strategyzer — Validate Your Ideas with the Test Card](https://www.strategyzer.com/library/validate-your-ideas-with-the-test-card): Tra cứu bốn phần giả định, cách thử, chỉ số và ngưỡng quyết định để viết thẻ trước khi phục vụ.
3. [GOV.UK Service Manual — Getting informed consent for user research](https://www.gov.uk/service-manual/user-research/getting-users-consent-for-research): Tra cứu cách thông tin cho người tham gia về hoạt động, dữ liệu, sử dụng kết quả và quyền rút lui; đây là hướng dẫn nghiên cứu, không phải kết luận pháp lý cho mọi thị trường.
4. [GOV.UK Service Manual — Taking notes and recording user research sessions](https://www.gov.uk/service-manual/user-research/taking-notes-and-recording-user-research-sessions): Tra cứu cách ghi điều quan sát được thay vì diễn giải và bảo vệ thông tin trong nhật ký hoặc bản ghi buổi nghiên cứu.
