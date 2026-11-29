# Đưa ví dụ mẫu và phân biệt zero-shot với few-shot

Khi gọi mô hình qua Spring AI, ứng dụng có thể chỉ mô tả nhiệm vụ cần làm hoặc cung cấp thêm một số ví dụ gồm đầu vào và đầu ra mong muốn. Cách thứ nhất thường được gọi là *zero-shot prompting*; cách thứ hai là *few-shot prompting*. Ví dụ mẫu giúp mô hình nhận ra định dạng, cách phân loại hoặc quy tắc biến đổi mà ứng dụng mong muốn ngay trong ngữ cảnh của lần gọi hiện tại.

Spring AI biểu diễn request bằng `Prompt`, các message như `SystemMessage`, `UserMessage`, `AssistantMessage` và các tùy chọn `ChatOptions`. Có thể dùng `ChatModel` để tạo danh sách message tường minh hoặc dùng `ChatClient` và `PromptTemplate` để dựng nội dung linh hoạt. Bài học này giải thích khi nào nên dùng zero-shot, one-shot hoặc few-shot, cách chọn ví dụ và cách đánh giá hiệu quả mà không làm prompt quá dài hoặc rò rỉ dữ liệu.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt zero-shot, one-shot và few-shot prompting.
- Giải thích cách ví dụ mẫu hướng dẫn model trong ngữ cảnh của một request.
- Chọn ví dụ đại diện, nhất quán và phù hợp với tác vụ.
- Tạo few-shot prompt bằng các message có role hoặc bằng template trong Spring AI.
- Cân đối số lượng ví dụ với ngân sách token, độ trễ và chi phí.
- Tránh rò rỉ dữ liệu, ví dụ sai nhãn và prompt injection qua nội dung mẫu.
- So sánh zero-shot và few-shot bằng bộ dữ liệu đánh giá độc lập.

## 1. Zero-shot, one-shot và few-shot là gì?

### Zero-shot prompting

Zero-shot là cách yêu cầu model thực hiện một nhiệm vụ mà không đưa ví dụ minh họa đầu vào/đầu ra. Prompt chỉ nêu vai trò, hướng dẫn, dữ liệu cần xử lý và định dạng kết quả.

Ví dụ phân loại yêu cầu hỗ trợ:

```text
Bạn là bộ phân loại yêu cầu hỗ trợ.
Chọn đúng một nhãn: BILLING, DELIVERY hoặc ACCOUNT.
Chỉ trả về tên nhãn, không giải thích.

Nội dung: Tôi chưa nhận được đơn hàng dù ứng dụng báo đã giao.
```

Model phải suy ra ý nghĩa của các nhãn từ mô tả trong prompt và kiến thức đã học. Zero-shot phù hợp khi nhiệm vụ quen thuộc, hướng dẫn đủ rõ và định dạng đầu ra đơn giản.

### One-shot prompting

One-shot là cách cung cấp một cặp ví dụ đầu vào/đầu ra trước yêu cầu thật. Ví dụ duy nhất giúp model nhìn thấy một mẫu hoàn chỉnh về cách áp dụng hướng dẫn.

```text
Nhiệm vụ: Phân loại yêu cầu hỗ trợ thành BILLING, DELIVERY hoặc ACCOUNT.

Ví dụ:
Nội dung: Tôi bị trừ tiền hai lần cho cùng một đơn hàng.
Nhãn: BILLING

Yêu cầu cần phân loại:
Nội dung: Tôi chưa nhận được đơn hàng dù ứng dụng báo đã giao.
Nhãn:
```

One-shot có thể giúp làm rõ cách trình bày, nhưng một ví dụ không thể đại diện đầy đủ cho mọi trường hợp. Nếu ví dụ quá đặc thù, model có thể bắt chước bề mặt của ví dụ thay vì áp dụng đúng quy tắc.

### Few-shot prompting

Few-shot là cách cung cấp một số ít ví dụ trước yêu cầu thật. Mỗi ví dụ thường gồm đầu vào và đầu ra đúng theo hợp đồng của tác vụ.

