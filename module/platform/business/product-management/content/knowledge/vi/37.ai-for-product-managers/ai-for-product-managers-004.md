# Dùng AI phác thảo các phương án giải pháp rồi tách giả định mới khỏi sự kiện đã xác nhận

> **Trọng tâm bài học:** dùng AI để mở rộng các phương án giải pháp và chỉ ra giả định mới mà mỗi phương án tạo ra. **Nguyên tắc cốt lõi:** giữ nguồn bằng chứng tách khỏi suy luận, giả định và đề xuất; chỉ cập nhật kết luận khi có bằng chứng phù hợp, không vì đầu ra AI nghe thuyết phục.

AI có thể giúp Product Manager mở rộng không gian giải pháp, nhưng một bản mô tả trôi chảy dễ làm ý tưởng chưa kiểm chứng trông giống kết luận nghiên cứu. Công việc của PM là giữ được đường nối từ vấn đề, bằng chứng, phương án đến phép kiểm chứng và quyết định. Bài học này dùng tình huống giả lập Hành Trình Sao để thực hành đường nối đó, không coi đầu ra AI là kết quả nghiên cứu hay quyết định triển khai.

## Mục tiêu học tập

- Thiết kế đầu vào AI có giới hạn dữ liệu và yêu cầu nhiều phương án thực sự khác nhau.
- Phân biệt sự kiện, bằng chứng, suy luận, giả định và đề xuất trong cùng một bản phác thảo.
- Liệt kê những giả định mới do chính phương án giải pháp tạo ra và truy nguyên chúng về lựa chọn thiết kế.
- Chọn giả định cần kiểm tra trước và viết cách kiểm tra không làm gián đoạn người dùng một cách không cần thiết.
- Bàn giao bản phác thảo có nguồn, điều kiện chấp nhận dự kiến và điểm cần con người phê duyệt.

## 1. Năm nhãn để ý tưởng không biến thành “sự thật”

Trong bài này, mỗi nhận định quan trọng được gắn một trong năm nhãn. Nhãn nói về trạng thái hiểu biết, không phải mức độ hấp dẫn của câu chữ.

| Nhãn | Ý nghĩa | Ví dụ trong bài | Điều không được suy rộng |
|---|---|---|---|
| **[SK] Sự kiện đã xác định** | Quy tắc hoặc thông tin có nguồn rõ ràng trong phạm vi tình huống | Theo đề bài, mỗi tài khoản đủ điều kiện chỉ nhận Q01 một lần trong mùa M01, trị giá 100 vàng | Đây là quy tắc của tình huống, chưa chứng minh mọi lần thực thi đều đúng |
| **[BC] Bằng chứng** | Điều có thể truy lại: câu gốc, bản ghi quan sát hoặc dữ liệu trong phạm vi được phép | PV02 nói: “Tôi muốn xem số vàng đã cộng trước khi thoát màn.” | Câu nói này không xác nhận số vàng thực tế đã được cộng hay người đó muốn hộp thoại |
| **[SL] Suy luận** | Cách giải thích từ bằng chứng, có thể có cách giải thích khác | Từ PV01, có thể suy luận trạng thái của nút chưa giúp người đó hiểu việc nhận đã hoàn tất hay chưa | Chưa biết vấn đề nằm ở chữ, màu, thời điểm cập nhật hay một thành phần khác |
| **[GT] Giả định** | Điều chưa được xác nhận nhưng phương án hoặc quyết định đang dựa vào | Một xác nhận ngay trong màn chơi sẽ được nhận ra mà không cản trở trận tiếp theo | Chưa có thử nghiệm nguyên mẫu trong dữ liệu được giao |
| **[DX] Đề xuất** | Hành động, phương án hoặc lựa chọn sẽ cân nhắc thực hiện | Thử một vùng trạng thái không chặn thao tác và một chỗ tra cứu lần nhận gần nhất | Chưa phải phạm vi đã được duyệt hay tính năng đã triển khai |

Một câu có nhiều mệnh đề nên tách thành nhiều dòng thay vì gắn một nhãn chung:

> “PV02 muốn xem vàng nên hộp thoại bắt buộc sẽ tăng tỷ lệ hoàn thành.”

Có thể viết lại thành:

1. **[BC, PV02]** Người trả lời muốn xem số vàng đã cộng trước khi thoát màn.
2. **[SL, từ PV02]** Người này cần một cách kiểm tra kết quả tại thời điểm đó.
3. **[DX]** Hộp thoại là một phương án có thể đưa ra so sánh, không phải yêu cầu đã được người trả lời nêu.
4. **[GT]** Hộp thoại sẽ cải thiện tỷ lệ hoàn thành. Hiện chưa có số liệu kiểm chứng; phương án này còn có nguy cơ xung đột với mong muốn không phải đóng thêm hộp thoại của PV03.

### Khi nào được đổi nhãn?

Không đổi một giả định thành sự kiện chỉ vì AI lặp lại nó, hai bản tóm tắt cùng nói như vậy, hoặc PM thấy hợp lý. Một lần kiểm tra phải tạo ra bằng chứng có thể xem lại, kèm điều kiện kiểm tra. Sau đó cập nhật nhận định trong đúng phạm vi bằng chứng mới.

Ví dụ minh họa, **chưa diễn ra trong tình huống**: nếu một người thử nguyên mẫu nhận ra xác nhận không chặn màn, bạn chỉ có bằng chứng về người thử đó, nguyên mẫu đó và nhiệm vụ đó. Bạn chưa có căn cứ viết “người dùng đều nhận ra trạng thái” hoặc “phương án làm tăng giữ chân”.

## 2. Khoanh nguồn trước khi nhờ AI sinh phương án

### 2.1. Tình huống và giới hạn

**[SK, đề bài]** Hành Trình Sao đang thử cách hiển thị trạng thái sau khi mất phản hồi. Trong mùa M01, mỗi tài khoản đủ điều kiện chỉ nhận Q01 một lần, trị giá 100 vàng. Toàn bộ dữ liệu của ca thực hành là giả lập.

Nguồn phỏng vấn gồm năm câu đã ẩn danh:

| Mã | Câu gốc | Cách sử dụng đúng |
|---|---|---|
| PV01 | “Tôi thấy nút vẫn sáng nên tưởng mình chưa nhận được.” | Bằng chứng về cách người trả lời diễn giải giao diện, không phải bằng chứng chưa cấp thưởng |
| PV02 | “Tôi muốn xem số vàng đã cộng trước khi thoát màn.” | Bằng chứng về nhu cầu kiểm tra kết quả trước khi rời màn, không xác định sẵn kiểu giao diện |
| PV03 | “Tôi muốn vào trận kế tiếp ngay, đừng bắt tôi đóng thêm một hộp thoại.” | Bằng chứng về mong muốn tiếp tục chơi và phản đối thêm một thao tác đóng hộp thoại trong hoàn cảnh đó |
| PV04 | “Tôi cần chỗ xem lại lần nhận gần nhất.” | Bằng chứng về nhu cầu tra cứu lại, không tự quy định phải xây một trang lịch sử đầy đủ |
| PV05 | “Tôi nghe thấy chữ đang chờ, sau đó chẳng nghe gì nữa.” | Bằng chứng về trải nghiệm nghe trạng thái, cần giữ trong phạm vi kiểm tra khả năng tiếp cận |

**Ranh giới đầu vào AI:** chỉ các câu đã ẩn danh và mã PV được phép dùng để thử công cụ AI. Không đưa tên, địa chỉ liên hệ, bản ghi âm, mã tài khoản hay dữ liệu giao dịch vào prompt. Trong bài này, các prompt mẫu chỉ chứa năm câu PV cùng chỉ dẫn xử lý. Thông tin quy tắc sản phẩm, hồ sơ kiểm tra riêng và phần tự đối chiếu dành cho người học không được ghép vào đầu vào thử công cụ.

### 2.2. Hồ sơ chỉ dành cho người rà soát

**[BC, GD01, chỉ người rà soát giữ]** Hai yêu cầu cho cùng Q01 trong dữ liệu thử P01 trỏ tới một bút toán cộng 100 vàng. Không có khóa nối người trả lời phỏng vấn với P01.

