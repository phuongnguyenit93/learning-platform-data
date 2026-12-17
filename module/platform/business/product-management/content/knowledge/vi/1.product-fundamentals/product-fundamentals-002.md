# Quản trị sản phẩm trong toàn bộ vòng đời từ khám phá đến ngừng cung cấp

> **Trọng tâm bài học:** Quản trị sản phẩm nối các quyết định từ khám phá vấn đề đến ngừng cung cấp, không kết thúc ở việc giao tính năng. **Nguyên tắc cốt lõi:** Mỗi khoản đầu tư phải gắn với kết quả người dùng, bằng chứng có giới hạn và điều kiện xem lại; khi dừng vẫn phải bảo vệ người đang phụ thuộc vào sản phẩm.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt vòng đời sản phẩm với lịch trình dự án và quy trình phát triển tính năng.
- Nêu được quyết định, bằng chứng và trách nhiệm chính ở từng chặng của vòng đời.
- Biến một ý tưởng thành giả thuyết có thể kiểm chứng trước khi đầu tư lớn.
- Kết nối ưu tiên và lộ trình với kết quả cần đạt, thay vì với danh sách yêu cầu.
- Chuẩn bị ra mắt, theo dõi giá trị thực tế và chọn tiếp tục, điều chỉnh hoặc dừng.
- Lập kế hoạch ngừng cung cấp có trách nhiệm với người dùng và các bên phụ thuộc.

Một sản phẩm không bắt đầu khi nhóm viết dòng mã đầu tiên và cũng không kết thúc khi tính năng được phát hành. Nó bắt đầu từ một vấn đề đáng giải quyết, đi qua những lần kiểm chứng, xây dựng và vận hành, rồi có thể được điều chỉnh, thay thế hoặc ngừng cung cấp. Quản trị sản phẩm là công việc ra quyết định xuyên suốt hành trình đó để tạo giá trị cho người dùng theo cách tổ chức có thể duy trì được.

Trong phạm vi quản trị sản phẩm, người làm sản phẩm cần nối được các việc tưởng như tách rời: xác định vấn đề, kiểm chứng giả thuyết, định vị, ưu tiên, lập lộ trình, tổ chức ra mắt và dùng số liệu để điều chỉnh. Nếu chỉ quan tâm đến bàn giao tính năng, nhóm có thể giao đúng hạn một thứ ít người cần. Nếu chỉ quan tâm đến tăng trưởng, nhóm có thể làm tăng đăng ký nhưng tạo thêm rủi ro, chi phí phục vụ hoặc sự thất vọng cho khách hàng.

## 1. Nhìn vòng đời như một chuỗi quyết định đầu tư

### 1.1. Sản phẩm, dự án và tính năng không cùng một đơn vị quản trị

**Sản phẩm** là một cách cung cấp giá trị có thể được người dùng tiếp cận và sử dụng lặp lại, kèm những hoạt động cần thiết để duy trì giá trị đó. Một ứng dụng, dịch vụ đặt lịch hoặc công cụ nội bộ đều có thể là sản phẩm. Phần mềm chỉ là một phần; hỗ trợ, vận hành, dữ liệu, chính sách và cách thu phí cũng ảnh hưởng đến trải nghiệm.

**Dự án** là một nỗ lực có phạm vi và điểm kết thúc xác định. Dự án xây phiên bản đầu có thể hoàn tất, nhưng sản phẩm vẫn cần được vận hành, sửa lỗi, đo lường và phát triển.

**Tính năng** là một khả năng cụ thể trong sản phẩm. Một tính năng có thể được đưa vào, thử nghiệm hoặc loại bỏ mà không đồng nghĩa với việc toàn bộ sản phẩm bước sang một chặng mới.

Ví dụ: nhóm hoàn thành dự án bổ sung đặt lịch trực tuyến. Dự án kết thúc khi bàn giao đúng thỏa thuận. Tuy nhiên, trách nhiệm sản phẩm còn tiếp tục: khách có đặt lịch thành công không, có đến đúng hẹn không, nhân viên có xử lý được lịch trùng không, và chi phí hỗ trợ có chấp nhận được không?

### 1.2. Không có một đường thẳng bắt buộc cho mọi sản phẩm

Một cách nhìn hữu ích là:

```mermaid
flowchart TD
    A["Khám phá vấn đề và phân khúc"] --> B["Kiểm chứng giả định rủi ro"]
    B --> C{"Bằng chứng đủ để đầu tư?"}
    C -->|Chưa đủ| A
    C -->|Đủ trong phạm vi đã chọn| D["Xác lập hướng đi và ưu tiên"]
    D --> E["Xây dựng lát cắt tạo giá trị"]
    E --> F["Ra mắt có rào chắn"]
    F --> G["Vận hành và đo giá trị lặp lại"]
    G --> H{"Đầu tư tiếp còn hợp lý?"}
    H -->|Có| D
    H -->|Cần tái định hướng| A
    H -->|Chỉ duy trì giới hạn| I["Duy trì với mốc xem lại"]
    I --> H
    H -->|Không còn phù hợp| J["Chuyển đổi và ngừng cung cấp có trách nhiệm"]
```

Đây là bản đồ quyết định, không phải yêu cầu phải hoàn thành tất cả nghiên cứu rồi mới được xây dựng. Khám phá và cung cấp giải pháp thường diễn ra song song. Một sản phẩm đã vận hành nhiều năm vẫn phải khám phá một nhóm nhu cầu mới; một thử nghiệm ban đầu có thể bị dừng trước khi có sản phẩm thương mại.

Các khái niệm giới thiệu, tăng trưởng, trưởng thành và suy giảm mô tả một số dạng diễn biến thị trường. Chúng không phải chiếc đồng hồ dự báo chính xác. Doanh thu chậm lại có thể xuất phát từ mùa vụ, thay đổi kênh phân phối hoặc vấn đề chất lượng, không nhất thiết chứng minh sản phẩm đã hết giá trị.

### 1.3. Mỗi chặng đều có nhiều lựa chọn

Không nên mặc định rằng mọi chặng chỉ có một cửa ra là “tiếp tục xây”. Các lựa chọn thường gồm:

- **Tiếp tục đầu tư:** bằng chứng phù hợp, lợi ích kỳ vọng còn hấp dẫn.
- **Điều chỉnh:** thay phân khúc, vấn đề trọng tâm, giải pháp, cách tiếp cận hoặc mô hình kinh tế.
- **Giới hạn quy mô:** duy trì cho một nhóm cụ thể thay vì mở rộng.
- **Tạm dừng:** chờ điều kiện cần hoặc thông tin quan trọng, với thời điểm xem lại rõ ràng.
- **Dừng:** không đầu tư thêm hoặc kết thúc dịch vụ theo kế hoạch.

Chi phí đã bỏ ra là thông tin về quá khứ, không tự tạo ra lý do để tiếp tục. Quyết định mới cần xét giá trị tương lai, chi phí còn phải chịu, rủi ro và phương án thay thế.

## 2. Bản đồ trách nhiệm qua các chặng

| Chặng | Câu hỏi quyết định | Bằng chứng hoặc đầu ra hữu ích | Điều cần tránh |
|---|---|---|---|
| Khám phá | Ai đang gặp vấn đề gì, trong hoàn cảnh nào? | Quan sát, câu chuyện hành vi, quy trình hiện tại, mức độ ảnh hưởng | Chọn giải pháp trước rồi tìm người đồng ý |
| Kiểm chứng | Giả định rủi ro nhất có đứng vững không? | Thử nghiệm có tiêu chí, kết quả và giới hạn suy luận | Coi lời khen hoặc số người bấm là bằng chứng mua và dùng lâu dài |
| Xác lập hướng đi | Phục vụ ai, tạo khác biệt gì, vì sao tổ chức nên làm? | Định vị, mục tiêu, phạm vi, mô hình giá trị và chi phí | Muốn phục vụ mọi người bằng mọi tính năng |
| Xây dựng | Cách cung cấp nào đạt kết quả trong giới hạn nguồn lực? | Lộ trình, lát cắt sử dụng được, tiêu chí chấp nhận, kế hoạch đo lường | Chỉ theo dõi lượng công việc hoàn thành |
| Ra mắt | Có thể đưa tới đúng người dùng một cách an toàn không? | Danh sách sẵn sàng, kế hoạch tiếp cận, hỗ trợ, triển khai và xử lý sự cố | Nhầm phát hành phần mềm với người dùng đã nhận được giá trị |
| Vận hành và phát triển | Giá trị có được tạo lặp lại và duy trì không? | Phễu, nhóm người dùng theo thời điểm, phản hồi, chất lượng, chi phí | Tăng số lượng bằng cách làm giảm chất lượng hoặc giữ chân giả tạo |
| Duy trì hoặc tái định hướng | Đầu tư tiếp vào đâu còn hợp lý? | Kết quả theo phân khúc, phương án đầu tư, chi phí cơ hội | Duy trì mọi thứ chỉ vì đã tồn tại lâu |
| Ngừng cung cấp | Kết thúc thế nào để giảm thiệt hại và giữ niềm tin? | Kế hoạch chuyển đổi, thông báo, xử lý dữ liệu, nghĩa vụ và phụ thuộc | Tắt hệ thống trước rồi mới tìm người bị ảnh hưởng |