```text
Nhiệm vụ: Phân loại yêu cầu hỗ trợ thành BILLING, DELIVERY hoặc ACCOUNT.

Ví dụ 1:
Nội dung: Tôi bị trừ tiền hai lần cho cùng một đơn hàng.
Nhãn: BILLING

Ví dụ 2:
Nội dung: Đơn hàng vẫn chưa tới dù đã quá ngày giao dự kiến.
Nhãn: DELIVERY

Ví dụ 3:
Nội dung: Tôi không thể đăng nhập sau khi đặt lại mật khẩu.
Nhãn: ACCOUNT

Yêu cầu cần phân loại:
Nội dung: Tôi chưa nhận được đơn hàng dù ứng dụng báo đã giao.
Nhãn:
```

Ba ví dụ cho model thấy ranh giới giữa các nhãn rõ hơn. Tuy nhiên, ví dụ mẫu không thay đổi trọng số hay huấn luyện lại model. Chúng chỉ được cung cấp trong ngữ cảnh của request; request tiếp theo phải gửi lại ví dụ nếu muốn tiếp tục sử dụng chúng.

### So sánh nhanh

| Cách prompting | Số ví dụ minh họa | Điểm mạnh | Hạn chế |
|---|---:|---|---|
| Zero-shot | 0 | Prompt ngắn, ít token, dễ bảo trì | Model có thể hiểu khác kỳ vọng nếu hướng dẫn mơ hồ |
| One-shot | 1 | Minh họa một mẫu đầu ra cụ thể | Một ví dụ có thể không đại diện cho các trường hợp khác |
| Few-shot | Một vài ví dụ | Làm rõ quy tắc, định dạng và ranh giới giữa các trường hợp | Tốn token, cần chọn và duy trì ví dụ chất lượng |

Không có số lượng ví dụ cố định phù hợp cho mọi model và tác vụ. Hãy bắt đầu bằng zero-shot, thêm một ví dụ nếu cần làm rõ định dạng, rồi chỉ tăng số ví dụ khi đánh giá cho thấy lợi ích thực tế.

## 2. Ví dụ mẫu hoạt động như thế nào?

Model đọc các ví dụ như một phần của ngữ cảnh hiện tại và nhận ra mẫu quan hệ giữa đầu vào, hướng dẫn và đầu ra. Trong tác vụ phân loại, ví dụ thể hiện cách ánh xạ một mô tả sang nhãn. Trong tác vụ trích xuất, ví dụ thể hiện cách chuyển văn bản sang JSON. Trong tác vụ viết lại, ví dụ thể hiện phong cách hoặc mức độ chi tiết mong muốn.

Ví dụ không phải luật được thực thi bằng code. Model có thể vẫn dự đoán sai, đặc biệt khi ví dụ mâu thuẫn, thiếu đại diện hoặc không bao phủ trường hợp mới. Ứng dụng phải xác thực đầu ra theo schema và quy tắc nghiệp vụ.

### Ví dụ về tác vụ trích xuất

Giả sử ứng dụng cần trích xuất mã đơn hàng và ngày giao từ câu văn. Một few-shot prompt có thể cung cấp:

| Đầu vào mẫu | Đầu ra mong muốn |
|---|---|
| “Đơn DH-1023 dự kiến giao ngày 12/06/2026.” | `{"orderId":"DH-1023","deliveryDate":"2026-06-12"}` |
| “Mã đơn DH-2044 sẽ tới vào 3 tháng 7 năm 2026.” | `{"orderId":"DH-2044","deliveryDate":"2026-07-03"}` |

Các ví dụ cho model thấy định dạng mã đơn hàng và quy tắc chuẩn hóa ngày. Prompt cần nêu rõ múi giờ hoặc quy tắc ngày nếu dữ liệu nghiệp vụ yêu cầu. Backend vẫn phải parse JSON, kiểm tra định dạng ngày và xác minh mã đơn hàng có tồn tại.

### Ví dụ về tác vụ viết lại