Người rà soát dùng GD01 để kiểm tra nhận định về giao dịch, không đưa GD01 cho công cụ AI trong ca này. Bằng chứng đó không cho phép gán P01 cho PV01, không xác nhận cộng hai lần, cũng không chứng minh toàn bộ hệ thống không bao giờ cộng trùng. “Có hai yêu cầu” và “có hai lần cấp thưởng” là hai nhận định khác nhau.

Sự tách nguồn này có hai lợi ích: tránh gửi dữ liệu ngoài phạm vi cho phép và buộc người rà soát tự kiểm tra những kết luận vượt khỏi phỏng vấn. Không yêu cầu AI suy đoán nội dung hồ sơ mà nó không được nhận.

### 2.3. Đặt vấn đề trung tính

Một cách đặt vấn đề cho **con người rà soát** là:

> **[SL, từ PV01–PV05]** Cần kiểm tra cách giúp người chơi hiểu và tra cứu trạng thái nhận thưởng, kể cả khi phản hồi bị gián đoạn hoặc họ dùng trình đọc màn hình, đồng thời không ép người muốn tiếp tục chơi phải đóng thêm một hộp thoại.

Đây là tổng hợp nhu cầu từ mẫu, chưa phải kết luận đại diện cho toàn bộ người chơi. Nó giữ được khác biệt giữa PV02 và PV03 thay vì xóa khác biệt bằng câu “mọi người muốn một hộp thoại”. Với AI, dùng trực tiếp các câu PV trong prompt ở mục 4, không gửi thêm hồ sơ nội bộ để “làm giàu ngữ cảnh”.

## 3. Quy trình phác thảo: mở rộng trước, kiểm tra ngay sau đó

```mermaid
flowchart TD
    A["Con người khoanh quyết định và quyền dùng nguồn"] --> B["Chỉ mã PV và câu đã ẩn danh vào đầu vào AI"]
    B --> C["AI phác thảo các phương án khác cơ chế"]
    C --> D["Người rà soát đối chiếu từng nhận định với câu gốc"]
    D --> E{"Có nhận định không có nguồn?"}
    E -->|Có| F["Bác bỏ hoặc đổi thành suy luận, giả định, đề xuất"]
    F --> D
    E -->|Không| G["Ghi giả định mới và phép kiểm tra có thể bác bỏ"]
    G --> H["Chuẩn bị PRD nháp và điều kiện chấp nhận"]
    H --> I["PM duyệt phạm vi và phân tích xác nhận phép đo"]
    I --> J["Thực hiện kiểm tra được duyệt rồi cập nhật bằng chứng"]
    J --> G
```

Sơ đồ là quy trình đề xuất, không phải nhật ký các bước đã diễn ra. Hồ sơ GD01 được người rà soát đối chiếu riêng; không đi theo nhánh đầu vào AI. Việc không tìm thấy nhận định sai ở một lượt rà soát cũng không biến giả định thành sự kiện.

### Bước 1: Xác định quyết định cần hỗ trợ

Ví dụ: “Đội sản phẩm nên đưa những phương án hiển thị và tra cứu trạng thái nào vào thử nghiệm nguyên mẫu?” Đây là quyết định về bước học tiếp theo, chưa phải quyết định phát hành.

Nếu yêu cầu chỉ là “hãy viết giải pháp tốt nhất”, AI có thể bỏ qua phương án ít cầu kỳ hoặc trình bày một lựa chọn như thể đã có bằng chứng thắng. Yêu cầu tạo các phương án có cơ chế khác nhau, mỗi phương án có điểm mạnh, điểm yếu và điều cần học.

### Bước 2: Đặt hàng rào do con người giữ

Trong ca Q01, PM giữ riêng các yêu cầu không được đổi lấy tiện lợi giao diện:

- **[SK, quy tắc đề bài]** Cấp đúng quyền lợi một lần cho tài khoản đủ điều kiện trong phạm vi mùa đã nêu.
- **[DX, điều kiện thiết kế dự kiến]** Không hiển thị “đã nhận” chỉ vì người dùng đã nhấn nút hoặc vì giao diện hết thời gian chờ.
- **[DX, điều kiện rà soát]** Không loại bỏ thông báo trạng thái cho trình đọc màn hình chỉ vì có một ý kiến PV05 trong mẫu.
- **[DX, định hướng thử]** Ưu tiên khảo sát xác nhận không chặn thao tác và khả năng tra cứu lại; tính hiệu quả của từng cách vẫn phải kiểm tra.

Phân biệt rõ hàng rào với giả định: quy tắc cấp thưởng là ràng buộc của tình huống; “một dòng xác nhận đủ rõ” là giả định thiết kế. AI không được dùng một ý tưởng giao diện để thay đổi quy tắc cấp thưởng.

### Bước 3: Sinh phương án theo các chiều khác nhau

Có thể yêu cầu biến thể theo:

- **Thời điểm:** ngay trong luồng hiện tại, khi người dùng chủ động xem lại, hoặc phối hợp cả hai.
- **Mức độ gián đoạn:** không chặn thao tác; chỉ yêu cầu hành động khi thực sự cần người dùng quyết định.
- **Khả năng khôi phục thông tin:** kết quả biến mất sau một lúc hay có nơi xem lại.
- **Cách diễn đạt trạng thái:** chưa xác định, đang kiểm tra, đã xác nhận; tránh gộp trạng thái chưa biết thành thất bại.
- **Khả năng tiếp cận:** không chỉ nhìn thấy mà còn nhận được thay đổi trạng thái bằng cách sử dụng tương ứng.

Không coi ba màu nút là ba giải pháp khác nhau nếu chúng dùng cùng một cơ chế và cùng một giả định cốt lõi.

### Bước 4: Bắt phương án “khai báo” điều nó cần tin

Với mỗi phương án, hỏi:

1. Người dùng phải nhận ra, hiểu và làm được điều gì thì phương án mới có ích?
2. Hệ thống phải cung cấp thông tin nào, đủ tin cậy và đủ kịp thời đến mức nào?
3. Tổ chức phải có dữ liệu, năng lực triển khai hoặc người vận hành nào?
4. Điều nào trong các câu trả lời trên có nguồn? Điều nào mới xuất hiện khi chọn phương án này?

Ví dụ, xây chỗ tra cứu lại tạo thêm **[GT]** người dùng sẽ tìm thấy nó và **[GT]** có nguồn dữ liệu phù hợp để hiển thị lần nhận gần nhất. Các giả định này không có sẵn trong câu nói của PV04.

### Bước 5: Chọn phép kiểm tra nhỏ nhất có thể làm thay đổi quyết định

Một nguyên mẫu có thể giúp kiểm tra khả năng nhận ra trạng thái. Nó không chứng minh cơ chế cấp thưởng đúng. Một bảng đối chiếu giao dịch có thể giúp kiểm tra việc cấp thưởng trong phạm vi dữ liệu đó. Nó không chứng minh người dùng hiểu màn hình.

Ghép câu hỏi với đúng loại bằng chứng trước khi chọn công cụ. Đừng yêu cầu AI “xác nhận tính khả thi” rồi dùng câu trả lời thay cho việc kỹ thuật kiểm tra nguồn trạng thái thực tế.

### Bước 6: Chốt hướng thử, không chốt kết quả tưởng tượng

Đầu ra phù hợp là: phương án nào được đưa vào thử, giả định nào chưa biết, bằng chứng nào cần thu, ai rà soát và quyết định nào đang chờ. Nếu chưa có phiên thử nào, ghi thẳng “chưa kiểm chứng”; không điền kết quả dự kiến vào cột kết quả thực tế.

## 4. Prompt mẫu với đầu vào chỉ gồm các câu PV được phép

Prompt dưới đây là mẫu để người học tự thử sau khi bảo đảm công cụ đáp ứng quy định dữ liệu của tổ chức. Bài học không mô tả một lần gọi AI đã thực hiện.