Đầu ra có ích vì hỗ trợ quyết định, không vì đủ số tài liệu. Một thử nghiệm nhỏ có thể chỉ cần một trang ghi giả thuyết và kết quả. Một dịch vụ có nhiều hợp đồng và tích hợp cần mức chuẩn bị chi tiết hơn.

## 3. Khám phá: từ ý tưởng sang vấn đề có bằng chứng

### 3.1. Bắt đầu bằng tình huống và hành vi

Yêu cầu “cần có bảng điều khiển” chưa phải mô tả vấn đề. Hãy tìm tình huống khiến người dùng cần nó, quyết định họ phải đưa ra, cách họ đang làm và hậu quả khi làm không tốt.

Một khung phát biểu vấn đề:

> Khi [tình huống], [nhóm người dùng] cần [việc hoặc kết quả], nhưng [trở ngại]. Hiện họ dùng [cách thay thế], dẫn đến [hậu quả có bằng chứng].

Ví dụ minh họa: “Trước lúc chốt đơn nhập hàng, chủ cửa hàng nhỏ cần biết mặt hàng nào sắp thiếu, nhưng số tồn thực tế và sổ ghi không khớp. Họ thường kiểm từng kệ và nhắn nhân viên hỏi lại, làm chậm quyết định đặt hàng.” Đây vẫn là phát biểu cần được kiểm chứng, không phải kết luận đúng cho mọi cửa hàng.

Các nguồn bằng chứng có thể gồm:

- Phỏng vấn về một lần việc đó thực sự xảy ra, thay vì chỉ hỏi ý định tương lai.
- Quan sát công việc và các bước người dùng tự bù đắp cho thiếu sót của công cụ.
- Dữ liệu sử dụng, yêu cầu hỗ trợ, lý do hủy hoặc giao dịch bị bỏ dở.
- Hiểu biết từ bán hàng, vận hành và chuyên gia lĩnh vực, được kiểm tra lại với người dùng phù hợp.

Không cần đọc hoặc thu thập mọi thông tin cá nhân có thể có. Chỉ thu thập phần cần cho câu hỏi nghiên cứu, giải thích cách sử dụng và tuân thủ yêu cầu về đồng ý, quyền truy cập và bảo vệ dữ liệu trong bối cảnh áp dụng.

### 3.2. Tách dữ kiện khỏi diễn giải

| Loại thông tin | Ví dụ | Cách sử dụng |
|---|---|---|
| Dữ kiện quan sát | Người tham gia mở ba bảng tính để hoàn thành một lần đặt hàng | Mô tả điều đã xảy ra trong mẫu quan sát |
| Diễn giải | Dữ liệu phân tán có thể làm họ tốn công đối chiếu | Giả thuyết cần kiểm tra thêm |
| Ý tưởng giải pháp | Hợp nhất thông tin trên một màn hình | Một phương án, chưa phải yêu cầu bắt buộc |
| Giả định kinh doanh | Họ sẵn sàng trả phí để giảm công đối chiếu | Cần bằng chứng về hành vi hoặc cam kết phù hợp |

Một vài cuộc phỏng vấn có thể làm lộ vấn đề nhưng không tự ước lượng được tỷ lệ của cả thị trường. Dữ liệu sử dụng cho biết chuyện gì xảy ra trên hệ thống, nhưng thường không giải thích đầy đủ vì sao. Kết hợp nguồn giúp giảm việc suy rộng từ một góc nhìn.

### 3.3. Khám phá phải dẫn đến quyết định

Kết thúc một vòng khám phá, nhóm nên trả lời được:

1. Nhóm người dùng và tình huống nào đáng tập trung?
2. Vấn đề gây ảnh hưởng gì, có thường xuyên và đủ quan trọng không?
3. Người dùng đang giải quyết ra sao, kể cả bằng cách không dùng sản phẩm nào?
4. Điều gì còn chưa biết có thể khiến khoản đầu tư thất bại?
5. Bước nhỏ nhất tiếp theo để giảm sự không chắc chắn là gì?

Nếu chưa có vấn đề đủ rõ, kết quả đúng có thể là nghiên cứu thêm theo một câu hỏi cụ thể hoặc dừng ý tưởng. “Đã phỏng vấn xong” không phải một kết luận sản phẩm.

## 4. Kiểm chứng: đầu tư nhỏ để học điều quan trọng

### 4.1. Kiểm tra nhiều loại rủi ro

Một giải pháp có thể được người dùng thích nhưng vẫn không phù hợp để đầu tư. Ít nhất cần xem xét:

- **Giá trị:** vấn đề có đáng giải quyết và kết quả có quan trọng với nhóm mục tiêu không?
- **Khả năng sử dụng:** người dùng có hiểu và hoàn thành được công việc không?
- **Khả thi:** công nghệ, dữ liệu và vận hành có cung cấp được giải pháp với chất lượng cần thiết không?
- **Khả năng duy trì về kinh doanh:** doanh thu hoặc lợi ích nội bộ có tương xứng với chi phí và rủi ro không?
- **Tính chấp nhận được:** giải pháp có phù hợp với cam kết, đạo đức, bảo mật và nghĩa vụ liên quan không?

Ưu tiên kiểm tra giả định vừa không chắc chắn vừa có khả năng làm hướng đi thất bại. Việc tinh chỉnh giao diện ít giá trị nếu nguồn dữ liệu cốt lõi chưa thể tiếp cận hợp lệ.

### 4.2. Viết giả thuyết trước khi chọn công cụ thử nghiệm

Mẫu ghi ngắn:

```text
Chúng tôi tin rằng:
Với [phân khúc] trong [tình huống], [thay đổi] sẽ tạo [kết quả].

Giả định rủi ro nhất:
[Điều phải đúng để hướng đi đáng theo đuổi].

Cách kiểm tra:
[Đối tượng, cách chọn, thời lượng, thao tác và dữ liệu cần ghi].

Tiêu chí quyết định đặt trước:
[Kết quả nào dẫn tới tiếp tục, điều chỉnh hoặc dừng].

Rào chắn:
[Không đánh đổi điều gì để đạt kết quả].

Giới hạn:
[Kết quả chưa cho phép kết luận điều gì].
```

Chọn phương pháp theo câu hỏi. Bản mẫu tương tác giúp quan sát khả năng hoàn thành thao tác, nhưng không chứng minh hệ thống sẽ vận hành ổn định. Dịch vụ làm thủ công ở phía sau có thể kiểm tra giá trị trong một phạm vi nhỏ, nhưng chi phí của nó không nhất thiết đại diện cho sản phẩm khi mở rộng. Thử nghiệm nhu cầu phải trung thực về khả năng sẵn có; không nên tạo cam kết giao hàng hoặc thu tiền mà nhóm chưa thể thực hiện đúng.

### 4.3. Xác định rõ giới hạn của bằng chứng

Một người nói “tôi sẽ dùng” khác với việc người đó tự quay lại sử dụng khi không có người nghiên cứu hướng dẫn. Một lượt đăng ký khác với hoàn tất công việc có giá trị. Một kết quả tốt trong nhóm được tuyển có chủ đích chưa thể suy ra kết quả tương tự trên toàn bộ thị trường.

Với thử nghiệm định lượng, cần xem quy mô mẫu, biến động, cách phân nhóm và thời gian quan sát trước khi diễn giải chênh lệch. Không tuyên bố có tác động nhân quả chỉ từ so sánh trước và sau khi còn nhiều thay đổi khác xảy ra cùng lúc. Khi chưa đủ dữ liệu, ghi rõ “chưa kết luận”, thay vì chọn cách giải thích thuận lợi nhất.

Tiêu chí đặt trước ngăn nhóm đổi thước đo sau khi thấy kết quả. Tuy nhiên, nó không biến thử nghiệm thành một phán quyết tự động: phát hiện rủi ro nghiêm trọng vẫn có thể yêu cầu dừng dù chỉ số chính tốt.

## 5. Xác lập hướng đi: định vị, mô hình giá trị và giới hạn

Sau khi có bằng chứng ban đầu, nhóm cần diễn đạt được một lựa chọn chiến lược nhất quán:

- **Cho ai:** phân khúc và tình huống ưu tiên, không chỉ một nhãn quá rộng như “doanh nghiệp nhỏ”.
- **Giải quyết việc gì:** kết quả người dùng cần đạt và cách thay thế hiện tại.
- **Khác biệt ở đâu:** lý do phù hợp hơn trong tình huống đã chọn.
- **Vì sao tin được:** năng lực, trải nghiệm hoặc bằng chứng hỗ trợ lời hứa.
- **Tạo và duy trì giá trị thế nào:** người dùng, người mua, người trả tiền có thể khác nhau; lợi ích và chi phí thuộc về ai?
- **Không làm gì:** các phân khúc, trường hợp sử dụng và tính năng ngoài phạm vi.

Một câu định vị có thể viết:

> Với [nhóm mục tiêu] cần [kết quả], sản phẩm là [loại giải pháp] giúp [lợi ích cốt lõi]. So với [cách thay thế], sản phẩm tập trung vào [điểm khác biệt có thể chứng minh].