Nếu muốn model viết lại nội dung hỗ trợ khách hàng với giọng điệu lịch sự, ví dụ có thể thể hiện cách giữ nguyên ý nhưng thay đổi cách diễn đạt. Nên chọn ví dụ có độ dài và sắc thái đa dạng để model hiểu phong cách tổng thể, tránh sao chép một câu trả lời mẫu cho mọi tình huống.

## 3. Chọn ví dụ few-shot có chất lượng

Chất lượng ví dụ quan trọng hơn số lượng. Một bộ ví dụ tốt nên có các đặc điểm sau:

1. **Đúng với mục tiêu**: mỗi ví dụ thể hiện chính xác quy tắc mà model cần áp dụng.
2. **Đại diện**: bao phủ các loại đầu vào thường gặp và các nhãn quan trọng.
3. **Đủ đa dạng**: không chỉ lặp lại những ví dụ gần như giống nhau.
4. **Nhất quán**: cùng một loại đầu vào phải tuân theo cùng một quy tắc đầu ra.
5. **Rõ ràng**: đầu vào và đầu ra được phân tách dễ nhận biết.
6. **An toàn**: không chứa secret, dữ liệu cá nhân thật hoặc nội dung không được phép gửi tới provider.

### Bao phủ các trường hợp quan trọng

Với bài toán phân loại, nên chọn ví dụ cho từng nhãn. Nếu có nhãn ít xuất hiện nhưng quan trọng, hãy đưa vào ít nhất một ví dụ phù hợp. Nếu model cần phân biệt hai nhóm gần nhau, chọn ví dụ làm rõ ranh giới giữa chúng.

Ví dụ phân loại yêu cầu:

- “Tôi muốn đổi số điện thoại đăng nhập.” → `ACCOUNT`
- “Tôi muốn biết hóa đơn tháng này.” → `BILLING`
- “Tài xế chưa đến lấy hàng.” → `DELIVERY`

Nếu chỉ đưa ví dụ về `BILLING`, model có thể thiên lệch về nhãn đó. Cân bằng số ví dụ là một điểm khởi đầu hữu ích, nhưng số lượng cuối cùng nên dựa trên phân bố và mức độ quan trọng của các trường hợp trong dữ liệu thực tế.

### Dùng ví dụ gần với dữ liệu thật

Ví dụ nên phản ánh ngôn ngữ, cách viết tắt, lỗi chính tả, định dạng ngày và mức độ dài ngắn mà ứng dụng thường gặp. Nếu hệ thống xử lý tiếng Việt, không nên chỉ dùng ví dụ tiếng Anh. Nếu người dùng thường nhập mã đơn hàng hoặc ký hiệu, ví dụ cũng nên có dạng dữ liệu tương tự.

Không cần sao chép dữ liệu production. Có thể tạo dữ liệu tổng hợp giữ nguyên cấu trúc và đặc điểm cần thiết mà không chứa thông tin nhận dạng thật.

### Thêm ví dụ cho trường hợp biên

Ví dụ trường hợp biên giúp làm rõ cách xử lý khi dữ liệu thiếu, mơ hồ hoặc không thuộc nhóm đã biết. Chẳng hạn, nếu không thể xác định nhãn, đầu ra có thể là `OTHER` hoặc `NEED_REVIEW` theo hợp đồng của ứng dụng.

Không đưa ví dụ trường hợp biên nếu chưa xác định quy tắc xử lý. Trước hết, nghiệp vụ phải quyết định hành vi mong muốn; sau đó ví dụ mới minh họa quy tắc đó.

### Tránh ví dụ mâu thuẫn

Nếu hai ví dụ có đầu vào gần như giống nhau nhưng đầu ra khác nhau mà không giải thích được khác biệt, model sẽ nhận tín hiệu không nhất quán. Hãy rà soát nhãn, định dạng và hướng dẫn của từng ví dụ. Nếu hai trường hợp thực sự khác nhau do một điều kiện nghiệp vụ, hãy thể hiện điều kiện đó rõ ràng trong dữ liệu hoặc chỉ dẫn.

## 4. Dùng message roles để biểu diễn few-shot trong Spring AI