```text
Bạn hỗ trợ phác thảo phương án sản phẩm. Dữ liệu nguồn được phép dùng
chỉ là năm mã và các câu đã ẩn danh dưới đây. Không suy đoán danh tính,
không ghép người trả lời với dữ liệu ngoài nguồn, không bịa số liệu.

PV01: “Tôi thấy nút vẫn sáng nên tưởng mình chưa nhận được.”
PV02: “Tôi muốn xem số vàng đã cộng trước khi thoát màn.”
PV03: “Tôi muốn vào trận kế tiếp ngay, đừng bắt tôi đóng thêm một hộp thoại.”
PV04: “Tôi cần chỗ xem lại lần nhận gần nhất.”
PV05: “Tôi nghe thấy chữ đang chờ, sau đó chẳng nghe gì nữa.”

Hãy làm lần lượt:
1. Trích nhu cầu và dẫn mã nguồn cho từng ý. Không gọi một cách hiển thị
   cụ thể là yêu cầu đã xác nhận nếu câu gốc không nói như vậy.
2. Phác thảo ba phương án khác nhau về cơ chế hiển thị hoặc tra cứu.
   Cân nhắc xác nhận không chặn thao tác và việc xem lại thông tin.
3. Với mỗi phương án, tách các dòng:
   [BC] câu gốc kèm mã; [SL] diễn giải; [GT] điều chưa biết;
   [DX] cách thiết kế hoặc cách kiểm tra được đề xuất.
4. Nêu nguồn cho mọi nhận định về người trả lời. Ghi “không có nguồn”
   nếu không tìm thấy; không tạo trích dẫn mới trong dấu ngoặc kép.
5. Giữ sự khác biệt giữa PV02 và PV03. Không viết có sự đồng thuận của
   cả mẫu hoặc của toàn bộ người dùng khi nguồn không đủ cho kết luận đó.
6. Với mỗi giả định, nêu cách thu bằng chứng có thể bác bỏ nó và điều gì
   sẽ thay đổi trong quyết định nếu nó sai. Không tự viết kết quả kiểm tra.
7. Giữ PV05 trong phạm vi kiểm tra trạng thái. Không đề xuất bỏ hỗ trợ
   tiếp cận chỉ vì số người nhắc tới ít.

Đầu ra là bản phác thảo để con người rà soát, không phải PRD đã duyệt.
```

Sau khi nhận đầu ra, người rà soát thực hiện đối chiếu với câu gốc. Một prompt có yêu cầu dẫn nguồn không bảo đảm AI sẽ dẫn đúng nguồn. Kiểm tra cả việc câu gốc có tồn tại và việc câu đó có thực sự hỗ trợ kết luận.

Nếu muốn yêu cầu vòng tiếp theo, tiếp tục dùng các câu PV được phép và chỉ dẫn xử lý. Không dán GD01, mã tài khoản hoặc nhật ký giao dịch vào cuộc trò chuyện để nhờ công cụ tự giải quyết mâu thuẫn.

## 5. Ba phương án minh họa và giả định mới của từng phương án

Các phương án dưới đây là **[DX] bản phác thảo do bài học đưa ra**, không phải đầu ra AI đã quan sát, không phải yêu cầu đã được duyệt. Chúng có thể cùng tồn tại hoặc bị loại sau kiểm chứng. Để học cách tách giả định, trước hết so sánh chúng theo cơ chế chính.

### Phương án A: Xác nhận không chặn thao tác trong màn hiện tại

**[DX]** Khi có trạng thái đủ tin cậy, hiển thị kết quả ngay trong màn hiện tại bằng vùng trạng thái phù hợp; không bắt người chơi đóng một hộp thoại chỉ để tiếp tục. Khi chưa biết kết quả, biểu đạt sự chưa xác định thay vì khẳng định thất bại hoặc thành công.

- **[BC]** PV02 muốn xem số vàng đã cộng trước khi thoát màn; PV03 không muốn thêm hộp thoại; PV01 mô tả việc diễn giải nút vẫn sáng.
- **[SL]** Một cơ chế xác nhận trong luồng hiện tại có thể dung hòa nhu cầu xem kết quả và nhu cầu tiếp tục chơi của các ý kiến này.
- **[GT-A1]** Người dùng nhận ra xác nhận mà không cần hộp thoại bắt buộc.
- **[GT-A2]** Thông tin vẫn đủ để phân biệt đã nhận, đang kiểm tra và chưa xác định sau khi mất phản hồi.
- **[GT-A3]** Người dùng trình đọc màn hình nhận biết được thay đổi trạng thái trong bản ứng dụng.
- **[DX] Kiểm tra:** dùng nguyên mẫu cho nhiệm vụ hiểu trạng thái và tiếp tục chơi; ghi hành động đầu tiên khi phản hồi bị mất, không gợi ý họ nhìn vào vùng trạng thái. Kiểm tra phần đọc trạng thái trên bản ứng dụng, không dùng nguyên mẫu tĩnh làm bằng chứng đã đạt khả năng tiếp cận.

**Điểm dễ nhầm:** “không chặn” không đồng nghĩa “thoáng hiện rồi mất”. Thời gian tồn tại và cách xem lại là quyết định thiết kế còn cần kiểm tra. Cũng không được suy ra rằng có tín hiệu nhìn thấy thì tín hiệu nghe chắc chắn hoạt động.

### Phương án B: Chỗ xem lại lần nhận gần nhất

**[DX]** Cung cấp đường vào dễ tìm để xem lần nhận gần nhất và trạng thái tương ứng, đặc biệt khi người dùng quay lại sau gián đoạn. Không tự mở rộng thành toàn bộ hệ thống lịch sử giao dịch nếu vấn đề đang thử chưa cần đến.

- **[BC]** PV04 muốn có chỗ xem lại lần nhận gần nhất.
- **[SL]** Thông tin có thể tìm lại sau khi rời màn có thể giúp giải quyết phần nhu cầu mà xác nhận tại thời điểm nhận không bao phủ.
- **[GT-B1]** Người dùng biết bắt đầu tìm ở đâu mà không cần hướng dẫn.
- **[GT-B2]** Nguồn dữ liệu có thể trả về thông tin đúng cho phạm vi lần nhận cần hiển thị.
- **[GT-B3]** Cách trình bày giúp người dùng phân biệt lần nhận cũ với trạng thái mới đang chờ xác định.
- **[DX] Kiểm tra:** yêu cầu người thử kiểm tra lần nhận sau một tình huống gián đoạn được mô phỏng; quan sát đường họ chọn và cách họ giải thích thông tin. Nhờ người phụ trách kỹ thuật xác minh riêng khả năng lấy trạng thái từ nguồn tin cậy, không cung cấp hồ sơ giao dịch cho công cụ AI ngoài phạm vi.

**Điểm dễ nhầm:** một ý kiến muốn xem lại không chứng minh mọi người sẽ chủ động mở lịch sử. Nếu chỉ làm chỗ tra cứu, nhu cầu xem ngay trước khi thoát màn của PV02 có thể vẫn chưa được giải quyết.

### Phương án C: Phối hợp xác nhận trong màn và tra cứu lại

**[DX]** Dùng xác nhận không chặn thao tác trong luồng hiện tại, đồng thời duy trì một đường xem lại. Hai nơi cùng diễn đạt một trạng thái từ nguồn được xác minh; không để mỗi nơi tự suy đoán kết quả khác nhau.

- **[BC]** PV02 và PV04 đưa ra hai nhu cầu ở các thời điểm khác nhau; PV03 là lý do phải lưu ý mức độ gián đoạn. PV05 vẫn cần được kiểm tra ở các nơi có thay đổi trạng thái liên quan.
- **[SL]** Phối hợp hai điểm chạm có thể bao phủ cả việc xem ngay và việc quay lại sau gián đoạn.
- **[GT-C1]** Giá trị bổ sung của hai điểm chạm đủ lớn so với công sức và độ phức tạp mới.
- **[GT-C2]** Hai điểm chạm trình bày nhất quán khi phản hồi chậm, mở lại ứng dụng hoặc dữ liệu chưa cập nhật.
- **[GT-C3]** Thông tin lặp lại không khiến người dùng nghĩ rằng vừa nhận thêm một lần nữa.
- **[DX] Kiểm tra:** so sánh nhiệm vụ xem ngay và nhiệm vụ quay lại trên nguyên mẫu; sau đó kiểm tra tính nhất quán của trạng thái trên bản ứng dụng. Hỏi người thử giải thích điều họ hiểu, không hỏi dẫn dắt “bạn thấy rõ hơn đúng không?”.