Định vị không chỉ là câu quảng cáo. Nó định hướng thiết kế, kênh tiếp cận, giá, hỗ trợ và cả điều nhóm từ chối xây. Nếu tuyên bố đơn giản cho người mới mà sản phẩm đòi cấu hình phức tạp và nhiều giờ đào tạo, hướng đi chưa nhất quán.

### Phạm vi đầu tiên phải tạo được một kết quả trọn vẹn

Phiên bản khả dụng tối thiểu không có nghĩa là cắt chất lượng đến mức không thể sử dụng. Mục tiêu là một phạm vi nhỏ đủ để kiểm chứng điều quan trọng với người dùng thật. Chẳng hạn, chỉ phục vụ một loại cửa hàng và một quy trình nhập hàng, nhưng quy trình đó vẫn phải có dữ liệu đúng, hướng dẫn và cách xử lý khi lỗi.

Phạm vi nhỏ có thể giảm số chức năng; nó không mặc nhiên cho phép bỏ qua bảo mật, khả năng tiếp cận hoặc các nghĩa vụ đang áp dụng. Ngược lại, nếu mục tiêu chỉ là thử mức độ dễ hiểu của một ý tưởng, một bản mẫu không vận hành thực tế có thể là công cụ phù hợp hơn việc gọi nó là sản phẩm hoàn chỉnh.

## 6. Ưu tiên và lộ trình: dùng nguồn lực cho kết quả quan trọng

### 6.1. Đầu vào ưu tiên không chỉ đến từ yêu cầu tính năng

Danh sách cần xem xét có thể gồm cơ hội người dùng, lỗi, chất lượng dịch vụ, nợ kỹ thuật, nghĩa vụ bắt buộc, cơ hội doanh thu và công việc học hỏi. Nếu chỉ ưu tiên yêu cầu nhìn thấy ở giao diện, nhóm dễ làm yếu nền tảng đang giữ sản phẩm hoạt động.

Một cách đánh giá định tính gồm:

| Tiêu chí | Câu hỏi |
|---|---|
| Liên quan chiến lược | Việc này hỗ trợ đúng nhóm mục tiêu và mục tiêu hiện tại không? |
| Giá trị kỳ vọng | Kết quả nào được cải thiện, ảnh hưởng đến ai và bao nhiêu người? |
| Bằng chứng | Mức độ tin cậy của giả định là bao nhiêu? Cần học thêm gì? |
| Công sức và chi phí vận hành | Không chỉ xây, việc này còn cần hỗ trợ và duy trì bao nhiêu? |
| Rủi ro và phụ thuộc | Có điều kiện tiên quyết, hạn chót hoặc thiệt hại nếu chậm không? |
| Khả năng đảo ngược | Có thể thử nhỏ và rút lại với chi phí thấp không? |

Khung chấm điểm giúp làm rõ giả định, không thay thế phán đoán. Không nên dùng một điểm tổng để gạt bỏ công việc bắt buộc hoặc che giấu độ bất định. Những hạng mục chưa đủ bằng chứng có thể được ưu tiên nghiên cứu thay vì ưu tiên xây ngay.

### 6.2. Lộ trình là hướng đi có điều kiện

Lộ trình tốt nối từ mục tiêu đến vấn đề ưu tiên và cơ hội giải pháp. Nó khác với một danh sách ngày giao mọi yêu cầu.

Ví dụ:

| Chân trời | Kết quả hướng đến | Cách tiếp cận dự kiến | Điều kiện cần xác nhận |
|---|---|---|---|
| Hiện tại | Người dùng mới hoàn tất lần kiểm kê đầu dễ hơn | Rút gọn thiết lập và hướng dẫn nhập dữ liệu | Quan sát cho thấy thiết lập là điểm mắc chính |
| Tiếp theo | Người dùng quay lại kiểm tra trước khi nhập hàng | Thử bản tóm tắt mặt hàng cần chú ý | Dữ liệu tồn có độ tin cậy đủ dùng |
| Sau đó | Giảm công phối hợp giữa chủ và nhân viên | Khảo sát phân quyền và bàn giao công việc | Nhu cầu xuất hiện rõ ở nhóm đã dùng thường xuyên |

Nếu có cam kết theo ngày, cần phân biệt phần đã cam kết với phần dự kiến và nêu điều kiện phụ thuộc. Khi bằng chứng thay đổi, cập nhật lộ trình và giải thích đánh đổi. Không nên âm thầm đổi mục tiêu để biến kết quả không đạt thành thành công.

## 7. Xây dựng: giữ liên kết giữa giải pháp và giá trị

Trong giai đoạn cung cấp, người quản trị sản phẩm không thay thế chuyên môn thiết kế, kỹ thuật hoặc vận hành. Công việc cốt lõi là giữ cho nhóm cùng hiểu vấn đề, kết quả, giới hạn và quyết định đánh đổi.

Một hạng mục đủ rõ thường có:

1. **Lý do:** người dùng nào đang gặp vấn đề, bằng chứng và mục tiêu liên quan.
2. **Phạm vi:** trường hợp bao gồm, không bao gồm và giả định phụ thuộc.
3. **Hành vi mong đợi:** điều người dùng có thể làm, kể cả trạng thái rỗng, lỗi hoặc không đủ quyền.
4. **Tiêu chí chấp nhận:** điều kiện quan sát được để xác nhận giải pháp đã làm đúng.
5. **Yêu cầu chất lượng:** mức tin cậy, bảo mật, khả năng tiếp cận và hỗ trợ phù hợp bối cảnh.
6. **Cách đo:** sự kiện và dữ liệu cần để biết người dùng có đạt kết quả không.
7. **Cách triển khai:** ai được dùng trước, ai quyết định mở rộng, dừng hoặc quay lui.

Tiêu chí chấp nhận không đồng nghĩa với tiêu chí thành công. “Có thể xuất tệp và tải thành công” là điều kiện chức năng. “Người dùng hoàn tất đối chiếu nhanh hơn mà không tăng sai sót” là kết quả cần kiểm tra sau đó. Cả hai đều cần thiết.

Chia nhỏ theo lát cắt tạo giá trị đầu cuối giúp học sớm hơn chia hoàn toàn theo tầng kỹ thuật. Tuy vậy, nhóm vẫn cần làm nền tảng khi đó là điều kiện cần cho chất lượng. Người làm sản phẩm nên trao đổi rõ giá trị và rủi ro, không mặc định công việc kỹ thuật không hiện lên màn hình là ít quan trọng.

## 8. Ra mắt: một quyết định vận hành và tiếp cận thị trường

### 8.1. Phát hành không đồng nghĩa với ra mắt thành công

**Phát hành** là đưa một phiên bản vào môi trường sử dụng. **Ra mắt** còn bao gồm đưa lời hứa phù hợp tới đúng người, giúp họ bắt đầu, hỗ trợ khi họ mắc lỗi và kiểm tra giá trị thực tế. Có sản phẩm nên mở cho một nhóm nhỏ trước khi truyền thông rộng; có tính năng không cần một chiến dịch ra mắt riêng.

Trước khi mở rộng, cần kiểm tra ít nhất các nhóm việc sau:

- **Người dùng và thông điệp:** ai nhận được, vấn đề nào được giải quyết, giới hạn nào phải nói rõ?
- **Trải nghiệm:** người dùng mới có hoàn thành công việc chính, tiếp cận trợ giúp và phục hồi khi lỗi không?
- **Chất lượng và an toàn:** các rủi ro quan trọng đã được đánh giá bởi người có thẩm quyền chuyên môn chưa?
- **Dữ liệu đo lường:** sự kiện có ghi đúng, tránh trùng, có mẫu số và cách phân nhóm rõ ràng không?
- **Vận hành:** hỗ trợ, đào tạo, hóa đơn hoặc thanh toán nếu có, xử lý khiếu nại và chuyển tuyến sự cố đã sẵn sàng chưa?
- **Triển khai:** mở cho nhóm nào, theo dõi trong bao lâu, điều kiện mở rộng hoặc dừng là gì, có thể quay lui phần nào?
- **Chủ sở hữu:** ai trực theo dõi, ai quyết định khi kết quả mâu thuẫn, ai thông báo cho người bị ảnh hưởng?

Không phải mọi thay đổi đều quay lui được chỉ bằng bật tắt một chức năng. Dữ liệu đã chuyển đổi, thông báo đã gửi hoặc giao dịch đã thực hiện có thể cần phương án khắc phục riêng. Kế hoạch ra mắt phải phản ánh điều đó.

### 8.2. Đặt điều kiện mở rộng và điều kiện dừng

Một kế hoạch triển khai nên nêu rõ:

> Mở cho nhóm đã xác định, quan sát đủ một chu kỳ sử dụng phù hợp, xem kết quả chính cùng các rào chắn. Chỉ mở rộng khi dữ liệu đáng tin cậy và không có vấn đề nghiêm trọng chưa xử lý. Nếu vượt ngưỡng rủi ro đã thống nhất, ngừng mở rộng, xử lý sự cố và thông báo theo trách nhiệm đã phân công.