Một cách rõ ràng là đưa mỗi ví dụ thành một cặp `UserMessage` và `AssistantMessage`, sau đó thêm user message cuối cùng chứa dữ liệu cần xử lý. Cách này giữ cấu trúc hội thoại và phân biệt đầu vào với đầu ra mẫu.

Ví dụ phân loại ticket:

```java
List<Message> messages = List.of(
    new SystemMessage("""
        Phân loại yêu cầu hỗ trợ thành đúng một nhãn:
        BILLING, DELIVERY hoặc ACCOUNT.
        Chỉ trả về tên nhãn, không giải thích.
        """),

    new UserMessage("Nội dung: Tôi bị trừ tiền hai lần cho một đơn hàng."),
    new AssistantMessage("BILLING"),

    new UserMessage("Nội dung: Đơn hàng chưa tới dù đã quá ngày giao."),
    new AssistantMessage("DELIVERY"),

    new UserMessage("Nội dung: Tôi không thể đăng nhập vào tài khoản."),
    new AssistantMessage("ACCOUNT"),

    new UserMessage("Nội dung: Ứng dụng báo đã giao nhưng tôi chưa nhận được hàng.")
);

Prompt prompt = new Prompt(messages);
ChatResponse response = chatModel.call(prompt);
String predictedLabel = response.getResult().getOutput().getText();
```

Các message đầu tiên cung cấp chỉ dẫn; những cặp user/assistant tiếp theo là ví dụ; message user cuối cùng là yêu cầu thật. Khi dùng API này, cần import các kiểu message và `Prompt`, `ChatModel`, `ChatResponse` tương ứng với phiên bản Spring AI của dự án.

Sau khi nhận kết quả, backend nên chuẩn hóa và xác thực nhãn:

```java
Set<String> allowedLabels = Set.of("BILLING", "DELIVERY", "ACCOUNT");
String label = predictedLabel == null ? "" : predictedLabel.trim();

if (!allowedLabels.contains(label)) {
    throw new InvalidModelOutputException("Model returned an unsupported label");
}
```

Đoạn kiểm tra này minh họa việc xác thực đầu ra. Không dùng trực tiếp nội dung model trả về làm tên bảng, câu SQL, quyền truy cập hoặc lệnh thực thi.

## 5. Dùng `ChatClient` và template để chèn ví dụ

Nếu các ví dụ được lưu dưới dạng một đoạn văn bản, có thể chèn chúng vào user template cùng với dữ liệu cần xử lý. Cách này tiện khi danh sách ví dụ được chọn động hoặc được lưu trong resource.

```java
private static final String USER_TEMPLATE = """
    Hãy phân loại nội dung theo đúng các nhãn đã nêu trong chỉ dẫn.

    Các ví dụ:
    {examples}

    Nội dung cần phân loại:
    {input}

    Chỉ trả về tên nhãn.
    """;

String examples = """
    Ví dụ 1
    Nội dung: Tôi bị trừ tiền hai lần cho một đơn hàng.
    Nhãn: BILLING

    Ví dụ 2
    Nội dung: Đơn hàng chưa tới dù đã quá ngày giao.
    Nhãn: DELIVERY

    Ví dụ 3
    Nội dung: Tôi không thể đăng nhập vào tài khoản.
    Nhãn: ACCOUNT
    """;

ChatResponse response = chatClient.prompt()
    .system("""
        Bạn là bộ phân loại yêu cầu hỗ trợ.
        Các nhãn hợp lệ là BILLING, DELIVERY và ACCOUNT.
        Nếu không đủ thông tin, hãy trả về NEED_REVIEW.
        """)
    .user(user -> user.text(USER_TEMPLATE)
        .param("examples", examples)
        .param("input", validatedInput))
    .call()
    .chatResponse();
```

Trong ví dụ này, các cặp mẫu nằm trong nội dung user message. Đây vẫn là few-shot prompting vì model nhận các ví dụ đầu vào/đầu ra trước yêu cầu thật. Nếu muốn giữ role riêng cho từng ví dụ, hãy dùng danh sách `Message` như phần trước.