**Điểm dễ nhầm:** phương án bao phủ nhiều tình huống hơn trên giấy chưa chắc là lựa chọn tốt hơn. Nó thêm chi phí và giả định cần kiểm tra, không tự động có giá trị cao hơn A hoặc B.

### So sánh để chọn điều cần học

| Tiêu chí | A: Trong màn hiện tại | B: Xem lại | C: Kết hợp |
|---|---|---|---|
| Cơ chế chính | Nhận biết kết quả tại thời điểm đang thao tác | Chủ động tra cứu sau đó | Cả hai thời điểm |
| Nhu cầu có nguồn gần nhất | PV01, PV02, PV03 | PV04 | PV02, PV04; giữ ràng buộc từ PV03 |
| Rủi ro giả định nổi bật | Không nhận ra tín hiệu không chặn | Không tìm thấy đường tra cứu | Không nhất quán hoặc tưởng có hai lần nhận |
| Kiểm tra cần có với PV05 | Nhận biết thay đổi trạng thái | Đọc được trạng thái khi tra cứu và khi nó thay đổi | Kiểm tra các luồng tương ứng ở cả hai nơi |
| Điều chưa được phép kết luận | “Tăng tỷ lệ hoàn thành” | “Giảm mọi yêu cầu hỗ trợ” | “Tốt nhất cho toàn bộ người chơi” |

Cả ba phương án đều chưa được chấm điểm giá trị dựa trên kết quả thực nghiệm. Nếu sau này dùng một công thức ưu tiên, các ước tính đầu vào phải có nguồn hoặc gắn nhãn giả định riêng; không để văn phong chắc chắn của AI làm tăng độ tin cậy trên bảng chấm điểm.

## 6. Biến danh sách giả định thành kế hoạch học

Một sổ giả định hữu ích có ít nhất: mã, phát biểu có thể kiểm tra, nguồn làm nảy sinh, điều xảy ra nếu sai, cách kiểm tra và trạng thái bằng chứng. Không đặt “xác nhận với người dùng” làm một việc chung không có câu hỏi cụ thể.

| Mã | Giả định chưa xác nhận | Nếu sai thì ảnh hưởng gì? | Phép kiểm tra đề xuất | Dấu hiệu cần đổi phương án |
|---|---|---|---|---|
| GT-A1 | Người thử nhận ra xác nhận không chặn mà vẫn có thể tiếp tục chơi | A có thể không giải quyết nhầm lẫn của PV01 hoặc nhu cầu xem của PV02 | Nhiệm vụ nguyên mẫu, quan sát không gợi ý và hỏi người thử diễn giải trạng thái | Tiếp tục nhấn vì nghĩ chưa nhận, hoặc không tìm thấy thông tin cần kiểm tra |
| GT-B1 | Người thử tìm được chỗ xem lại sau gián đoạn | B không thực sự cung cấp sự yên tâm dù có đủ dữ liệu | Nhiệm vụ tìm lần nhận gần nhất từ điểm bắt đầu phù hợp | Phải được chỉ chỗ mới hoàn thành; cân nhắc lại đường vào thay vì kết luận họ không cần tra cứu |
| GT-C2 | Hai nơi hiển thị nhất quán khi phản hồi chậm | C có thể tạo thêm nhầm lẫn | Kiểm tra trạng thái tương ứng trên bản ứng dụng ở các tình huống đã thống nhất với đội kỹ thuật | Hai nơi mô tả các kết quả không tương thích cho cùng một lần nhận |
| GT-A3 | Thay đổi trạng thái đến được người dùng trình đọc màn hình | Có nhóm người không nhận được kết quả dù màn hình đã đổi | Kiểm thử thực tế phần đọc trạng thái trên bản ứng dụng | Trạng thái mới không được nhận biết hoặc việc thông báo làm gián đoạn tác vụ không hợp lý |

Các dấu hiệu trên là **tiêu chí xem xét đề xuất**, không phải kết quả đã quan sát. Trước phiên kiểm tra cần thống nhất nhiệm vụ, cách ghi nhận, tiêu chí quyết định và phạm vi người thử. Không đặt một ngưỡng số tùy ý rồi gọi là chuẩn ngành.

### Ưu tiên kiểm tra thế nào?

Xem đồng thời mức ảnh hưởng nếu giả định sai, độ thiếu bằng chứng và chi phí học được điều có ích. Một giả định có thể làm phương án mất tác dụng nên được kiểm tra sớm. Tính đúng của cấp thưởng và khả năng tiếp cận không được hạ ưu tiên chỉ vì ít người nhắc tới.

Có thể tách ba luồng kiểm tra:

- **Nhu cầu và cách hiểu:** người thử muốn biết gì, tìm ở đâu, diễn giải trạng thái thế nào. Dùng bằng chứng nghiên cứu hoặc thử nguyên mẫu phù hợp.
- **Tính khả thi và đúng đắn:** lấy trạng thái từ đâu, xử lý chưa xác định ra sao, nhấn lại có giữ quy tắc cấp thưởng không. Do người có trách nhiệm kỹ thuật kiểm tra; phát biểu của AI chưa xác minh được luồng này.
- **Tác động sản phẩm:** thay đổi có giúp đạt kết quả mong muốn trong sử dụng thực hay không. Cần thiết kế phép đo và dữ liệu sau này, không suy từ một phiên nguyên mẫu.

Đừng biến mọi câu hỏi thành một thử nghiệm lớn. Nếu chưa biết người dùng có tìm thấy đường xem lại hay không, một phép thử nhiệm vụ có thể giúp sửa nguyên mẫu trước khi đầu tư triển khai. Tuy vậy, một phép thử nhỏ cũng không thay thế kiểm chứng rộng hơn khi quyết định yêu cầu mức chắc chắn cao.

### Cách ghi sau kiểm tra

Trước khi thực hiện, để cột kết quả là **“Chưa kiểm tra”**. Sau khi có bằng chứng, ghi quan sát thực tế tách khỏi cách giải thích:

```text
Mã giả định: điền mã của giả định được chọn
Phiên bản phương án và ngày kiểm tra: điền phiên bản; chưa ấn định ngày
Nhiệm vụ, điều kiện và phạm vi người thử: mô tả trước khi kiểm tra
Bằng chứng thu được, vị trí lưu nguồn được phép: Chưa kiểm tra
Diễn giải của người rà soát: Chưa có bằng chứng để diễn giải
Điều vẫn chưa biết: liệt kê các câu hỏi còn mở
Quyết định đề xuất: giữ / sửa / bỏ / cần kiểm tra thêm sau khi có bằng chứng
Người có thẩm quyền quyết định và trạng thái duyệt: ghi vai trò; chưa duyệt
```

Đây là mẫu trống, không phải biên bản một phiên đã diễn ra. Khi kết quả trái mong đợi, giữ lại để thay đổi phương án; không chỉ ghi những quan sát ủng hộ ý tưởng ban đầu.

## 7. Sản phẩm mẫu: hồ sơ phác thảo Q01 đầu-cuối

Bản PRD do AI đề xuất trong hồ sơ chỉ ghi: “Khi thành công thì hiện hộp thoại, mục tiêu là phản hồi nhanh hơn.” Nó thiếu định nghĩa thành công, nguồn trạng thái, hành vi khi chưa biết kết quả và cách đo “nhanh hơn”. Nó còn chốt hộp thoại trước khi đối chiếu PV03.

Một trích đoạn thay thế có thể như dưới đây. Mọi lựa chọn thiết kế vẫn là **[DX]**, cần PM duyệt phạm vi và người phụ trách phân tích xác nhận phép đo trước khi bàn giao phát triển.