Không nên mở rộng chỉ vì tỷ lệ chuyển đổi cao khi số sự cố mất dữ liệu cũng tăng. Ngưỡng cụ thể phải do nhóm xác lập theo mức rủi ro và bối cảnh, không sao chép một con số “chuẩn” cho mọi sản phẩm.

## 9. Vận hành và phát triển: đo giá trị lặp lại

### 9.1. Xây hệ đo từ mục tiêu, không từ thứ dễ đếm

Một hệ đo gọn có thể gồm:

| Lớp đo | Vai trò | Ví dụ minh họa |
|---|---|---|
| Kết quả người dùng | Xác nhận công việc quan trọng được làm tốt hơn | Số phiên kiểm kê hoàn tất với dữ liệu đã đối chiếu |
| Kết quả tổ chức | Xác nhận mô hình còn đáng duy trì | Doanh thu có đóng góp dương hoặc thời gian xử lý nội bộ được giảm |
| Chỉ số dẫn đường | Cho biết bước trung gian có diễn ra không | Tỷ lệ hoàn tất thiết lập ban đầu |
| Rào chắn | Bảo vệ chất lượng và quyền lợi | Sai lệch dữ liệu, sự cố, khiếu nại, chi phí hỗ trợ |
| Chẩn đoán | Giúp xác định nguyên nhân | Bỏ dở theo bước, thiết bị, phân khúc, kênh tiếp cận |

Lượt tải, số tài khoản và lượng truy cập có thể hữu ích cho chẩn đoán, nhưng đứng một mình không chứng minh giá trị. Một chỉ số càng dễ bị làm đẹp mà không cải thiện công việc thật, càng cần đi kèm thước đo kết quả và rào chắn.

Mỗi chỉ số cần định nghĩa về đối tượng, hành vi, thời gian, nguồn dữ liệu và loại trừ. Ví dụ, “giữ chân” phải gắn với hành vi có giá trị theo chu kỳ tự nhiên, không nhất thiết là mở ứng dụng mỗi ngày.

### 9.2. Phân tích theo nhóm và chu kỳ

Tổng số người hoạt động có thể tăng vì quảng cáo mạnh dù nhóm người dùng mới rời đi nhanh hơn. Theo dõi các nhóm bắt đầu ở cùng thời điểm giúp thấy thay đổi chất lượng trải nghiệm. Cũng cần phân tách theo nhóm mục tiêu, kênh hoặc trường hợp sử dụng khi những khác biệt đó có ý nghĩa với quyết định.

Khi kết quả thay đổi, hãy lần lượt kiểm tra:

1. Định nghĩa hoặc cách ghi dữ liệu có đổi không?
2. Thành phần người dùng, mùa vụ hoặc kênh tiếp cận có đổi không?
3. Có lỗi chất lượng hoặc thay đổi trải nghiệm nào cùng thời điểm không?
4. Phản hồi và hành vi thực tế có hỗ trợ cách giải thích không?
5. Có cần một thử nghiệm tiếp theo để phân biệt các nguyên nhân không?

Không kết luận chỉ từ một ngày dao động. Ngược lại, vấn đề an toàn hay mất dữ liệu không cần chờ đủ một chu kỳ kinh doanh mới được xử lý.

### 9.3. Tăng trưởng, trưởng thành và tái định hướng

Ở giai đoạn mở rộng, nhóm thường cần cân bằng thu hút, kích hoạt, giữ chân, doanh thu và năng lực phục vụ. Đưa thêm người vào một trải nghiệm chưa tạo được giá trị chỉ làm tăng chi phí và số người thất vọng.

Khi sản phẩm trưởng thành, cơ hội có thể nằm ở đơn giản hóa, nâng độ tin cậy, phục vụ tốt một phân khúc hoặc giảm chi phí vận hành, chứ không chỉ ở số tính năng. Nhóm cũng cần xem xét tác động ở cấp danh mục: một sản phẩm mới có thể thay thế doanh thu của sản phẩm cũ nhưng vẫn tạo lợi ích tổng thể; ngược lại, tăng trưởng riêng lẻ có thể che chi phí chung lớn hơn.

Tái định hướng nghĩa là thay một giả định quan trọng về người dùng, vấn đề, giải pháp hoặc mô hình. Nó cần lý do và cách kiểm chứng mới, không chỉ đổi tên dự án. Quyết định nên có thời điểm xem lại để tránh trạng thái “đang thử” vô thời hạn.

## 10. Ngừng cung cấp là một phần của trách nhiệm sản phẩm

### 10.1. Vì sao có thể cần kết thúc?

Các tín hiệu đáng xem xét gồm giá trị sử dụng thấp kéo dài, chi phí duy trì không hợp lý, rủi ro khó khắc phục, nguồn lực cốt lõi không còn, hướng chiến lược thay đổi hoặc có giải pháp thay thế tốt hơn. Một tín hiệu đơn lẻ thường chưa đủ: cần hiểu người còn phụ thuộc vào dịch vụ và hậu quả của từng lựa chọn.

Trước khi đóng, có thể so sánh:

- Tiếp tục đầu tư và điều kiện để phương án đó đáng làm.
- Duy trì giới hạn, không phát triển thêm nhưng vẫn giữ chất lượng cần thiết.
- Hợp nhất hoặc chuyển người dùng sang sản phẩm khác.
- Ngừng một tính năng, phân khúc hoặc kênh thay vì toàn bộ sản phẩm.
- Kết thúc hoàn toàn với lộ trình chuyển đổi.

Quyết định phải tính cả chi phí chuyển đổi và hỗ trợ, không chỉ số tiền tiết kiệm sau khi tắt hệ thống. Những gì đã cam kết với khách hàng cần được xác minh với người phụ trách hợp đồng, pháp lý và vận hành trong bối cảnh cụ thể; không tự giả định mọi dịch vụ đều có cùng thời hạn thông báo hoặc quy tắc hoàn tiền.

### 10.2. Một kế hoạch kết thúc có trách nhiệm

| Nhóm việc | Nội dung cần xác định |
|---|---|
| Phạm vi và mốc thời gian | Dừng nhận người dùng mới, dừng bán, dừng chức năng nào, khi nào dừng hỗ trợ và truy cập |
| Người bị ảnh hưởng | Người dùng đang hoạt động, người trả tiền, quản trị viên, đối tác tích hợp và nhóm nội bộ |
| Thông báo | Lý do phù hợp, ngày hiệu lực, lựa chọn thay thế, hành động cần làm, kênh hỏi đáp và người phụ trách |
| Chuyển đổi | Công cụ xuất hoặc chuyển dữ liệu, tài liệu hướng dẫn, kiểm tra khả năng sử dụng ở nơi mới, hỗ trợ trường hợp khó |
| Tài chính và cam kết | Giao dịch còn dang dở, gói trả trước, nghĩa vụ thanh toán, hoàn trả nếu áp dụng, hợp đồng liên quan |
| Dữ liệu | Quyền xuất, thời hạn lưu, nghĩa vụ xóa, dữ liệu phải lưu theo yêu cầu áp dụng, bản sao lưu và quyền truy cập |
| Kỹ thuật và phụ thuộc | Tích hợp, tác vụ nền, khóa truy cập, hạ tầng, giám sát và các hệ thống còn dựa vào dịch vụ |
| Xác nhận hoàn tất | Ai kiểm tra từng việc, bằng chứng hoàn thành, rủi ro còn lại và người tiếp nhận |

Cho phép xuất dữ liệu không đồng nghĩa với cho phép xuất mọi thứ. Cần kiểm tra quyền của người yêu cầu và dữ liệu của người khác trong cùng không gian. Tương tự, yêu cầu ngừng dịch vụ không đồng nghĩa với được xóa ngay mọi bản ghi nếu còn nghĩa vụ lưu giữ hợp lệ. Các quyết định này cần người có trách nhiệm chuyên môn xác nhận.

Không chỉ gửi một thông báo rồi coi là xong. Hãy theo dõi mức độ tiếp cận thông tin, các tài khoản còn phụ thuộc, yêu cầu hỗ trợ và kết quả chuyển đổi. Nếu cần điều chỉnh kế hoạch, cân nhắc rõ tác động và cập nhật cho các bên liên quan thay vì để họ tự phát hiện dịch vụ đã ngừng.

Kết thúc tốt còn tạo tri thức cho vòng đời tiếp theo: giả định nào sai, tín hiệu nào đã bị bỏ qua, việc gì nên giữ và điều gì không nên lặp lại. Đây không phải một cuộc tìm người chịu lỗi, mà là cách giảm chi phí học lại.

## 11. Sản phẩm mẫu: từ khám phá đến kết thúc một khả năng

Toàn bộ tình huống và số liệu trong phần này là giả định để minh họa cách ra quyết định, không phải số chuẩn của ngành hay dữ liệu nghiên cứu thực tế.

### Bối cảnh

Nhóm phát triển **KhoGọn**, công cụ hỗ trợ cửa hàng nhỏ theo dõi hàng tồn. Ý tưởng ban đầu là “xây dự báo đặt hàng tự động”. Nhóm chưa biết dữ liệu của cửa hàng có đủ tin cậy và người dùng có muốn giao quyết định cho hệ thống không.

### Bước 1: Khám phá trước khi chốt giải pháp