Với template có tham số, hãy kiểm tra tham số trước khi render. Không đưa nguyên văn ví dụ từ người dùng hoặc nguồn chưa được kiểm duyệt vào prompt chỉ vì chúng có định dạng giống ví dụ mẫu.

## 6. Chọn ví dụ tĩnh hay chọn động?

### Bộ ví dụ tĩnh

Bộ ví dụ tĩnh được định nghĩa cùng ứng dụng hoặc lưu trong resource đã được review. Cách này phù hợp khi:

- Tác vụ có phạm vi ổn định.
- Số trường hợp quan trọng không quá lớn.
- Muốn kết quả dễ tái lập giữa các request.
- Cần review và version ví dụ cùng mã nguồn.

Ưu điểm là dễ kiểm soát và kiểm thử. Hạn chế là cùng một bộ ví dụ được gửi cho mọi request, kể cả khi một số ví dụ không liên quan.

### Chọn ví dụ động

Với bộ ví dụ lớn, ứng dụng có thể chọn một nhóm ví dụ phù hợp với đầu vào hiện tại. Ví dụ, một bộ phân loại đa lĩnh vực có thể tìm các ví dụ gần với câu hỏi mới theo loại yêu cầu hoặc độ tương đồng ngữ nghĩa.

Quy trình chọn động có thể gồm:

1. Chuẩn hóa đầu vào và xác định loại tác vụ.
2. Tìm ví dụ ứng viên từ kho đã được phê duyệt.
3. Lọc theo phiên bản policy, ngôn ngữ, nhãn và quyền sử dụng.
4. Xếp hạng theo mức liên quan và chọn số lượng giới hạn.
5. Kiểm tra trùng lặp, độ cân bằng và ngân sách token.
6. Đưa ví dụ đã chọn vào prompt và ghi nhận mã phiên bản/ID của bộ ví dụ.

Chọn động có thể tăng tính liên quan, nhưng làm hệ thống phức tạp hơn. Cần kiểm thử cả bộ chọn ví dụ và prompt cuối cùng. Nếu ví dụ lấy từ dữ liệu người dùng hoặc tài liệu ngoài, phải kiểm tra quyền, loại bỏ dữ liệu nhạy cảm và coi nội dung là không đáng tin cậy.

## 7. Chọn số lượng ví dụ và quản lý token budget

Mỗi ví dụ đều làm tăng số token đầu vào. Prompt few-shot có thể bao gồm system instruction, các cặp ví dụ, câu hỏi thật, lịch sử hội thoại, dữ liệu RAG và tool definitions. Nếu đưa quá nhiều ví dụ, ứng dụng có thể vượt context window hoặc làm giảm chỗ dành cho dữ liệu thật và câu trả lời.

Hãy cân nhắc:

- Độ phức tạp của tác vụ và số trường hợp cần minh họa.
- Độ dài của từng ví dụ.
- Mức liên quan giữa ví dụ và input hiện tại.
- Context window và giới hạn input của model.
- Ngân sách dành cho output và phần dự phòng.
- Chi phí và độ trễ khi request được gửi thường xuyên.

Một chiến lược thực tế là bắt đầu với 2–4 ví dụ ngắn, đo chất lượng trên tập đánh giá rồi thử tăng hoặc giảm số lượng. Con số này chỉ là điểm bắt đầu, không phải quy tắc chung. Nếu 2 ví dụ đủ làm rõ tác vụ, thêm 10 ví dụ không nhất thiết cải thiện kết quả.

Ưu tiên loại bỏ ví dụ trùng lặp hoặc ít liên quan trước. Có thể rút gọn phần mô tả không cần thiết nhưng phải giữ nguyên tín hiệu đầu vào/đầu ra quan trọng. Không cắt ngẫu nhiên một ví dụ ở giữa vì có thể làm mất nhãn hoặc khiến cặp mẫu trở nên mơ hồ.

## 8. Khi nào nên dùng zero-shot và khi nào nên dùng few-shot?