**Đầu vào và đường đi:** người học đối chiếu năm câu PV ở mục 2, dùng prompt PV-only ở mục 4 để yêu cầu phương án; mục 5 minh họa A/B/C do bài học xây dựng, không khẳng định công cụ đã thực sự sinh chúng. Người rà soát lập sổ giả định ở mục 6 và chọn một bước học trước khi đầu tư xây dựng. Sản phẩm đầu ra dưới đây là một hồ sơ nháp hoàn chỉnh để thảo luận: nguồn, phương án, giả định, kế hoạch kiểm tra, quy tắc, điều kiện chấp nhận và cổng duyệt; chưa phải giải pháp đã thắng.

### PRD nháp: xác nhận không chặn và khả năng xem lại

**Mã và phiên bản minh họa:** PRD-Q01 v0.1. **Trạng thái:** đề xuất chưa duyệt; chưa kiểm tra với người dùng, chưa kiểm thử ứng dụng. **Chủ quyết định theo hồ sơ:** Product Manager duyệt phạm vi; người phụ trách phân tích xác nhận phép đo. Chưa có tên cá nhân hoặc ngày duyệt.

**Vấn đề và nguồn:** PV01 nêu cách hiểu từ nút còn sáng; PV02 cần xem kết quả; PV03 muốn tiếp tục chơi không phải đóng thêm hộp thoại; PV04 cần xem lại; PV05 không nhận được tín hiệu nghe sau trạng thái chờ. Chưa có căn cứ kết luận tần suất ngoài mẫu hoặc hiệu quả của phương án.

**Hướng thử đề xuất:** thử xác nhận không chặn trong màn hiện tại và đường tra cứu lại. Có thể thử tách từng phần trước để hiểu giá trị của mỗi phần, thay vì coi phương án kết hợp đã thắng.

**Quy tắc phải giữ:** theo đề bài, Q01 cấp một lần cho tài khoản đủ điều kiện trong mùa M01, trị giá 100 vàng. Cách hiển thị không làm thay đổi quyền nhận thưởng. Người rà soát giữ hồ sơ giao dịch riêng, không ghép mã PV với tài khoản.

**Điều kiện chấp nhận nháp để đội sản phẩm và kỹ thuật làm rõ:**

| Tình huống | Điều kiện chấp nhận dự kiến: Given → When → Then | Điểm phải xác minh trước nghiệm thu |
|---|---|---|
| Kết quả đã được nguồn tin cậy xác nhận | Given nguồn tin cậy xác nhận lần nhận Q01/M01; When màn hiện tại nhận trạng thái đó; Then hiển thị kết quả và thông tin đã xác minh, không buộc đóng hộp thoại để tiếp tục | Nguồn nào đủ thẩm quyền xác nhận, thông tin nào được phép hiển thị |
| Phản hồi bị mất, kết quả chưa xác định | Given chưa có kết quả tin cậy; When phản hồi bị mất; Then báo đang kiểm tra hoặc chưa xác định, không tự báo thành công hay báo chưa nhận | Cách lấy lại kết quả và trạng thái hiển thị trong khoảng chờ |
| Người chơi nhấn lại khi chưa biết kết quả | Given kết quả lần nhận Q01/M01 còn chưa xác định; When người chơi nhấn lại; Then không tạo thêm quyền nhận hay cấp thêm vàng vượt quy tắc một lần | Hành vi nhấn lại và kết quả cấp thưởng trên bản ứng dụng, không chỉ trên nguyên mẫu |
| Người chơi thoát rồi mở lại | Given người chơi rời màn trong lúc chưa biết kết quả; When mở lại và tra cứu; Then chỉ hiển thị kết quả đúng phạm vi lần nhận nếu xác minh được, nếu chưa thì giữ trạng thái chưa xác định, không lấy một lần cũ làm kết quả mới | Cách xác định lần nhận và cách xử lý khi chưa lấy được thông tin |
| Người chơi dùng trình đọc màn hình | Given đang nghe trạng thái chờ; When có kết quả mới đã xác minh; Then thay đổi trạng thái có thể được nhận biết bằng trình đọc màn hình và người chơi vẫn tiếp tục được tác vụ | Kiểm thử thực tế việc đọc và khả năng tiếp tục tác vụ trên bản ứng dụng |

Các dòng trên chưa mô tả một giao thức kỹ thuật cụ thể. Nếu chưa có nguồn trạng thái tin cậy hoặc chưa thống nhất các trạng thái, ghi đây là vấn đề cần làm rõ, không để AI tự điền một hành vi chắc chắn trong PRD.

**Chỉ số dự kiến:** đo riêng việc hiểu được trạng thái, việc tìm lại được thông tin và sự gián đoạn tác vụ. Với nhiệm vụ nguyên mẫu sau gián đoạn, đề xuất tỷ lệ tìm lại độc lập = số người tìm đúng thông tin lần nhận và diễn giải đúng mà không được chỉ đường / số người được giao nhiệm vụ trong phạm vi phiên đã định. Mỗi người chỉ tính một lần trong phép đo này; ghi riêng người chỉ hoàn thành sau hướng dẫn, người không hoàn thành và các phiên bị lỗi mô phỏng. Ghi cả hành động đầu tiên và việc có phải đóng thêm hộp thoại mới tiếp tục được hay không. Đây là đặc tả phép đo đề xuất, chưa có mẫu thử, kết quả, đường cơ sở hoặc ngưỡng mục tiêu. Người phụ trách phân tích phải xác nhận phạm vi mẫu, thời điểm bắt đầu/kết thúc nhiệm vụ và quy tắc xử lý phiên lỗi trước khi kết luận cải thiện. Không ghi một mức tăng phần trăm do AI tự ước đoán và không đồng nhất phép đo nguyên mẫu này với phễu sự kiện hay giữ chân trong dữ liệu sử dụng thực.

**Bước học đề xuất:** kiểm tra GT-B1 vì không tìm được đường vào sẽ làm phương án tra cứu mất tác dụng. Giao nhiệm vụ tìm lần nhận gần nhất sau gián đoạn mà không chỉ chỗ; ghi đường đi, hành động đầu tiên và lời giải thích trạng thái. Nếu chỉ hoàn thành sau hướng dẫn, sửa đường vào hoặc nội dung rồi kiểm tra lại, chưa kết luận nhu cầu PV04 không tồn tại. **Kết quả: Chưa kiểm tra.**

**Ngoài phạm vi nháp:** đổi giá trị Q01, đổi quyền nhận trong mùa, bắt buộc thêm hộp thoại cho mọi người, hoặc xây toàn bộ lịch sử giao dịch khi chưa có quyết định phạm vi tương ứng.

**Quyết định đang chờ:** chọn phương án và giả định để thử; xác minh tính khả thi; duyệt nội dung trạng thái, cách đo và điều kiện chấp nhận. Không ghi “đã duyệt” khi mới có bản phác thảo.

### Ba quyết định thiết kế và lý do

1. **Tách xem ngay khỏi xem lại:** PV02 và PV04 nêu nhu cầu ở hai thời điểm khác nhau. Đưa cả hai hướng vào hồ sơ giúp kiểm tra giá trị của từng phần, thay vì dùng một trang lịch sử để mặc nhiên giải quyết nhu cầu tại màn hiện tại.
2. **Không chốt hộp thoại bắt buộc:** giữ ý kiến PV03 cạnh PV02. Xác nhận không chặn là đề xuất có lý do, nhưng vẫn phải kiểm tra giả định người dùng nhận ra và diễn giải được nó.
3. **Đặc tả trạng thái chưa xác định và kiểm tra ứng dụng riêng:** mất phản hồi không chứng minh thất bại; bản vẽ không chứng minh cấp đúng thưởng hoặc đọc được trạng thái. Vì vậy điều kiện chấp nhận nháp phải bao phủ nhấn lại, mở lại và trình đọc màn hình, chờ nguồn trạng thái cùng kết quả kiểm thử thực tế.

**Nhánh ngoại lệ:** nếu bản ứng dụng chưa truy xuất được nguồn trạng thái tin cậy, hồ sơ không được sửa thành “hết chờ nghĩa là đã nhận”. Giữ trạng thái chưa xác định, ghi điểm cần đội kỹ thuật làm rõ và chưa nghiệm thu các điều kiện phụ thuộc nguồn đó. Nếu tín hiệu nhìn đã đổi nhưng trình đọc màn hình vẫn chỉ đọc “đang chờ”, ghi đó là vấn đề cần sửa và kiểm thử lại, không đóng hạng mục bằng ảnh chụp màn hình. Đây là quy tắc xử lý đề xuất, không phải lỗi đã được quan sát trên một bản ứng dụng mới.