Qua các buổi trao đổi và quan sát có phạm vi hẹp, nhóm nhận thấy một số chủ cửa hàng khó đối chiếu số tồn trước khi gọi nhà cung cấp. Họ không nhất thiết cần dự báo tự động; họ cần biết chỗ nào phải kiểm lại. Nhóm ghi rõ rằng mẫu quan sát chưa đại diện cho toàn bộ cửa hàng nhỏ.

Quyết định: tập trung vào cửa hàng có một điểm bán và đã ghi tồn định kỳ; chưa phục vụ chuỗi nhiều kho. Giả định nguy hiểm là dữ liệu không đủ đúng để tạo gợi ý hữu ích.

### Bước 2: Kiểm chứng bằng phạm vi nhỏ

Nhóm thử một bản tóm tắt hàng cần kiểm tra với 10 cửa hàng phù hợp, trong hai chu kỳ đặt hàng. Ngưỡng nội bộ đặt trước: ít nhất 6 cửa hàng tự dùng bản tóm tắt trong cả hai chu kỳ, đồng thời không có tình huống gợi ý sai gây thiếu hàng nghiêm trọng. Ngưỡng này chỉ là quy tắc cho thử nghiệm nhỏ, không phải bằng chứng thống kê về thị trường.

Kết quả giả định: 7 cửa hàng dùng trong chu kỳ đầu, nhưng chỉ 5 cửa hàng dùng trong cả hai chu kỳ. Một số bỏ dở vì thông tin tồn đã cũ. Nhóm không lấy tỷ lệ 7/10 để tuyên bố thành công; tiêu chí lặp lại đã không đạt.

Quyết định: chưa tự động hóa đặt hàng; thử cách đánh dấu dữ liệu cần cập nhật và đo lại. Nếu người dùng không thể duy trì dữ liệu với công sức chấp nhận được, hướng giải pháp phải đổi.

### Bước 3: Định vị và ưu tiên

Sau khi kiểm tra tiếp và có bằng chứng tốt hơn, nhóm định vị KhoGọn là công cụ giúp chủ một cửa hàng kiểm tra hàng cần chú ý trước khi nhập, không phải hệ thống tối ưu chuỗi cung ứng toàn diện.

Lộ trình ưu tiên độ tin cậy của dữ liệu và thao tác đối chiếu trước tính năng dự báo nâng cao. Phần đo lường phân biệt hoàn tất đối chiếu với chỉ mở bản tóm tắt. Nhóm vẫn phải dành nguồn lực cho chất lượng và hỗ trợ, dù những việc này không tạo thêm nhiều màn hình.

### Bước 4: Ra mắt và theo dõi

Nhóm mở dần cho khách phù hợp, có người phụ trách hỗ trợ và điều kiện tạm dừng mở rộng. Họ đo tỷ lệ hoàn tất đối chiếu theo chu kỳ, thời gian thao tác, sai lệch bị báo và số yêu cầu hỗ trợ. Nếu tỷ lệ mở cao nhưng người dùng không hoàn thành đối chiếu, nhóm xem đó là tín hiệu cần chẩn đoán chứ không phải chiến thắng.

### Bước 5: Loại bỏ một khả năng không còn đáng duy trì

Về sau, nhóm thấy một chức năng gửi tệp bằng một kênh tích hợp cũ rất ít được sử dụng, chi phí bảo trì cao và đã có phương án xuất tệp khác phù hợp. Trước khi bỏ, nhóm kiểm tra những tài khoản vẫn dùng, các cam kết liên quan, độ đầy đủ của phương án thay thế và hỗ trợ chuyển đổi.

Quyết định: ngừng khả năng tích hợp cũ theo kế hoạch, không ngừng toàn bộ KhoGọn. Nhóm thông báo, hỗ trợ chuyển, xác nhận không còn tác vụ phụ thuộc rồi mới dừng vận hành. Ví dụ này cho thấy quản trị vòng đời cũng áp dụng ở cấp tính năng, nhưng không được nhầm với kết luận rằng toàn bộ sản phẩm đã hết giá trị.

### Sản phẩm đầu ra hoàn chỉnh: phiếu quyết định vòng đời KhoGọn

Phiếu dưới đây cụ thể hóa các bước trên thành bộ quy tắc nhóm có thể thực hiện. Đây là phương án thiết kế cho tình huống giả định; những điều kiện chưa có kết quả vẫn là cổng kiểm tra, không phải thành tích đã đạt.

| Quyết định | Đầu ra và quy tắc thực hiện | Người chịu trách nhiệm và điều kiện xem lại |
|---|---|---|
| Chọn vấn đề | Phục vụ chủ cửa hàng một điểm bán đã ghi tồn định kỳ; kết quả mong đợi là đối chiếu được số tồn trước khi gọi nhà cung cấp. Chưa làm chuỗi nhiều kho hoặc tự đặt hàng | Người phụ trách sản phẩm ghi nguồn quan sát, giới hạn mẫu và kiểm tra lại nếu nhóm mục tiêu thay đổi |
| Kết luận thử nghiệm đầu | Trong 10 cửa hàng, 5 tự dùng ở cả hai chu kỳ, thấp hơn ngưỡng 6 đã đặt trước. Chưa mở rộng; thử dấu hiệu dữ liệu cũ và thao tác cập nhật thay vì tuyên bố đạt nhờ 7 người dùng ở chu kỳ đầu | Nghiên cứu cùng dữ liệu đối chiếu danh sách cửa hàng theo từng chu kỳ; người phụ trách sản phẩm chốt vòng kiểm tra tiếp theo |
| Kiểm tra lại | Giữ nguyên nhóm 10 cửa hàng nếu cả 10 vẫn đủ điều kiện; sau cải tiến quan sát thêm hai chu kỳ, ngưỡng nội bộ vẫn là ít nhất 6 tự dùng trong cả hai và không có gợi ý sai gây thiếu hàng nghiêm trọng. Ghi riêng việc người nghiên cứu phải hỗ trợ | Nhóm sản phẩm xem lại sau hai chu kỳ. Nếu thành phần mẫu đổi, ghi phiên bản thử nghiệm mới, không gộp với kết quả cũ hoặc tự giữ mẫu số 10 |
| Ưu tiên cung cấp | Lát cắt gồm mở bản tóm tắt, nhìn ngày cập nhật, kiểm tra hàng cần chú ý, sửa số tồn và xác nhận đối chiếu. Dự báo và tự động đặt hàng nằm ngoài phạm vi | Thiết kế và kỹ thuật nghiệm thu hành vi bên dưới; nếu dữ liệu không đủ tin cậy thì quay lại kiểm chứng nguồn dữ liệu |
| Mở dần | Chỉ mở cho cửa hàng phù hợp sau khi vòng kiểm tra lại đạt điều kiện. Đo cửa hàng hoàn tất đối chiếu trong cả hai chu kỳ chia cho cửa hàng đủ điều kiện đã được cấp quyền trước chu kỳ đầu; không tính tài khoản kiểm thử | Dữ liệu xác minh ghi nhận và mẫu số trước khi quyết định. Vận hành theo dõi sai lệch tồn và công hỗ trợ; người phụ trách sản phẩm quyết định mở rộng cùng người có thẩm quyền |
| Xử lý rủi ro | Gợi ý sai gây thiếu hàng nghiêm trọng là điều kiện dừng mở rộng ngay, kể cả khi đạt số cửa hàng sử dụng. Tắt gợi ý bị ảnh hưởng, giữ đường đối chiếu thủ công và xác minh nguyên nhân | Người phụ trách sự cố phối hợp kỹ thuật và hỗ trợ; chỉ xét mở lại sau khi xác minh khắc phục và kiểm tra rào chắn |
| Bỏ tích hợp cũ | Lập danh sách tài khoản và tác vụ đang dùng; cung cấp xuất tệp thay thế có kiểm tra quyền; thông báo mốc chuyển đổi sau khi kiểm tra cam kết. Chỉ tắt khi tài khoản phụ thuộc đã có phương án và không còn tác vụ cũ chưa xử lý | Vận hành xác nhận chuyển đổi, kỹ thuật xác nhận phụ thuộc, người phụ trách cam kết xác nhận các nghĩa vụ liên quan; lưu biên bản kết thúc và người tiếp nhận hỗ trợ |

**Tiêu chí chấp nhận của lát cắt đối chiếu:**

1. **Given** chủ cửa hàng đã đăng nhập đúng cửa hàng và có dữ liệu tồn, **When** mở bản tóm tắt, **Then** thấy mặt hàng cần chú ý và thời điểm cập nhật; hệ thống không tự đặt hàng.
2. **Given** số tồn không còn phản ánh lần kiểm kê hiện tại, **When** người dùng mở mặt hàng đó, **Then** thấy cảnh báo cần kiểm lại và thao tác nhập số thực tế trước khi xác nhận; không trình bày dữ liệu cũ như gợi ý chắc chắn.
3. **Given** một phiên đã được xác nhận đối chiếu, **When** người dùng tải lại hoặc xác nhận lại cùng phiên, **Then** hệ thống không tính thành hai lần hoàn tất trong chỉ số kết quả.
4. **Given** tài khoản không có quyền với cửa hàng, **When** yêu cầu bản tóm tắt hoặc xuất tệp, **Then** truy cập bị từ chối và không lộ số tồn của cửa hàng đó.