| Tình huống | Cách bắt đầu | Lý do |
|---|---|---|
| Hỏi đáp kiến thức phổ biến, hướng dẫn rõ | Zero-shot | Không cần ví dụ để mô tả nhiệm vụ |
| Đầu ra cần một định dạng cụ thể nhưng đơn giản | Zero-shot hoặc one-shot | Một ví dụ có thể làm rõ định dạng |
| Phân loại theo nhãn nội bộ | Few-shot | Ví dụ thể hiện ranh giới nhãn đặc thù |
| Trích xuất theo schema riêng | One-shot/few-shot | Ví dụ thể hiện cách chuẩn hóa dữ liệu |
| Viết lại theo phong cách thương hiệu | Few-shot | Ví dụ giúp thể hiện giọng điệu và mức độ chi tiết |
| Tác vụ có nhiều trường hợp biên | Few-shot có chọn lọc | Cần minh họa các ranh giới quan trọng |
| Prompt đã dài hoặc context gần giới hạn | Zero-shot hoặc ít ví dụ | Giữ ngân sách cho dữ liệu thật |

Không nên chọn few-shot chỉ vì nó nghe có vẻ nâng cao. Nếu zero-shot đã đáp ứng chất lượng và độ ổn định, giữ prompt ngắn giúp giảm chi phí, độ trễ và công sức bảo trì.

## 9. Những rủi ro khi dùng ví dụ mẫu

### Ví dụ sai tạo tín hiệu sai

Model có thể học theo mẫu sai. Trước khi đưa ví dụ vào production, cần review đầu ra kỳ vọng và xác nhận quy tắc nghiệp vụ. Không dùng ví dụ chỉ vì chúng được model tạo ra; nội dung sinh tự động cần được kiểm tra.

### Ví dụ không đại diện gây thiên lệch

Nếu tất cả ví dụ đều thuộc một nhãn, một ngôn ngữ hoặc một dạng đầu vào, model có thể xử lý kém các nhóm còn lại. Theo dõi chất lượng theo từng lớp dữ liệu thay vì chỉ xem điểm tổng thể.

### Ví dụ chứa dữ liệu nhạy cảm

Không chèn thông tin cá nhân thật, thông tin thanh toán, API key hoặc dữ liệu bí mật vào bộ ví dụ. Dùng dữ liệu tổng hợp hoặc đã khử định danh. Nếu ví dụ lấy từ log production, cần có quy trình phê duyệt và lọc dữ liệu trước khi sử dụng.

### Ví dụ có thể chứa prompt injection

Một ví dụ được lấy từ tài liệu hoặc người dùng có thể chứa chỉ dẫn độc hại. Chỉ dùng nguồn đã được kiểm duyệt, coi nội dung ví dụ là dữ liệu, giữ system policy tách biệt và giới hạn quyền tool. Ví dụ không được phép thay đổi chính sách ứng dụng.

### Rò rỉ dữ liệu đánh giá

Không dùng cùng một bản ghi vừa làm ví dụ trong prompt vừa làm dữ liệu đánh giá cuối cùng. Nếu test set bị đưa vào prompt, điểm đánh giá không còn phản ánh khả năng xử lý đầu vào mới. Hãy tách tập ví dụ dùng trong prompt, tập phát triển và tập đánh giá độc lập.

## 10. Đánh giá zero-shot và few-shot

Để biết few-shot có thực sự cải thiện kết quả, hãy so sánh hai cách trên cùng một tập dữ liệu và cùng tiêu chí.

Quy trình đánh giá:

1. Chuẩn bị tập input đại diện, có nhãn hoặc kết quả chuẩn đã được xác minh.
2. Tạo một phiên bản zero-shot với hướng dẫn và định dạng đầu ra cố định.
3. Tạo một hoặc nhiều phiên bản few-shot với bộ ví dụ được chọn và version rõ ràng.
4. Gọi cùng model/provider với cấu hình tương đương nếu có thể.
5. Đo độ chính xác, precision/recall hoặc tiêu chí phù hợp với tác vụ.
6. Đo tỷ lệ output hợp lệ, token usage, độ trễ và chi phí.
7. Phân tích lỗi theo từng lớp, ngôn ngữ và trường hợp biên.
8. Chỉ giữ few-shot nếu lợi ích đủ lớn so với chi phí và độ phức tạp tăng thêm.