### Nhật ký thay đổi và trách nhiệm

Khi chuyển sang tài liệu chung, giữ một bản ghi dễ tra cứu:

| Nội dung | Cách ghi đề xuất |
|---|---|
| Nguồn | Mã PV và câu gốc hoặc vị trí lưu nguồn được phép; hồ sơ kiểm tra riêng chỉ do người có quyền truy cập giữ |
| Phiên bản | Phiên bản PRD nháp, ngày chỉnh sửa và trạng thái chưa duyệt/đã duyệt thực tế |
| Phần AI gợi ý | Phương án, suy luận và giả định AI đưa ra, chưa trộn vào bằng chứng |
| Phần con người sửa | Nhận định bị loại, nguồn đối chiếu, lý do sửa, giả định còn mở |
| Chủ quyết định | PM duyệt phạm vi; người phụ trách phân tích xác nhận phép đo; ghi người rà soát liên quan theo phân công thực tế |
| Trạng thái triển khai | Chỉ có một nơi quản lý trạng thái giao việc; các tài liệu khác dẫn chiếu thay vì tạo trạng thái cạnh tranh |

Bài học chỉ mô tả cách tổ chức bản nháp, không tạo bảng, không gửi dữ liệu và không thay đổi công việc trong ứng dụng bên ngoài.

## Lỗi thường gặp và cách sửa

Bản tóm tắt AI trong hồ sơ có bốn nhận định cần bác bỏ hoặc sửa. Đây là bài rà soát bằng nguồn, không phải lời mời tiếp tục sử dụng các nhận định sai làm đầu vào AI.

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| “Cả năm người đều muốn xem hộp thoại bắt buộc”; đổi “cần xem kết quả” thành “cần hộp thoại” | Xóa khác biệt trong mẫu và đồng nhất nhu cầu với một giải pháp; PV03 còn nói không muốn đóng thêm hộp thoại | **[BC]** Giữ từng ý kiến riêng, đặt PV02 cạnh PV03. **[DX]** So sánh cách xác nhận không chặn và tra cứu; chưa kết luận hiệu quả hay sự đồng thuận |
| Gán cho PV02 câu “Tôi bị trừ mất vàng” | Trích dẫn sai không tồn tại trong nguồn có thể biến một nhu cầu kiểm tra thành sự cố tài chính giả | Đối chiếu từng chữ với nguồn PV02. Chỉ giữ câu gốc về mong muốn xem số vàng đã cộng trước khi thoát màn; diễn giải thì bỏ ngoặc kép và gắn nhãn phù hợp |
| Viết GD01 xác nhận cộng hai lần cho PV01 hoặc gửi GD01 cho AI để xác nhận | Không có khóa nối PV01 với P01; hai yêu cầu trỏ tới một bút toán, không phải hai lần cấp. Ghép hồ sơ còn vượt ranh giới dữ liệu | Người rà soát đối chiếu GD01 riêng; bác bỏ phép nối và kết luận cộng hai lần. Đầu vào thử công cụ chỉ giữ các mã PV cùng câu đã ẩn danh |
| Bỏ thông báo âm thanh vì “chỉ một người cần” | Đếm số ý kiến thay cho rà soát khả năng tiếp cận; có thể bỏ sót cách nhận biết trạng thái của PV05 | Giữ PV05 trong sổ nhu cầu và điều kiện chấp nhận; kiểm thử phần đọc trạng thái trên bản ứng dụng thay vì loại khỏi phạm vi |
| Thêm “giảm 30% nhấn lại”, “đa số người chơi bỏ cuộc”, “chỉ mất một ngày triển khai” | Không có nguồn cho các số liệu hoặc khẳng định này; điểm ưu tiên và kỳ vọng triển khai bị nâng độ chắc chắn giả | Xóa khỏi cột kết quả; nếu cần ước tính thì ghi **[GT]**, nguồn ước tính, phạm vi và cách xác minh. Không tự điền con số thay thế |
| Đổi “tưởng chưa nhận” thành “chưa cấp thưởng”; chốt nguyên nhân duy nhất là màu nút | Lẫn cảm nhận với kết quả hệ thống và suy luận với nguyên nhân đã xác nhận; đội có thể sửa sai chỗ | Giữ câu PV01 ở **[BC]**; ghi vấn đề diễn giải trạng thái ở **[SL]**. Liệt kê chữ, màu, thời điểm và thành phần khác là các khả năng cần kiểm tra, không tự kết luận giao dịch |
| Ghi “đã đạt khả năng tiếp cận” hoặc “đã tăng giữ chân” từ hình vẽ hay mô tả AI | Coi đề xuất và kiểm tra một lớp là bằng chứng cho lớp khác; một nguyên mẫu không xác minh cấp thưởng hay tác động sử dụng thực | Để kết quả là “Chưa kiểm tra”; tách kiểm tra nhiệm vụ, kiểm thử ứng dụng và phép đo sản phẩm. Chỉ ghi kết quả có nguồn cùng điều kiện, phiên bản và phạm vi |
| Chọn phương án lịch sử là “giải quyết xong”, hoặc chỉ xác nhận ngay rồi bỏ xem lại | Phương án che khoảng trống ở thời điểm khác; nhu cầu PV02 hoặc PV04 vẫn chưa được kiểm tra | Lập bảng nhu cầu × thời điểm × phương án như mục 5, ghi phần chưa bao phủ và giả định còn mở; thử phần còn thiếu thay vì tuyên bố phương án đầy đủ |

Khi gặp lỗi, sửa cả sổ nhận định, bản phác thảo và PRD liên quan. Nếu chỉ sửa bản tóm tắt nhưng để nguyên kết luận trong tiêu chí ưu tiên, giả định sai vẫn có thể dẫn dắt quyết định.

## Bài thực hành

Dùng đúng năm câu PV ở mục 2; mỗi bài dưới đây làm độc lập, không cần kết quả bài trước. Quy tắc Q01/M01 và GD01 chỉ để người học rà soát riêng. Không gửi chúng, thông tin tài khoản hay dữ liệu ngoài các câu PV được phép cho công cụ AI. Có thể làm hoàn toàn trên giấy hoặc trong tài liệu nháp; không cần thao tác ứng dụng bên ngoài.

### Bài 1. Phân loại nhận định

**Đầu vào:** năm câu PV ở mục 2 và sáu nhận định sau. **Đầu ra:** bảng sáu dòng có nhãn, nguồn hoặc “không có nguồn”, câu sửa và lý do. Mỗi câu sau khi sửa chỉ chứa một loại nhận định chính:

1. “PV02 muốn xem số vàng đã cộng trước khi thoát màn.”
2. “PV02 chắc chắn muốn một hộp thoại.”
3. “Xác nhận không chặn thao tác có thể dung hòa nhu cầu xem ngay và tiếp tục chơi.”
4. “Chúng ta sẽ thử một vùng trạng thái ngay trong màn và một đường xem lại.”
5. “Người chơi sẽ tự tìm thấy đường xem lại sau khi mở ứng dụng.”
6. “PV01 đã được cấp vàng hai lần.”

### Bài 2. Phác thảo giải pháp và xử lý gián đoạn

**Đầu vào:** PV01–PV05 ở mục 2, hoàn cảnh mất phản hồi hoặc quay lại sau gián đoạn; chưa có phiên thử nào. **Đầu ra:** bảng ba phương án khác nhau về cơ chế, không chỉ đổi màu hoặc câu chữ. Với mỗi phương án, ghi:

- Nhu cầu được hỗ trợ và mã PV tương ứng.
- Một suy luận và ít nhất hai giả định mới do phương án tạo ra.
- Một trường hợp phản hồi bị mất hoặc người chơi quay lại sau gián đoạn.
- Cách không làm mất nhu cầu tiếp tục chơi của PV03 và cách kiểm tra trải nghiệm của PV05.
- Một điều bạn chưa có quyền kết luận.