**Ba lựa chọn thiết kế và lý do:**

- Giữ phân khúc một điểm bán giúp tách bài toán đối chiếu khỏi điều chuyển đa kho. Nếu đưa nhiều kho vào sớm, thất bại có thể đến từ độ phức tạp mới thay vì giả định đang kiểm tra.
- Đếm sử dụng lặp lại theo cùng cửa hàng và chu kỳ đặt hàng, không đếm lượt mở. Vì vậy kết quả 5/10 vẫn không đạt dù 7/10 đã dùng lần đầu; tiêu chí không bị đổi sau khi nhìn dữ liệu.
- Ưu tiên cập nhật và kiểm lại số tồn trước tự động đặt hàng để giảm tác động của dữ liệu sai. Khả năng đối chiếu thủ công vẫn là đường phục hồi khi chưa đủ tin cậy cho gợi ý.

**Nhánh ngoại lệ khi kết thúc:** Nếu còn một cửa hàng không xuất được dữ liệu bằng phương án thay thế, không đánh dấu chuyển đổi hoàn tất. Vận hành xác minh quyền, thử khôi phục khả năng xuất hoặc bố trí hỗ trợ phù hợp; người quyết định xem lại mốc dừng và thông báo cho bên bị ảnh hưởng. Không kéo dài tự động vô hạn, nhưng cũng không tắt chỉ vì số người còn phụ thuộc nhỏ.

## 12. Cách phối hợp và nhịp xem xét quyết định

Người quản trị sản phẩm chịu trách nhiệm làm rõ hướng đi và đưa bằng chứng vào quyết định, nhưng không phải người duy nhất quyết định mọi việc.

- **Thiết kế và nghiên cứu** giúp hiểu hành vi, đánh giá khả năng sử dụng và hình thành phương án trải nghiệm.
- **Kỹ thuật và dữ liệu** làm rõ khả thi, chất lượng, cách đo, chi phí và phụ thuộc hệ thống.
- **Bán hàng, tiếp thị và chăm sóc khách hàng** cung cấp tín hiệu thị trường, tổ chức tiếp cận và hỗ trợ cam kết đúng khả năng.
- **Vận hành, tài chính và chuyên gia rủi ro liên quan** giúp kiểm tra khả năng duy trì và những giới hạn không thể bỏ qua.
- **Lãnh đạo hoặc người có thẩm quyền đầu tư** quyết định nguồn lực và các thay đổi lớn theo cơ chế của tổ chức.

Với mỗi quyết định quan trọng, nêu rõ người đề xuất, người tham vấn, người quyết định và người thực hiện. Người quản trị sản phẩm không nên tự nhận quyền miễn trừ một kiểm tra bảo mật hoặc nghĩa vụ pháp lý để giữ ngày ra mắt.

Nhịp xem xét cần phù hợp với chu kỳ tạo giá trị và mức độ rủi ro. Công việc hằng ngày theo dõi trở ngại cung cấp; một chu kỳ thử nghiệm xem lại giả thuyết; quyết định đầu tư xem mục tiêu, kết quả và lựa chọn thay thế. Không cần họp lại chiến lược mỗi ngày, nhưng cũng không chờ cuộc họp định kỳ mới xử lý một sự cố nghiêm trọng.

Một bản ghi quyết định ngắn có thể gồm:

```text
Quyết định và ngày hiệu lực:
Người có thẩm quyền quyết định:
Mục tiêu và người dùng bị ảnh hưởng:
Bằng chứng đã xem, nguồn và giới hạn:
Các lựa chọn, chi phí và rủi ro:
Lựa chọn được chấp nhận và lý do:
Điều kiện cần theo dõi:
Thời điểm hoặc tín hiệu xem lại:
Người thực hiện và người cần được thông báo:
```

Ghi cả lý do giúp nhóm không lặp lại tranh luận cũ khi chỉ nhớ “đã quyết thế”. Nó cũng cho phép thay đổi quyết định một cách có trách nhiệm khi điều kiện ban đầu không còn đúng.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể: Sai → Đúng |
|---|---|---|
| Coi ý tưởng được duyệt là vấn đề đã được xác nhận | Quyền duyệt ngân sách bị nhầm với bằng chứng nhu cầu, dẫn tới đầu tư lớn vào giả định chưa kiểm tra | “Đã duyệt bảng điều khiển nên bắt đầu xây” → ghi điều đã biết, điều chưa biết; quan sát một quyết định thực tế mà người dùng đang gặp khó trước khi chốt giải pháp |
| Đo thành công bằng số tính năng giao | Nhóm tối ưu lượng bàn giao nhưng không biết người dùng có được lợi không | “Giao đủ bốn màn hình” → gắn khoản đầu tư với tỷ lệ hoàn tất công việc theo chu kỳ và rào chắn sai sót; giữ số màn hình làm thông tin phạm vi, không làm kết quả |
| Xem mọi phản hồi là yêu cầu phải làm | Không tìm nhu cầu phía sau khiến sản phẩm mất trọng tâm, khó sử dụng | “Khách xin nhiều kho nên đưa ngay vào lộ trình” → kiểm tra việc cần giải quyết, đối chiếu phân khúc một điểm bán và nêu rõ lý do chưa làm hoặc cần nghiên cứu thêm |
| Ra mắt khi chỉ phần mềm sẵn sàng | Hỗ trợ và cách tiếp cận chưa sẵn sàng khiến người dùng không hiểu, hỗ trợ quá tải | “Đã triển khai nên mở cho tất cả” → thử bắt đầu sử dụng với nhóm nhỏ, kiểm tra hướng dẫn, phân công người xử lý sự cố và đặt điều kiện mở rộng |
| Chỉ nhìn số tổng tăng | Người mới đổ vào che khuất nhóm rời bỏ hoặc chất lượng giảm | “Tổng lượt mở tăng nên giữ nguyên” → theo dõi cùng nhóm cửa hàng qua các chu kỳ, tỷ lệ hoàn tất đối chiếu và sai lệch; kiểm tra thay đổi mẫu số trước khi kết luận |
| Kéo dài thử nghiệm vì không muốn thừa nhận thất bại | Đổi thước đo sau kết quả làm tiêu tốn nguồn lực mà không học thêm | “5/10 dùng lặp lại chưa đạt, nhưng 7/10 dùng lần đầu cũng tốt” → giữ kết luận không đạt theo tiêu chí đặt trước; nếu thử lại, ghi thay đổi, câu hỏi mới và thời điểm quyết định |
| Ngừng cung cấp như một thao tác kỹ thuật | Không kiểm tra phụ thuộc và cam kết khiến công việc bị gián đoạn, mất niềm tin | “Ít người dùng nên tắt ngay” → lập danh sách người bị ảnh hưởng, kiểm tra quyền xuất và phương án chuyển đổi, xác nhận nghĩa vụ và tác vụ còn lại trước khi tắt |

## Bài thực hành

Các dữ kiện dưới đây là giả định học tập và độc lập giữa các bài. Chỉ dùng con số trong bài tương ứng; các ngưỡng đề xuất không phải chuẩn của ngành.

### Bài 1. Tách bàn giao khỏi trách nhiệm vòng đời

Một công cụ nội bộ giúp nhân viên gửi yêu cầu mua vật tư. Nhóm có ba việc: (A) hoàn thành dự án xây biểu mẫu vào cuối tháng; (B) theo dõi nhân viên có gửi được yêu cầu hợp lệ và bộ phận mua có xử lý được không; (C) đánh giá có nên giữ kênh gửi yêu cầu cũ sau khi đã có kênh thay thế. Nhóm đang báo cáo thành công bằng số trường nhập liệu đã xây.

**Đầu ra:** Lập bảng phân biệt phạm vi dự án và trách nhiệm sản phẩm của A–C; thay chỉ số hiện tại bằng một chỉ số kết quả có hành vi, mẫu số và chu kỳ xem xét. Nêu một rào chắn để việc tăng kết quả không làm hại quy trình.

### Bài 2. Ra quyết định khi bằng chứng chưa đạt

Một thử nghiệm độc lập có 12 cửa hàng đủ điều kiện, không có cửa hàng nào bị loại khỏi mẫu. Nhóm đặt trước điều kiện: ít nhất 8 cửa hàng tự hoàn tất đối chiếu trong cả hai chu kỳ đặt hàng và không có sự cố mất dữ liệu. Kết quả: 9 cửa hàng hoàn tất ở chu kỳ đầu, 7 cửa hàng hoàn tất trong cả hai chu kỳ, không có mất dữ liệu. Đội tiếp thị đề nghị mở rộng vì “75% đã hoàn tất”.

**Đầu ra:** Tính tỷ lệ đúng cho tiêu chí đặt trước, nêu quyết định mở rộng hay chưa và giải thích vì sao số 75% dễ gây hiểu sai. Đề xuất hai kiểm tra tiếp theo mà không tự bịa nguyên nhân bỏ dở; nêu giới hạn của kết luận từ mẫu này.