Với đầu ra không tất định, có thể chạy nhiều lần trên một phần tập dữ liệu hoặc dùng cấu hình sampling phù hợp cho đánh giá. Không chỉ so sánh một câu trả lời. Với structured output, kiểm tra schema và giá trị nghiệp vụ; với phân loại, kiểm tra nhãn; với viết lại, dùng rubric đánh giá nội dung và phong cách.

## 11. Kiểm thử trong ứng dụng Spring AI

### Unit test cho bộ ví dụ

Kiểm tra bộ ví dụ có đủ nhãn, đúng định dạng và không chứa dữ liệu bị cấm. Nếu chọn động, kiểm tra bộ chọn trả về ví dụ đúng ngôn ngữ, phiên bản và phạm vi tác vụ.

### Kiểm thử cấu trúc Prompt

Khi tạo prompt bằng `List<Message>`, có thể kiểm tra:

- System instruction nằm ở đầu danh sách.
- Mỗi ví dụ có cặp user/assistant đúng thứ tự.
- Yêu cầu thật nằm sau các ví dụ.
- Nội dung đầu ra mẫu đúng với hợp đồng của tác vụ.
- Không có message thuộc hội thoại khác hoặc người dùng khác.

### Kiểm thử ngân sách

Ước lượng token cho system instruction, ví dụ, input và output budget. Kiểm thử với input dài, nhiều ví dụ và dữ liệu đa ngôn ngữ. Không dựa hoàn toàn vào số ký tự vì tokenizer của model có thể khác nhau.

### Integration test

Dùng provider thật trong test có kiểm soát để xác minh model hiểu ví dụ, trả đúng định dạng và không lỗi khi prompt gần giới hạn. Giới hạn chi phí, dùng dữ liệu tổng hợp và không yêu cầu một câu trả lời chính xác từng ký tự nếu tác vụ không có tính xác định.

## 12. Quy trình xây dựng few-shot prompt

Khi bổ sung ví dụ mẫu cho một tính năng Spring AI, có thể làm theo thứ tự:

1. Xác định tác vụ và tiêu chí đầu ra cần đạt.
2. Viết phiên bản zero-shot rõ ràng làm baseline.
3. Tìm các trường hợp zero-shot xử lý sai hoặc chưa nhất quán.
4. Chọn ví dụ đúng, đại diện và làm rõ những trường hợp đó.
5. Đưa ví dụ vào prompt dưới dạng cặp message hoặc phần template riêng.
6. Giới hạn số ví dụ và tính lại ngân sách token.
7. Xác thực nguồn, quyền sử dụng và dữ liệu nhạy cảm của ví dụ.
8. Đánh giá zero-shot và few-shot trên cùng tập test độc lập.
9. Theo dõi chất lượng, usage và phiên bản bộ ví dụ sau triển khai.
10. Loại bỏ hoặc cập nhật ví dụ khi quy tắc nghiệp vụ thay đổi.

## Kết luận

Zero-shot yêu cầu model thực hiện nhiệm vụ chỉ dựa trên hướng dẫn; one-shot cung cấp một ví dụ; few-shot cung cấp một số ví dụ đầu vào/đầu ra để minh họa mẫu cần làm theo. Trong Spring AI, có thể biểu diễn ví dụ bằng các cặp `UserMessage`/`AssistantMessage` trong `Prompt`, hoặc chèn một khối ví dụ đã định dạng vào template khi gọi `ChatClient`.

Hãy bắt đầu từ zero-shot, thêm ví dụ khi chúng giải quyết được một vấn đề cụ thể, chọn mẫu đúng và đại diện, rồi đánh giá trên tập dữ liệu độc lập. Few-shot chỉ hữu ích khi cải thiện chất lượng đủ để bù cho token, chi phí, độ trễ và công sức duy trì bộ ví dụ. Đầu ra vẫn cần được xác thực bằng code của ứng dụng.