### Bài 3. Thiết kế phép kiểm tra giả định

**Đầu vào:** PV04 muốn xem lại lần nhận gần nhất; phương án độc lập B cung cấp đường tra cứu sau khi mở lại ứng dụng. Giả định GT-B1 là người thử tự tìm được đường vào mà không cần chỉ dẫn; chưa có kết quả thử. **Đầu ra:** phiếu kiểm tra gồm nhiệm vụ trung tính, điều kiện bắt đầu, bằng chứng sẽ ghi, dấu hiệu khiến bạn sửa hoặc bỏ phương án và vai trò cần duyệt quyết định tiếp theo. Nêu vì sao GT-B1 đáng kiểm tra sớm. Để trạng thái kết quả là “Chưa kiểm tra”.

### Bài 4. Tổng hợp bản bàn giao có cổng duyệt

**Đầu vào:** PRD sai “Khi thành công thì hiện hộp thoại, mục tiêu là phản hồi nhanh hơn”; PV01–PV05 và quy tắc con người giữ: tài khoản đủ điều kiện nhận Q01 một lần trong M01, trị giá 100 vàng. Chưa có phê duyệt, nguồn trạng thái kỹ thuật, ngưỡng đo hoặc kết quả thử. **Đầu ra:** PRD nháp có vấn đề, nguồn, hướng thử, quy tắc cấp thưởng, các luồng chưa xác định/nhấn lại/thoát ứng dụng, kiểm tra trình đọc màn hình và ít nhất một phép đo có tử số, mẫu số, phần còn cần xác nhận. Kèm phiên bản nháp, nhật ký phần AI đề xuất và phần con người sửa. Không điền tên người duyệt hoặc trạng thái phê duyệt khi chưa có thông tin; không đưa quy tắc hoặc GD01 vào prompt thử công cụ.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án gợi ý Bài 1–4</summary>

**Bài 1.**

| Câu | Đối chiếu |
|---|---|
| 1 | **[BC, PV02]** Phù hợp với câu nguồn. Nếu dùng dấu ngoặc kép, phải giữ nguyên văn đầy đủ |
| 2 | Không có nguồn cho từ “chắc chắn”. Nếu muốn giữ ý tưởng, đổi thành **[DX]** một phương án hộp thoại để so sánh và ghi rủi ro xung đột với PV03, không coi là nhu cầu đã xác nhận |
| 3 | **[SL, từ PV02 và PV03]** Cách giải thích hợp lý để phát triển ý tưởng; vẫn cần kiểm tra khả năng dung hòa trong thực tế |
| 4 | **[DX]** Hướng thử dự kiến, không phải bằng chứng đã triển khai hay phạm vi đã duyệt |
| 5 | **[GT]** Cần kiểm tra khả năng tìm thấy; PV04 muốn xem lại không chứng minh họ sẽ tự tìm được đường vào mới |
| 6 | Không có nguồn; không được giữ như sự kiện. Người rà soát không có khóa nối PV01 với P01, và GD01 cũng không cho thấy hai bút toán cấp thưởng |

**Bài 2.** Một đáp án hợp lệ là bảng dưới; tất cả là đề xuất chưa kiểm tra, không phải đầu ra AI đã quan sát.

| Phương án và nguồn | Suy luận và hai giả định mới | Biên, PV03/PV05 và giới hạn kết luận |
|---|---|---|
| A: vùng trạng thái không chặn; PV01, PV02, PV03 | **[SL]** xem kết quả trong luồng có thể dung hòa xem ngay và tiếp tục chơi. **[GT]** tín hiệu được nhận ra; **[GT]** trạng thái được diễn giải đúng | Mất phản hồi thì biểu đạt chưa xác định, không tự báo thành công. Không buộc đóng hộp thoại; kiểm thử đọc trạng thái trên ứng dụng. Chưa được kết luận tăng hoàn thành |
| B: đường xem lại lần gần nhất; PV04 | **[SL]** thông tin lưu lại có thể hỗ trợ sau gián đoạn. **[GT]** tự tìm được đường vào; **[GT]** dữ liệu có thể trả đúng phạm vi lần nhận | Mở lại nhưng chưa lấy được dữ liệu thì không trình bày lần cũ như kết quả mới. Không tự bật trang tra cứu cản PV03; kiểm tra cách đọc và cập nhật trạng thái cho PV05. Chưa được kết luận giải quyết cả nhu cầu xem ngay |
| C: phối hợp hai điểm chạm; PV02, PV04, lưu ý PV03/PV05 | **[SL]** hai thời điểm cần hai cách truy cập. **[GT]** trạng thái hai nơi nhất quán; **[GT]** thông tin lặp không bị hiểu thành nhận thêm | Nếu một nơi chưa cập nhật, giữ sự chưa xác định và kiểm tra nguồn; không bịa trạng thái đồng bộ. Không thêm bước đóng bắt buộc; kiểm thử đọc ở hai nơi liên quan. Chưa được kết luận phương án tốt nhất |

Không cần chọn đúng tên A/B/C trong bài. Bản làm đạt khi các phương án khác nhau về cơ chế hoặc thời điểm, mỗi phương án có nguồn và giả định riêng, không buộc cả mẫu vào một mong muốn chung. Xác nhận không chặn và tra cứu lại là hai giả thuyết thiết kế cần kiểm chứng, không phải kết quả nghiên cứu.

**Bài 3.** Có thể dùng phiếu sau vì nếu không tìm được đường vào thì nội dung tra cứu đúng vẫn không hỗ trợ được nhu cầu của PV04.

| Trường | Nội dung đề xuất |
|---|---|
| Giả định | GT-B1: người thử tự tìm được chỗ xem lần nhận gần nhất sau gián đoạn |
| Điều kiện bắt đầu | Nguyên mẫu ở điểm mở lại ứng dụng sau gián đoạn; người thử chưa được chỉ đường tra cứu; phạm vi người thử cần thống nhất trước phiên |
| Nhiệm vụ | “Sau gián đoạn, bạn muốn biết lần nhận gần nhất có kết quả thế nào. Hãy tìm thông tin bạn cần và giải thích điều bạn thấy.” |
| Bằng chứng sẽ ghi | Hành động đầu tiên, đường đi, việc cần gợi ý, trạng thái người thử diễn giải; tách lời nói/hành vi khỏi cách giải thích của người rà soát |
| Dấu hiệu đổi phương án | Chỉ tìm thấy sau hướng dẫn thì sửa đường vào hoặc nội dung rồi kiểm tra lại; không suy ra họ không cần tra cứu |
| Cổng duyệt | PM duyệt phạm vi thử; người phụ trách phân tích xác nhận cách ghi và phép đo. Nếu cần kiểm tra nguồn trạng thái thì làm việc riêng với vai trò kỹ thuật theo phân công |
| Kết quả và trạng thái | Chưa kiểm tra; chưa có quyết định triển khai đã duyệt |

Đây là kế hoạch; chưa có người thử nào và chưa có kết quả nào được quan sát trong bài.

**Bài 4.** Bản nháp có thể dùng cấu trúc PRD-Q01 v0.1 ở sản phẩm mẫu, nhưng cần tự viết đủ nội dung sau:

- **Vấn đề có nguồn:** PV01 diễn giải nút vẫn sáng là chưa nhận; PV02 muốn xem kết quả; PV03 không muốn bị chặn; PV04 cần xem lại; PV05 cần kiểm tra trải nghiệm nghe. Không viết tần suất ngoài mẫu.
- **Hướng thử [DX]:** xác nhận không chặn và tra cứu lại; chưa chọn phương án thắng. Con người giữ quy tắc Q01/M01/100 vàng riêng, không gửi vào AI.
- **Điều kiện nháp:** khi mất phản hồi thì không suy ra thất bại; nhấn lại vẫn không cấp thêm ngoài quyền một lần; mở lại chỉ trình bày trạng thái đúng lần nhận nếu xác minh được; chuyển từ chờ sang kết quả phải kiểm thử được với trình đọc màn hình trên ứng dụng. Nếu chưa có nguồn tin cậy thì ghi điểm mở, không tự nghiệm thu.
- **Phép đo đề xuất:** số người tự tìm đúng lần nhận và diễn giải đúng không cần chỉ đường / số người được giao nhiệm vụ tra cứu trong phạm vi phiên đã định; đếm mỗi người một lần, ghi người được hướng dẫn riêng. Phạm vi mẫu, thời điểm đo, phiên lỗi, đường cơ sở và ngưỡng mục tiêu còn chờ người phụ trách phân tích xác nhận; chưa có giá trị kết quả.
- **Nhật ký sửa:** bản AI trong hồ sơ chốt hộp thoại và “nhanh hơn” không có định nghĩa. Phần người rà soát sửa là tách nhu cầu khỏi giải pháp, giữ PV03/PV05, thêm trạng thái chưa xác định và phép đo. Không ghi A/B/C là đầu ra AI thực tế nếu chưa có lần thử công cụ.
- **Phiên bản và duyệt:** bản nháp v0.1 minh họa, chưa duyệt; PM duyệt phạm vi và người phụ trách phân tích xác nhận phép đo trước khi chuyển đội phát triển. Chưa có tên cá nhân; chọn một nơi duy nhất giữ trạng thái giao việc khi được triển khai.

Việc UI có dòng “đã nhận” không tự chứng minh cấp thưởng đúng; việc ứng dụng cấp đúng trong một ca không tự chứng minh người dùng hiểu trạng thái. Vì thế bản bàn giao phải giữ riêng quy tắc, bằng chứng, giả định và điểm cần kiểm chứng.

</details>

## Câu hỏi tự kiểm tra

1. Quy tắc “Q01 chỉ cấp một lần trong M01” khác bằng chứng “PV01 tưởng chưa nhận” ở điểm nào? Vì sao không dùng câu PV để kết luận hệ thống cấp sai?
2. Vì sao ba màu nút thường chưa phải ba phương án giải pháp khác nhau?
3. Một đầu ra AI dẫn đúng mã PV có đủ để chấp nhận toàn bộ kết luận đi kèm không? Cần kiểm tra thêm điều gì?
4. Điều gì sai khi dùng một phiên nguyên mẫu để tuyên bố cấp thưởng đúng và tăng giữ chân?
5. Nếu sau một phép thử được thực hiện, một người nhận ra trạng thái mới, có được đổi GT-A1 thành “mọi người đều nhận ra” không? Nên cập nhật thế nào?
6. Nếu nguồn trạng thái chưa tin cậy nhưng bản phác thảo rất thuyết phục, PM nên xử lý cột kết quả và quyết định bàn giao ra sao?

<details>
<summary>Mở đáp án gợi ý câu hỏi 1–6</summary>

1. Quy tắc là **[SK]** của tình huống, mô tả điều phải giữ; câu PV01 là **[BC]** về cách một người diễn giải giao diện. Cảm nhận chưa nhận không xác minh được bút toán, nên cần loại bằng chứng khác do người có quyền rà soát giữ riêng.
2. Chúng thường chỉ là biến thể trình bày, vẫn dựa vào cùng cơ chế nhận biết và cùng giả định. Các hướng như xác nhận ngay, chủ động tra cứu và phối hợp hai thời điểm tạo ra cơ chế cùng giả định khác nhau để so sánh.
3. Chưa đủ. Phải đối chiếu nguyên văn lẫn mức độ hỗ trợ của câu nguồn: PV02 muốn xem vàng không kéo theo muốn hộp thoại. Đánh dấu phần diễn giải là **[SL]**, phần chưa biết là **[GT]**, hành động dự kiến là **[DX]**.
4. Nguyên mẫu chỉ tạo bằng chứng về hành vi và cách hiểu trong điều kiện thử đó. Cấp thưởng đúng cần kiểm tra hệ thống; giữ chân cần phép đo sử dụng thực phù hợp. Dùng một loại bằng chứng thay cả ba sẽ tạo kết luận vượt nguồn.
5. Không. Ghi quan sát có nguồn, phiên bản, nhiệm vụ và phạm vi một người, rồi cập nhật mức hỗ trợ cho giả định trong phạm vi đó. Không suy rộng toàn bộ người dùng hoặc tác động kinh doanh từ một quan sát hẹp.
6. Giữ kết quả là chưa kiểm tra hoặc chưa xác minh, nêu rõ phụ thuộc nguồn trạng thái và điểm kỹ thuật cần làm rõ. Bản nháp vẫn có thể được rà soát, nhưng không ghi đã duyệt hay đã đạt nghiệm thu; PM và vai trò phân tích phải hoàn tất cổng duyệt tương ứng trước bàn giao phát triển.

</details>

## Checklist nghiệm thu bản phác thảo

- [ ] Truy từng khẳng định về người trả lời về đúng mã PV và câu gốc; bỏ trích dẫn không tồn tại.
- [ ] Tách mệnh đề thành [SK], [BC], [SL], [GT], [DX]; không giữ giả định trong cột sự kiện đã xác nhận.
- [ ] Kiểm tra đầu vào thử AI chỉ có mã PV, câu đã ẩn danh và chỉ dẫn xử lý; không có GD01, mã tài khoản, quy tắc nội bộ hoặc dữ liệu ngoài quyền cho phép.
- [ ] Loại mọi phép nối PV01 với P01 và mọi suy diễn hai yêu cầu thành hai lần cấp; GD01 chỉ do người rà soát đối chiếu riêng.
- [ ] Giữ PV02 cạnh PV03 trong so sánh phương án; không viết sự đồng thuận hộp thoại của cả mẫu.
- [ ] Giữ PV05 trong điều kiện chấp nhận và kế hoạch kiểm thử đọc trạng thái trên bản ứng dụng, không chỉ trên nguyên mẫu tĩnh.
- [ ] Mỗi phương án có cơ chế rõ, ít nhất một giả định mới và điều kiện khiến đội sửa hoặc bỏ phương án.
- [ ] Bao phủ phản hồi mất, nhấn lại và mở lại; chưa biết kết quả thì không tự hiển thị thành công hoặc thất bại.
- [ ] Định nghĩa tử số, mẫu số, đơn vị đếm và phần cần xác nhận của phép đo; không tự tạo đường cơ sở, ngưỡng hoặc kết quả cải thiện.
- [ ] Giữ kết quả chưa kiểm tra đúng trạng thái, ghi riêng phần AI đề xuất/phần con người sửa, phiên bản và quyết định đang chờ.
- [ ] Xác định cổng PM duyệt phạm vi và phân tích xác nhận phép đo; chỉ một nơi giữ trạng thái giao việc, không ghi đã duyệt hoặc đã triển khai khi chưa có căn cứ.

## Ghi nhớ

Điểm kết thúc của bước phác thảo là một tập lựa chọn có thể kiểm tra và một sổ nhận định có nguồn. AI giúp mở thêm khả năng; PM chịu trách nhiệm không để những khả năng ấy trở thành sự kiện đã xác nhận khi chưa có bằng chứng.

## Tài liệu tham khảo

1. [NIST AI 600-1: Generative Artificial Intelligence Profile](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf)  
   Tra mục 2.2 về nội dung sai được trình bày đầy tự tin, cùng các mục về quyền riêng tư và lệ thuộc đầu ra AI; dùng khi lập hàng rào rà soát nhận định và nguồn.
2. [Microsoft HAX Toolkit](https://www.microsoft.com/en-us/haxtoolkit/)  
   Tra Guidelines for Human-AI Interaction và HAX Playbook để tham khảo cách xác định hành vi, dự liệu lỗi và phác thảo cơ chế phục hồi. Bộ công cụ nhắm tới trải nghiệm sản phẩm có AI; bài này vận dụng tư duy rà soát, không coi đó là bằng chứng cho hiệu quả của A/B/C.
3. [W3C WAI: Understanding SC 4.1.3 — Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html)  
   Tra cách thay đổi trạng thái được công nghệ hỗ trợ nhận biết mà không cần giành tiêu điểm. Đây là tài liệu giải thích tiêu chí web, không tự chứng nhận khả năng tiếp cận cho ứng dụng trong ca Q01; vẫn phải kiểm thử thực tế theo nền tảng triển khai.