### Bài 3. Xử lý biên trong kế hoạch ngừng tính năng

Một tính năng tích hợp gửi tệp cũ có 40 tài khoản từng được cấp quyền. Trong đó 6 tài khoản vẫn dùng ở chu kỳ gần nhất; 3 trong 6 chạy tác vụ tự động, 2 trong 6 còn gói trả trước. Các nhóm có thể trùng nhau. Tính năng xuất tệp thay thế đã sẵn có nhưng một tài khoản đang hoạt động bị lỗi phân quyền nên chưa xuất được. Nhóm đề xuất dừng sau bốn tuần, chưa kiểm tra các cam kết liên quan.

**Đầu ra:** Viết kế hoạch chuyển đổi theo thứ tự, có người phụ trách và bằng chứng hoàn thành từng chặng; tách mốc đề xuất khỏi mốc được chấp thuận. Nêu điều kiện được tắt, cách xử lý tài khoản chưa xuất được và các điểm chưa đủ dữ kiện để kết luận. Không cộng 6, 3 và 2 thành số tài khoản bị ảnh hưởng.

### Bài 4. Thiết kế hướng đi từ khám phá đến kết thúc

Một nhóm đang cân nhắc sản phẩm hỗ trợ đặt lịch cho các cơ sở dạy kỹ năng quy mô nhỏ. Ý tưởng hiện tại là xây ngay lịch tự động, thanh toán, nhắc lịch và quản lý nhiều chi nhánh. Nhóm chỉ biết một vài chủ cơ sở than phiền việc đổi lịch qua tin nhắn mất công; chưa có quan sát hành vi, dữ liệu về số lần đổi hoặc bằng chứng về nhu cầu thanh toán trong sản phẩm.

**Đầu ra:** Hãy lập một bản định hướng ngắn, gồm:

1. Một phát biểu vấn đề tách khỏi danh sách tính năng, với các điểm chưa biết được ghi rõ.
2. Hai giả định quan trọng và giả định cần kiểm tra trước, kèm lý do.
3. Một thử nghiệm ban đầu: đối tượng, cách quan sát, thước đo, tiêu chí quyết định đặt trước và giới hạn kết luận.
4. Phạm vi đầu tiên tạo được một kết quả trọn vẹn, kèm phần chưa làm.
5. Một mục tiêu ra mắt, một chỉ số kết quả và hai rào chắn.
6. Hai dấu hiệu khiến nhóm nên cân nhắc đổi hướng hoặc dừng, thay vì tự động thêm tính năng.
7. Những nhóm việc phải chuẩn bị nếu sau này ngừng cung cấp dịch vụ.

Không có dữ kiện về mức sẵn lòng trả, số lượng cơ sở hoặc tác động doanh thu. Không tự trình bày các số đó như sự thật. Nếu dùng con số làm ngưỡng thử nghiệm, hãy ghi đó là đề xuất cần thống nhất trước khi chạy.

## Câu hỏi tự kiểm tra

1. Vì sao doanh thu chậm lại chưa đủ để kết luận sản phẩm đã đến lúc ngừng cung cấp?
2. Tiêu chí chấp nhận khác tiêu chí thành công ở điểm nào? Một chức năng đạt nghiệm thu có thể chưa tạo giá trị không?
3. Một thử nghiệm giá trị không đạt có luôn buộc nhóm dừng toàn bộ sản phẩm không? Vì sao?
4. Điều gì xảy ra với quyết định mở rộng nếu chỉ số kết quả tăng nhưng xuất hiện sự cố mất dữ liệu nghiêm trọng?
5. Vì sao bỏ một tính năng không đồng nghĩa toàn bộ sản phẩm đã bước vào chặng kết thúc?
6. Khi cân nhắc tiếp tục đầu tư, vì sao số tiền đã chi không phải lý do đủ mạnh để tiếp tục?

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

### Bài 1

| Việc | Phân loại và lý do |
|---|---|
| A | Có mốc bàn giao của dự án; hoàn thành biểu mẫu chỉ chứng minh phần phạm vi đó đã được cung cấp |
| B | Trách nhiệm sản phẩm sau bàn giao; phải xác minh người dùng và bộ phận mua nhận được kết quả xuyên suốt |
| C | Quyết định vòng đời ở cấp tính năng hoặc kênh; cần kiểm tra người còn phụ thuộc trước khi bỏ kênh cũ |

Một chỉ số kết quả đề xuất là **số yêu cầu được bộ phận mua tiếp nhận mà không trả lại do thiếu thông tin trong tuần / tổng yêu cầu được gửi trong tuần**, chốt sau khoảng xử lý đã thống nhất và chỉ đếm mỗi yêu cầu một lần. Nêu rõ cách xử lý yêu cầu còn chờ, không tự coi chúng đã đạt. Rào chắn có thể là số yêu cầu được tiếp nhận sai thẩm quyền; không tăng tỷ lệ hợp lệ bằng cách bỏ kiểm tra phê duyệt. Chỉ số này gần kết quả công việc hơn số trường nhập liệu, nhưng vẫn chưa đủ để kết luận toàn bộ quy trình mua sắm thành công.

### Bài 2

Tỷ lệ đúng là **7/12 ≈ 58,3%**, thấp hơn điều kiện tối thiểu **8/12 ≈ 66,7%**. Con số 75% là 9/12 ở chu kỳ đầu, không phải hoàn tất ở cả hai chu kỳ. Rào chắn không mất dữ liệu đạt, nhưng điều kiện kết quả chưa đạt nên **chưa mở rộng theo quy tắc đã đặt**.

Hai kiểm tra tiếp theo: (1) đối chiếu sự kiện và danh sách cửa hàng của từng chu kỳ để chắc chắn việc “hoàn tất” được ghi đúng, không trùng hoặc thiếu; (2) quan sát hoặc hỏi về lần bỏ dở thực tế của các cửa hàng không hoàn tất lặp lại để hình thành giả thuyết nguyên nhân. Sau đó mới chọn thay đổi để thử lại, có câu hỏi và tiêu chí riêng. Mẫu 12 cửa hàng không đủ để suy ra quy mô thị trường hoặc khẳng định nguyên nhân nhân quả; kết quả chỉ không đạt điều kiện của thử nghiệm này.

### Bài 3

| Thứ tự | Việc và người phụ trách | Bằng chứng / cổng quyết định |
|---|---|---|
| 1 | Sản phẩm cùng vận hành rà soát cả 40 tài khoản, ưu tiên xác minh 6 tài khoản còn hoạt động và các tích hợp | Danh sách từng tài khoản với nhu cầu, phụ thuộc, cách liên hệ; nhóm 3 và 2 là thuộc tính trong nhóm 6, không phải nhóm cộng thêm |
| 2 | Người phụ trách cam kết kiểm tra gói trả trước và nghĩa vụ; hỗ trợ cùng kỹ thuật kiểm thử phương án thay thế | Phương án xử lý cam kết được xác nhận; từng tài khoản đủ quyền xuất được dữ liệu sử dụng được; mốc bốn tuần vẫn là đề xuất nếu chưa qua cổng này |
| 3 | Vận hành chuẩn bị thông báo về thay đổi, mốc đã được chấp thuận, lựa chọn thay thế, dữ liệu và kênh trợ giúp; hỗ trợ hướng dẫn chuyển đổi | Xác nhận thông tin đã đến đúng đối tượng cần thiết; người dùng và tác vụ tự động đã có lộ trình chuyển, không chỉ bằng chứng đã gửi thư |
| 4 | Kỹ thuật cùng chủ tài khoản chạy thử đường xuất mới và chuyển tác vụ; chuyên gia phụ trách dữ liệu xác nhận cách lưu/xóa phù hợp | Không còn tác vụ phụ thuộc chưa xử lý; dữ liệu chuyển đúng quyền, kết quả được xác nhận; không mặc định kết thúc là xóa mọi dữ liệu |
| 5 | Người có thẩm quyền quyết định tắt, vận hành theo dõi hậu chuyển đổi | Đủ bằng chứng qua các cổng, người phụ trách hỗ trợ còn rõ; có bản ghi quyết định, vấn đề còn lại và cách xử lý |

Tài khoản lỗi phân quyền là ngoại lệ chặn việc coi chuyển đổi đã xong. Phải xác minh quyền, sửa lỗi hoặc cung cấp đường xuất có kiểm soát, không mở quyền rộng cho mọi người để chạy kịp mốc. Nếu không kịp, người quyết định cân nhắc điều chỉnh phạm vi hoặc mốc dừng và thông báo lại. Chưa đủ dữ kiện để kết luận thời hạn thông báo, hoàn tiền, thời hạn lưu dữ liệu hoặc tất cả 34 tài khoản không còn hoạt động đều không còn quyền lợi; phải kiểm tra, không tự điền quy định chung.

### Bài 4

Các điểm tự đối chiếu cho bảy đầu ra:

- Phát biểu vấn đề tốt tập trung vào việc đổi lịch, người tham gia và hậu quả cần xác minh; không khẳng định ngay rằng lịch tự động là giải pháp duy nhất.
- Một giả định sớm đáng kiểm tra là mức độ thường xuyên và ảnh hưởng của việc đổi lịch trong một phân khúc cụ thể. Giả định khác có thể là chủ cơ sở, giáo viên và học viên sẵn sàng cập nhật vào cùng một quy trình.
- Nghiên cứu ban đầu có thể quan sát các lần đổi lịch thực tế và thử một quy trình xác nhận nhỏ. Lời hứa sẽ dùng không thay cho quan sát sử dụng. Mẫu nhỏ chưa chứng minh quy mô thị trường.
- Phạm vi đầu có thể chỉ giúp hoàn tất một lần đổi lịch và xác nhận với bên liên quan. Thanh toán và nhiều chi nhánh có thể nằm ngoài phạm vi nếu chưa cần để kiểm chứng giá trị đó.
- Chỉ số kết quả có thể gắn với lần đổi lịch được xác nhận đúng mà không phải xử lý lại. Rào chắn có thể kiểm tra lịch bị trùng và công sức hỗ trợ. Mỗi chỉ số vẫn cần mẫu số, thời gian và định nghĩa trước khi sử dụng.
- Nếu vấn đề ít ảnh hưởng hoặc quy trình mới làm người dùng tốn công hơn mà không đem lại lợi ích tương xứng, nhóm cần xem lại hướng đi. Không nên giải thích mọi kết quả xấu là “thiếu thêm một tính năng”.
- Kế hoạch kết thúc cần xét lịch còn hiệu lực, thông báo, dữ liệu, nghĩa vụ với khách hàng, chuyển đổi và các hệ thống phụ thuộc, không chỉ tắt đăng nhập.

Một thử nghiệm cụ thể **đề xuất để nhóm thống nhất trước khi chạy**, không phải dữ kiện thị trường: chọn 6 cơ sở một địa điểm có nhu cầu đổi lịch thực trong hai tuần quan sát; thử quy trình gửi yêu cầu đổi và xác nhận với giáo viên, học viên. Tiêu chí tiếp tục là ít nhất 4/6 cơ sở tự hoàn tất hai lần đổi lịch mà không phải hỗ trợ trực tiếp, không có lịch trùng do quy trình mới và ghi được thời gian hỗ trợ từng cơ sở. Nếu ít cơ sở phát sinh đủ hai lần đổi, ghi chưa đủ cơ hội quan sát thay vì đổi ngưỡng sau kết quả. Chỉ thử nhánh đổi lịch, chưa làm thanh toán hoặc nhiều chi nhánh; mẫu này chưa xác nhận sẵn lòng trả hoặc nhu cầu của cả thị trường.

Mẫu phát biểu vấn đề: “Khi cần đổi một buổi học, chủ cơ sở một địa điểm cần xác nhận lịch mới với giáo viên và học viên, nhưng phải lần theo nhiều tin nhắn; mức thường xuyên, công sức và số lỗi hiện chưa được xác minh.” Kiểm tra mức ảnh hưởng trước vì nếu vấn đề không đáng giải quyết, việc kiểm thử thêm tính năng không cứu được hướng đầu tư. Mục tiêu ra mắt nhỏ là hoàn tất đổi lịch mà không cần nhắn xác nhận lại; chỉ số là số lần đổi được tất cả bên liên quan xác nhận và không phải sửa do sai thông tin / tổng yêu cầu đổi phát sinh trong hai tuần ở nhóm đã chọn, mỗi yêu cầu đếm một lần và các yêu cầu còn chờ được báo riêng. Hai rào chắn là lịch trùng do quy trình mới và phút hỗ trợ trên mỗi cơ sở; mức công hỗ trợ chấp nhận được phải chốt trước khi chạy. Cách viết này biến ý tưởng thành quyết định có thể kiểm tra, không khẳng định nhu cầu thanh toán khi chưa có bằng chứng.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. Doanh thu có thể đổi vì mùa vụ, kênh hoặc chất lượng. Cần xem nhu cầu còn tồn tại, kết quả theo nhóm người dùng, chi phí và các phương án thay thế trước khi kết luận; nhãn “suy giảm” không tự ra quyết định thay nhóm.
2. Tiêu chí chấp nhận xác nhận hành vi được cung cấp đúng; tiêu chí thành công xác nhận kết quả cần đạt sau sử dụng. Xuất tệp chạy đúng vẫn có thể không giúp đối chiếu nếu dữ liệu khó dùng, nên nghiệm thu chức năng không thay cho đo giá trị.
3. Không. Kết quả có thể bác bỏ một giải pháp hoặc giả định trong một phân khúc, chưa bác bỏ mọi vấn đề của sản phẩm. Nhóm có thể sửa giả thuyết, đổi hướng hoặc dừng tùy bằng chứng và giá trị tương lai; không mặc định phải tiếp tục xây.
4. Rào chắn nghiêm trọng có thể yêu cầu dừng mở rộng, xử lý và xác minh khắc phục ngay. Chỉ số chính tốt không bù được mất dữ liệu; nhóm cần dùng quyền xử lý sự cố đã phân công thay vì chờ đủ chu kỳ kinh doanh.
5. Một tính năng là một khả năng trong sản phẩm. Bỏ kênh tích hợp cũ có thể giữ hoặc tăng giá trị tổng thể nếu người dùng chuyển được sang cách phù hợp hơn; vẫn phải quản trị nghĩa vụ của phần bị bỏ.
6. Chi phí đã chi không thu hồi được bằng cách chi thêm. Quyết định nên dựa trên lợi ích và chi phí còn ở phía trước, rủi ro và chi phí cơ hội; bài học từ chi phí cũ là bằng chứng, không phải nghĩa vụ tiếp tục.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Phát biểu vấn đề nêu được người dùng, tình huống và hậu quả; phần chưa có bằng chứng được đánh dấu là giả định.
- [ ] Phân biệt rõ quyết định ở cấp sản phẩm, dự án, tính năng hoặc kênh; không gán kết luận của một cấp cho mọi cấp.
- [ ] Giả định rủi ro nhất có câu hỏi kiểm chứng, đối tượng, thời gian và tiêu chí tiếp tục / điều chỉnh / dừng đặt trước.
- [ ] Phạm vi đầu tiên tạo được một kết quả đầu cuối, nêu rõ phần chưa làm và trường hợp rỗng, lỗi hoặc thiếu quyền.
- [ ] Mỗi ưu tiên quan trọng nối được với mục tiêu, bằng chứng, chi phí duy trì và điều kiện thay đổi lộ trình.
- [ ] Chỉ số kết quả có hành vi, đơn vị đếm, mẫu số, chu kỳ và cách loại trừ hoặc chống đếm trùng được kiểm tra.
- [ ] Kế hoạch ra mắt chỉ rõ nhóm mở trước, người theo dõi, điều kiện mở rộng và cách xử lý nếu vi phạm rào chắn.
- [ ] Quyết định vận hành xem cả nhóm người dùng theo thời điểm, phản hồi, chất lượng và chi phí; không chỉ dựa vào số tổng.
- [ ] Kế hoạch ngừng cung cấp kiểm tra người phụ thuộc, tác vụ tự động, thông báo, cam kết và quyền xuất / lưu / xóa dữ liệu với người phụ trách phù hợp.
- [ ] Trường hợp chưa chuyển đổi được có chủ sở hữu, phương án xử lý và cổng quyết định rõ trước khi tắt; bản ghi quyết định nêu bằng chứng cùng thời điểm xem lại.

## Kết luận

Quản trị sản phẩm xuyên suốt vòng đời là giữ liên kết giữa vấn đề thật, lựa chọn đầu tư và giá trị được tạo ra. Ở mỗi chặng, hãy hỏi: **chúng ta đang giúp ai đạt kết quả gì, bằng chứng nào hỗ trợ quyết định, điều gì còn chưa chắc chắn và khi nào phải xem lại?**

Một nhóm sản phẩm hiệu quả không chỉ biết đưa thứ mới ra thị trường. Nhóm còn biết học trước khi đầu tư lớn, đo sau khi cung cấp, điều chỉnh khi giả định sai và kết thúc có trách nhiệm khi không nên tiếp tục.

## Tài liệu tham khảo

Các tài liệu dưới đây là hướng dẫn chính thức về dịch vụ số của Chính phủ Anh, dùng để đối chiếu tư duy vòng đời. Quy trình phê duyệt hoặc nghĩa vụ riêng của GOV.UK không tự áp dụng cho mọi tổ chức hoặc thị trường.

1. [GOV.UK Service Manual: How the discovery phase works](https://www.gov.uk/service-manual/agile-delivery/how-the-discovery-phase-works). Tra cứu cách xác định vấn đề, ràng buộc và điều cần học trước khi quyết định đầu tư tiếp.
2. [GOV.UK Service Manual: How the live phase works](https://www.gov.uk/service-manual/agile-delivery/how-the-live-phase-works). Tra cứu trách nhiệm vận hành bền vững, cải tiến, chất lượng và đo lường sau khi dịch vụ đi vào sử dụng.
3. [GOV.UK Service Manual: Retiring your service](https://www.gov.uk/service-manual/agile-delivery/retiring-your-service). Tra cứu việc xem xét nhu cầu còn lại, thông báo, chuyển hướng người dùng và bảo vệ thông tin khi kết thúc dịch vụ.
