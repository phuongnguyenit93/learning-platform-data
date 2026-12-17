# Instruction tuning và thiết kế dữ liệu huấn luyện theo chỉ dẫn

> **Học phần:** AI_DEEP_LEARNING  
> **Chương:** Mô hình ngôn ngữ  
> **Phạm vi:** Thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; bài học này tập trung vào fine-tuning mô hình ngôn ngữ để làm theo chỉ dẫn và xây dựng tập dữ liệu huấn luyện phù hợp.

Một mô hình ngôn ngữ được pretrain bằng cách dự đoán token tiếp theo trên lượng văn bản lớn có thể học ngữ pháp, kiến thức và các mẫu diễn đạt. Tuy nhiên, khả năng dự đoán văn bản tiếp theo chưa đồng nghĩa với khả năng thực hiện đúng yêu cầu của người dùng. Mô hình có thể tiếp tục một đoạn văn rất tự nhiên nhưng trả lời sai định dạng, bỏ qua ràng buộc, hoặc không biết khi nào cần hỏi lại. **Instruction tuning** điều chỉnh mô hình bằng các ví dụ gồm chỉ dẫn và câu trả lời mong muốn để mô hình học cách phản hồi theo mục tiêu của tác vụ.

Chất lượng instruction tuning phụ thuộc chặt chẽ vào dữ liệu. Một tập dữ liệu lớn nhưng lặp lại, mơ hồ, sai nhãn hoặc mất cân bằng có thể khiến mô hình học hành vi không mong muốn. Ngược lại, dữ liệu được thiết kế rõ ràng, đa dạng và có kiểm soát có thể giúp mô hình cải thiện đáng kể khả năng tuân thủ chỉ dẫn mà không cần thay đổi kiến trúc nền tảng.

Sau bài này, người học có thể:

1. Phân biệt pretraining, supervised fine-tuning (SFT), instruction tuning và preference optimization.
2. Thiết kế ví dụ instruction-response và hội thoại nhiều lượt theo chat template.
3. Chuẩn hóa, lọc, gán nhãn và cân bằng dữ liệu huấn luyện.
4. Giải thích causal language modeling loss và response-only loss masking.
5. Xử lý padding, truncation, packing, EOS và các ranh giới hội thoại.
6. Xây dựng pipeline dữ liệu và một training step bằng PyTorch/Transformers.
7. Phát hiện duplicate, leakage, false labels và các lỗi chất lượng thường gặp.
8. Đánh giá instruction-following bằng tập kiểm tra độc lập và các metric phù hợp.

## 1. Instruction tuning là gì?

### 1.1. Từ language modeling đến làm theo chỉ dẫn

Pretraining thường tối ưu mục tiêu dự đoán token tiếp theo:

\[
\mathcal L_{\mathrm{LM}}
=-\sum_{t=1}^{T}\log p_\theta(x_t\mid x_{<t}).
\]

Mô hình học tiếp diễn chuỗi dựa trên ngữ cảnh. Dữ liệu pretraining có thể gồm sách, bài viết, mã nguồn, tài liệu và nhiều dạng văn bản khác.

Instruction tuning tiếp tục huấn luyện mô hình trên các ví dụ có cấu trúc:

- **Instruction / prompt:** người dùng hoặc hệ thống yêu cầu điều gì.
- **Context / input:** thông tin cần thiết để thực hiện yêu cầu, nếu có.
- **Target response:** câu trả lời hoặc hành động mong muốn.

Ví dụ:

| Trường | Nội dung |
|---|---|
| Instruction | Tóm tắt đoạn văn trong tối đa hai câu. |
| Input | Một đoạn mô tả dài về vòng tuần hoàn nước. |
| Target | Bản tóm tắt chính xác, không vượt quá hai câu. |

Mô hình được tối ưu để xác suất của câu trả lời mục tiêu cao hơn trong ngữ cảnh chỉ dẫn đã cho.

### 1.2. Supervised fine-tuning (SFT)

SFT là huấn luyện có giám sát tiếp tục trên các cặp đầu vào và đầu ra. Với instruction tuning, đầu vào thường là chỉ dẫn/hội thoại và đầu ra là phản hồi mong muốn. Có thể xem instruction tuning là một dạng SFT được thiết kế rõ ràng để cải thiện khả năng làm theo chỉ dẫn.

SFT có thể bao gồm:

- Hỏi đáp và giải thích.
- Tóm tắt, viết lại, dịch.
- Phân loại và trích xuất thông tin.
- Sinh mã và sửa lỗi mã.
- Đầu ra có cấu trúc như JSON.
- Hội thoại nhiều lượt.
- Sử dụng công cụ với định dạng gọi công cụ được xác định.

### 1.3. Phân biệt các giai đoạn huấn luyện

| Giai đoạn | Dữ liệu điển hình | Mục tiêu chính |
|---|---|---|
| Pretraining | Văn bản quy mô lớn | Học mô hình ngôn ngữ và biểu diễn tổng quát |
| Continued pretraining | Văn bản miền chuyên biệt | Thích nghi kiến thức/ngôn ngữ của miền |
| SFT / instruction tuning | Chỉ dẫn và phản hồi mẫu | Học cách phản hồi theo yêu cầu |
| Preference optimization | So sánh phản hồi được ưa thích | Điều chỉnh hành vi theo sở thích/tiêu chí |

Instruction tuning không tự động bảo đảm mô hình luôn đúng sự thật, an toàn hoặc trung thực. Nó học từ ví dụ và phân phối dữ liệu; cần đánh giá riêng các thuộc tính mong muốn.

### 1.4. Instruction tuning và preference optimization

SFT thường dùng một phản hồi mục tiêu cho mỗi ví dụ hoặc nhiều phản hồi được chọn lọc. Preference optimization dùng thông tin so sánh, chẳng hạn phản hồi A tốt hơn phản hồi B theo một tiêu chí.

Một quy trình có thể là:

1. Pretrain mô hình.
2. SFT trên dữ liệu instruction-response chất lượng.
3. Thu thập preference labels hoặc ranking.
4. Áp dụng phương pháp tối ưu sở thích như DPO hoặc một quy trình RLHF phù hợp.
5. Đánh giá lại và kiểm tra hồi quy.

Không phải dự án nào cũng cần bước preference optimization. Một SFT dataset được thiết kế tốt có thể là baseline phù hợp; bước tiếp theo cần được quyết định từ lỗi còn lại và mục tiêu sản phẩm.

## 2. Thiết kế một ví dụ instruction-response tốt

### 2.1. Chỉ dẫn phải xác định được hành động

Một instruction tốt nêu rõ nhiệm vụ, đối tượng và ràng buộc quan trọng. Ví dụ:

**Mơ hồ:**

> Viết về năng lượng.

**Cụ thể hơn:**

> Viết một đoạn khoảng 120 từ giải thích sự khác nhau giữa năng lượng mặt trời và điện mặt trời, dành cho học sinh trung học. Dùng tiếng Việt phổ thông và không đưa ra số liệu chưa có nguồn.

Chỉ dẫn thứ hai giúp người gán nhãn xác định câu trả lời đúng cần có nội dung, độ dài, đối tượng đọc và giới hạn thông tin như thế nào.

### 2.2. Target response phải đáp ứng đủ ràng buộc

Khi tạo câu trả lời mục tiêu, kiểm tra:

- Đã trả lời đúng nhiệm vụ chưa?
- Có đáp ứng ngôn ngữ, độ dài, cấu trúc và định dạng không?
- Có tự thêm dữ kiện không được cung cấp không?
- Có bỏ sót điều kiện hoặc ngoại lệ quan trọng không?
- Có chứa nội dung mâu thuẫn với instruction không?

Nếu prompt yêu cầu JSON, target phải là JSON hợp lệ theo schema đã định. Nếu yêu cầu tối đa ba gạch đầu dòng, target không nên có đoạn văn dài bên ngoài danh sách.

### 2.3. Nêu rõ dữ kiện và giới hạn

Với tác vụ cần suy luận trên context, hãy đưa đủ context vào ví dụ. Không yêu cầu mô hình trả lời một câu hỏi dựa vào thông tin mà ví dụ không cung cấp nếu mục tiêu là kiểm tra đọc hiểu.

Nếu câu trả lời không thể xác định từ dữ liệu, target có thể thể hiện cách trả lời có giới hạn:

> Tài liệu được cung cấp chưa nêu thời điểm triển khai, nên chưa thể xác định ngày cụ thể.

Các ví dụ như vậy dạy mô hình phân biệt thông tin có căn cứ và thông tin chưa biết.

### 2.4. Đa dạng cách diễn đạt nhưng giữ nhất quán nhãn

Một tác vụ có thể được hỏi theo nhiều cách:

- “Tóm tắt đoạn này.”
- “Nêu ý chính trong ba câu.”
- “Rút gọn nội dung sau thành bản tóm tắt ngắn.”

Các cách diễn đạt khác nhau nên dẫn đến hành vi phù hợp cùng mục tiêu. Tuy nhiên, không nên tạo nhiều paraphrase gần như giống hệt chỉ để làm dataset lớn hơn; chúng có thể khiến một số mẫu bị lặp quá mức.

### 2.5. Ví dụ instruction đơn lượt

Một record JSONL có thể biểu diễn như sau:

~~~json
{
  "id": "summary_vi_0001",
  "messages": [
    {
      "role": "user",
      "content": "Tóm tắt đoạn sau trong đúng hai câu: Cây xanh hấp thụ carbon dioxide trong quá trình quang hợp..."
    },
    {
      "role": "assistant",
      "content": "Cây xanh hấp thụ carbon dioxide và sử dụng ánh sáng để tạo chất hữu cơ trong quá trình quang hợp. Quá trình này góp phần duy trì cân bằng khí trong khí quyển và cung cấp nền tảng cho nhiều chuỗi thức ăn."
    }
  ],
  "task_type": "summarization",
  "language": "vi",
  "quality": "reviewed"
}
~~~

Đây là schema minh họa do dự án định nghĩa; tên field có thể khác tùy pipeline. Điều quan trọng là giữ được ID, role, nội dung, metadata cần thiết và target rõ ràng.

## 3. Định dạng hội thoại và chat template

### 3.1. Vì sao cần chat template?

Mô hình chat không chỉ nhận văn bản thuần. Các role, ranh giới thông điệp và trạng thái kết thúc thường được mã hóa bằng special tokens. Chat template chuyển danh sách messages thành chuỗi token đúng định dạng mà model đã được huấn luyện để đọc.

Một hội thoại khái niệm có thể gồm:

~~~text
<system>
Bạn là trợ lý kỹ thuật. Trả lời bằng tiếng Việt.
</system>
<user>
Giải thích gradient descent trong ba ý.
</user>
<assistant>
1. Gradient descent cập nhật tham số theo hướng làm giảm loss.
2. Gradient cho biết hướng tăng nhanh nhất của loss tại điểm hiện tại.
3. Learning rate quyết định kích thước mỗi bước cập nhật.
</assistant>
~~~

Các chuỗi trong ví dụ trên là ký hiệu mô tả để người học hình dung role boundary; token thực tế phụ thuộc tokenizer và chat template của checkpoint.

### 3.2. Role thường gặp

| Role | Ý nghĩa |
|---|---|
| system | Quy tắc hoặc bối cảnh cấp hệ thống |
| developer | Chỉ dẫn do nhà phát triển ứng dụng cung cấp |
| user | Yêu cầu hoặc dữ liệu từ người dùng |
| assistant | Nội dung do mô hình tạo |
| tool name | Kết quả trả về từ một công cụ, theo giao thức model hỗ trợ |

Không phải checkpoint nào cũng hỗ trợ mọi role hoặc cùng cách biểu diễn tool calls. Dataset phải tương thích với định dạng đích.

### 3.3. Kết thúc message, turn và lượt điều khiển

Một số template phân biệt:

- Kết thúc một message.
- Kết thúc lượt trả lời của assistant.
- Assistant chuyển quyền điều khiển sang tool.

Các trạng thái này có ý nghĩa khác nhau. Nếu chuẩn hóa tất cả thành một EOS token duy nhất, mô hình có thể học sai cách kết thúc lượt hoặc cách gọi tool. Cần giữ đúng special tokens và semantics theo tokenizer/model.

### 3.4. Hội thoại nhiều lượt

Ví dụ nhiều lượt:

~~~json
{
  "id": "multi_turn_0007",
  "messages": [
    {
      "role": "user",
      "content": "Tôi cần học PyTorch từ đầu."
    },
    {
      "role": "assistant",
      "content": "Bạn đã biết Python và NumPy ở mức cơ bản chưa?"
    },
    {
      "role": "user",
      "content": "Tôi biết Python nhưng chưa dùng NumPy."
    },
    {
      "role": "assistant",
      "content": "Bạn có thể bắt đầu với tensor, shape và indexing. Sau đó học broadcasting, autograd và xây dựng một mô hình nhỏ."
    }
  ]
}
~~~

Ví dụ này dạy mô hình sử dụng thông tin ở lượt trước để điều chỉnh phản hồi. Khi tạo multi-turn data, phải giữ đúng thứ tự message và không để target assistant thiếu context cần thiết.

### 3.5. Tool call là một dạng hành động có cấu trúc

Nếu model cần gọi công cụ, record nên thể hiện rõ:

1. Assistant phát ra tool call theo schema.
2. Tool trả kết quả với đúng tool role/name.
3. Assistant sử dụng kết quả để phản hồi hoặc gọi tiếp công cụ.

Không biến tool output thành lời nói của assistant. Không tạo tool call giả có arguments sai schema hoặc tool result không tương ứng. Nếu mục tiêu chỉ là trả lời bằng văn bản, không cần thêm tool messages vào dữ liệu.

## 4. Thiết kế taxonomy và phân phối tác vụ

### 4.1. Tạo taxonomy trước khi thu thập dữ liệu

Một taxonomy giúp nhóm các ví dụ theo năng lực:

| Nhóm | Tác vụ |
|---|---|
| Hiểu văn bản | Hỏi đáp, phân loại, trích xuất, nhận diện thực thể |
| Biến đổi văn bản | Tóm tắt, dịch, viết lại, sửa lỗi |
| Sinh nội dung | Soạn thảo, giải thích, lập dàn ý |
| Lập luận theo dữ kiện | Tính toán, so sánh, suy luận nhiều bước |
| Định dạng | JSON, bảng, schema, output có giới hạn |
| Lập trình | Viết mã, debug, giải thích mã, tạo test |
| Hội thoại | Làm rõ yêu cầu, ghi nhớ ngữ cảnh trong cuộc hội thoại |
| Công cụ | Chọn tool, tạo arguments, đọc tool result |
| Từ chối/giới hạn | Nhận diện yêu cầu không phù hợp hoặc thiếu dữ kiện |

Taxonomy cần phản ánh nhiệm vụ thật của mô hình. Nếu ứng dụng chủ yếu hỗ trợ kỹ thuật, có thể cần tỷ trọng lớn hơn cho hỏi đáp kỹ thuật, đọc log, giải thích lỗi và viết mã; không nên mặc định một tỷ lệ chung cho mọi dự án.

### 4.2. Mất cân bằng tác vụ

Giả sử dataset có 100.000 ví dụ nhưng 80% là viết lại văn bản và chỉ 1% là trích xuất JSON. Mô hình có thể học tốt viết lại nhưng thường vi phạm schema JSON dù tổng training loss thấp.

Có thể xử lý bằng:

- Lấy mẫu cân bằng theo nhóm tác vụ.
- Đặt sampling weight cho nhóm hiếm nhưng quan trọng.
- Thu thập thêm dữ liệu cho năng lực yếu.
- Theo dõi metric riêng theo task type.
- Tránh oversample đến mức mô hình học thuộc một số template.

### 4.3. Sampling theo nhóm

Nếu nhóm tác vụ \(k\) có trọng số \(w_k\), xác suất chọn nhóm có thể đặt:

\[
p(k)=\frac{w_k}{\sum_j w_j}.
\]

Trọng số này quyết định phân phối ví dụ khi huấn luyện. Có thể lấy mẫu theo record hoặc theo token; hai cách cho phân phối thực tế khác nhau nếu độ dài mẫu giữa nhóm khác biệt lớn.

### 4.4. Ví dụ tính sampling probability

Giả sử ba nhóm có trọng số:

| Nhóm | Trọng số |
|---|---:|
| Hỏi đáp | 5 |
| Tóm tắt | 3 |
| JSON extraction | 2 |

Tổng trọng số là 10, nên xác suất lấy mẫu lần lượt là 0,5; 0,3; 0,2. Đây chỉ là cấu hình minh họa. Cần kiểm tra xem tỷ trọng đó có phù hợp mục tiêu sản phẩm và kết quả validation không.

## 5. Tiêu chí chất lượng dữ liệu

### 5.1. Độ đúng

Target phải đúng về nội dung và tuân thủ yêu cầu. Với câu hỏi có đáp án xác định, cần kiểm tra kết quả. Với câu hỏi mở, cần rubric để đánh giá tính chính xác, đầy đủ và phù hợp.

### 5.2. Tính liên quan

Phản hồi cần giải quyết đúng yêu cầu. Một câu trả lời đúng kiến thức nhưng không liên quan vẫn là target kém. Ví dụ người dùng hỏi cách cài package, câu trả lời dài về lịch sử Python không hoàn thành nhiệm vụ.

### 5.3. Tính nhất quán

Hai ví dụ cùng loại không nên dạy hành vi mâu thuẫn nếu không có điều kiện giải thích. Nếu hai trường hợp khác nhau vì phiên bản phần mềm, quyền hạn hoặc bối cảnh, hãy đưa điều kiện đó vào prompt.

### 5.4. Tuân thủ định dạng

Với structured output, kiểm tra:

- JSON parse được.
- Field bắt buộc có mặt.
- Kiểu dữ liệu đúng.
- Enum nằm trong tập cho phép.
- Không có văn bản ngoài schema nếu yêu cầu output thuần.
- Giá trị phản ánh đúng dữ liệu đầu vào.

### 5.5. Tính hữu ích và độ rõ

Phản hồi nên có đủ chi tiết để hoàn thành nhiệm vụ, tránh lan man hoặc thiếu bước. Chỉ dẫn và target phải dễ hiểu với người học và người gán nhãn.

### 5.6. Tính đa dạng và độ bao phủ

Dataset nên có đa dạng:

- Cách diễn đạt và độ dài prompt.
- Mức độ khó.
- Kiểu đầu ra.
- Ngôn ngữ và biến thể ngôn ngữ cần hỗ trợ.
- Chủ đề, nguồn và tình huống.
- Trường hợp thiếu thông tin, ngoại lệ và yêu cầu mâu thuẫn.

Đa dạng không có nghĩa tạo dữ liệu ngẫu nhiên. Mỗi ví dụ vẫn cần đại diện cho một năng lực có mục đích.

### 5.7. Rubric đánh giá record

Có thể dùng thang 0–2 cho từng tiêu chí:

| Tiêu chí | 0 | 1 | 2 |
|---|---|---|---|
| Độ đúng | Sai hoặc bịa | Đúng một phần | Đúng theo dữ kiện |
| Liên quan | Không trả lời | Trả lời lệch một phần | Đúng trọng tâm |
| Đầy đủ | Thiếu phần cốt yếu | Thiếu chi tiết phụ | Đủ theo yêu cầu |
| Định dạng | Không hợp lệ | Hợp lệ một phần | Tuân thủ đầy đủ |
| Rõ ràng | Khó hiểu | Có chỗ mơ hồ | Rõ và mạch lạc |

Ngưỡng chấp nhận cần được định nghĩa theo tác vụ. Với JSON schema hoặc phép tính chính xác, một lỗi định dạng/số học có thể khiến record không dùng được dù các tiêu chí khác tốt.

## 6. Thu thập, tạo và gán nhãn dữ liệu

### 6.1. Nguồn dữ liệu

Nguồn có thể gồm:

- Ví dụ do chuyên gia viết.
- Hội thoại đã được người dùng cho phép sử dụng theo chính sách dữ liệu.
- Tài liệu công khai có quyền sử dụng phù hợp.
- Dữ liệu benchmark được cấp phép.
- Dữ liệu tổng hợp do model tạo rồi được kiểm tra.
- Log tác vụ đã được xử lý theo yêu cầu quyền riêng tư và quản trị dữ liệu.

Nguồn dữ liệu cần có provenance: nguồn nào, thời điểm thu thập, phiên bản, quyền sử dụng và các bước xử lý. Không coi dữ liệu có thể truy cập là dữ liệu mặc nhiên được phép dùng để huấn luyện.

### 6.2. Hướng dẫn annotator

Annotation guideline nên xác định:

1. Mục tiêu tác vụ.
2. Định nghĩa positive/negative hoặc tiêu chí câu trả lời tốt.
3. Cách xử lý thông tin thiếu và mâu thuẫn.
4. Quy tắc ngôn ngữ, format và độ dài.
5. Khi nào cần gắn cờ để chuyên gia xem xét.
6. Ví dụ đạt, không đạt và trường hợp biên.

Hãy thử guideline trên một pilot set trước khi gán nhãn quy mô lớn. Nếu nhiều annotator hiểu khác nhau, cần sửa định nghĩa trước khi mở rộng.

### 6.3. Double annotation và adjudication

Với dữ liệu quan trọng, có thể cho hai người gán nhãn độc lập. Các trường hợp bất đồng được chuyển cho người adjudicate hoặc chuyên gia miền.

Nên theo dõi:

- Tỷ lệ đồng thuận.
- Nhóm lỗi bất đồng thường gặp.
- Tỷ lệ record phải sửa.
- Thời gian xử lý mỗi record.

Đồng thuận cao không tự chứng minh nhãn đúng; annotator có thể cùng hiểu sai guideline. Cần audit mẫu bởi chuyên gia.

### 6.4. Tạo dữ liệu tổng hợp

Model có thể tạo prompt-response pairs hoặc biến thể của tác vụ. Synthetic data giúp mở rộng độ bao phủ nhưng có các rủi ro:

- Model sinh câu trả lời sai nhưng nghe có vẻ tự tin.
- Ví dụ lặp cấu trúc và phong cách.
- Dữ liệu tổng hợp phản ánh thiên lệch của model tạo dữ liệu.
- Prompt và target vô tình rò rỉ đáp án.
- Nội dung sinh ra không khớp phiên bản tài liệu hoặc thực tế hiện hành.

Quy trình an toàn hơn:

1. Định nghĩa taxonomy và rubric.
2. Sinh một tập nhỏ theo từng task type.
3. Kiểm tra tự động các điều kiện có thể kiểm chứng.
4. Audit thủ công hoặc chuyên gia theo sampling.
5. Loại record sai, trùng, mơ hồ.
6. Đánh giá riêng dữ liệu tổng hợp so với dữ liệu người viết.

Không dùng chính model sinh dữ liệu làm người đánh giá duy nhất mà không có kiểm chứng độc lập.

## 7. Làm sạch, deduplication và kiểm soát leakage

### 7.1. Làm sạch không phá hủy ý nghĩa

Các thao tác có thể cần:

- Chuẩn hóa encoding Unicode.
- Chuẩn hóa newline và khoảng trắng thừa.
- Loại record rỗng hoặc thiếu role.
- Kiểm tra chuỗi token lỗi do extraction.
- Giữ nguyên dấu câu, số liệu, phủ định và mã định danh quan trọng.

Không xóa dấu tiếng Việt hoặc chuyển chữ thường một cách máy móc nếu điều đó làm mất tên riêng, mã hoặc ý nghĩa. Không tự sửa nội dung chuyên môn bằng heuristic chưa được kiểm chứng.

### 7.2. Exact duplicate

Exact duplicate có thể phát sinh do nhập lại cùng record, merge nhiều nguồn hoặc sinh nhiều bản sao. Có thể dùng hash của nội dung đã chuẩn hóa để phát hiện.

Khi duplicate có cùng prompt nhưng target khác nhau, cần kiểm tra:

- Hai target có cùng đúng trong hai cách diễn đạt không?
- Có điều kiện context bị mất khi chuẩn hóa không?
- Một target sai hoặc lỗi thời không?
- Prompt quá ngắn khiến hai nhiệm vụ khác nhau trông giống nhau không?

Không tự động giữ bản đầu tiên mà không audit conflict.

### 7.3. Near-duplicate

Near-duplicate có thể khác vài từ nhưng vẫn gần như cùng một ví dụ. Có thể phát hiện bằng n-gram similarity, MinHash hoặc embedding similarity. Ngưỡng cần được hiệu chỉnh; hai câu cùng template nhưng khác số liệu/điều kiện có thể là hai bài tập thực sự khác nhau.

### 7.4. Data leakage giữa train, validation và test

Leakage xảy ra khi thông tin từ validation/test vô tình đi vào quá trình huấn luyện hoặc lựa chọn mô hình. Ví dụ:

- Cùng một prompt và target xuất hiện ở train và test.
- Một câu hỏi test được paraphrase rất sát trong train.
- Các chunk của cùng tài liệu được chia sang nhiều split.
- Benchmark public bị đưa vào SFT với đáp án.
- Dữ liệu tổng hợp được tạo từ test labels.

Nên split theo nhóm tài liệu, nguồn hoặc thời gian khi phù hợp, không chỉ random từng record. Kiểm tra exact và near-duplicate giữa các split trước khi huấn luyện.

### 7.5. Ví dụ split theo document family

Giả sử có 20 phiên bản của một hướng dẫn nội bộ. Nếu chia ngẫu nhiên từng chunk, chunk từ phiên bản 1 có thể nằm ở train và chunk gần giống từ phiên bản 2 nằm ở test. Mô hình có thể ghi nhớ nội dung.

Thay vào đó, gán cùng document family vào một split; hoặc dùng temporal split nếu mục tiêu là kiểm tra khả năng xử lý phiên bản mới.

## 8. Tokenization, độ dài chuỗi và truncation

### 8.1. Độ dài tính theo token

Giới hạn context của mô hình được tính theo token, không phải số ký tự hoặc số từ. Hai văn bản có cùng số ký tự có thể tạo số token rất khác nhau, đặc biệt giữa ngôn ngữ và kiểu văn bản.

Khi chuẩn bị dữ liệu, hãy dùng tokenizer của checkpoint đích để đo token length. Không ước lượng độ dài bằng số từ rồi giả định mọi ví dụ đều vừa context.

### 8.2. Truncation có thể làm hỏng cặp instruction-response

Nếu cắt từ cuối một chuỗi hội thoại, có thể mất phần target. Nếu cắt từ đầu, có thể mất system instruction hoặc context cần thiết. Nếu cắt giữa JSON, output trở thành không hợp lệ.

Chính sách xử lý:

- Loại record quá dài nếu không thể rút gọn an toàn.
- Chia tài liệu/context thành phần có cấu trúc.
- Giữ instruction và phần target cốt yếu.
- Có thể rút gọn context nhưng phải kiểm tra target còn được hỗ trợ.
- Ghi lại tỷ lệ bị truncate và phân tích theo task type.

Không âm thầm cắt target rồi coi đó là ví dụ hoàn chỉnh.

### 8.3. Packing nhiều ví dụ

Packing nối nhiều chuỗi ngắn vào một block để tận dụng context window và giảm padding. Cần chèn separator/EOS đúng cách và bảo đảm mô hình phân biệt ranh giới mẫu.

Nếu attention vẫn cho phép token ở ví dụ sau nhìn token của ví dụ trước, các mẫu không còn độc lập hoàn toàn. Một số pipeline chấp nhận điều này như stream packing; pipeline khác dùng attention mask theo block hoặc reset position IDs để cô lập ví dụ. Lựa chọn phải phù hợp với cách huấn luyện và được ghi rõ.

### 8.4. Padding

Trong batch, các chuỗi có thể được pad về cùng độ dài. Attention mask phải ngăn token padding tham gia attention theo đúng convention của model. Padding labels thường được đặt thành ignore index để không tính loss ở vị trí đó.

Với decoder-only model, left padding hoặc right padding có thể ảnh hưởng cách lấy logits cuối và position IDs trong inference. Khi training, hãy tuân thủ quy ước của checkpoint và collator.

## 9. Causal language modeling loss và response-only masking

### 9.1. Next-token prediction

Cho chuỗi token:

\[
x_1,x_2,\ldots,x_T.
\]

Mô hình dự đoán token tiếp theo từ các token trước đó:

\[
p_\theta(x_t\mid x_{<t}).
\]

Cross-entropy loss:

\[
\mathcal L
=-\frac{1}{|\mathcal T|}
\sum_{t\in\mathcal T}
\log p_\theta(x_t\mid x_{<t}),
\]

trong đó \(\mathcal T\) là tập vị trí được tính loss.

### 9.2. Full-sequence loss

Một cách SFT là tính loss trên toàn bộ chuỗi gồm prompt và response. Cách này dạy mô hình dự đoán cả nội dung prompt. Nó có thể phù hợp với một số recipe, nhưng nếu mục tiêu là học cách trả lời, lượng token prompt dài có thể chiếm phần lớn loss.

### 9.3. Response-only loss

Response-only masking chỉ tính loss trên token mục tiêu của assistant; token system/user được dùng làm context nhưng không làm target:

\[
\mathcal T=\{t\mid \text{token }t
\text{ thuộc vùng assistant cần học}\}.
\]

Trong tensor labels, vị trí không tính loss thường được đặt thành ignore index, phổ biến là -100 trong PyTorch cross entropy và nhiều causal LM implementations.

Ví dụ:

~~~text
Input:  [system tokens] [user tokens] [assistant answer tokens]
Labels: [-100 ...      ] [-100 ...   ] [target token IDs ...    ]
Loss:   [ignored        ] [ignored    ] [computed                ]
~~~

Mô hình vẫn nhìn thấy prompt để dự đoán response. Mask chỉ quyết định vị trí nào đóng góp vào loss.

### 9.4. Có nên tính loss trên special tokens?

Các token ranh giới và kết thúc lượt có thể quan trọng để mô hình học cấu trúc hội thoại. Nếu mục tiêu yêu cầu assistant kết thúc đúng turn, token kết thúc phù hợp cần nằm trong vùng target hoặc được huấn luyện theo cơ chế tương đương.

Không nên bỏ mọi special tokens khỏi loss một cách máy móc. Cũng không nên tính loss trên tool outputs hoặc user messages nếu mục tiêu không yêu cầu mô hình sinh chúng. Quy tắc phụ thuộc loại message và hành vi cần học.

### 9.5. Nhiều assistant turns

Với hội thoại nhiều lượt, có thể tính loss trên tất cả assistant responses được đánh dấu là target, không chỉ response cuối. Cách này giúp mô hình học phản hồi trong từng lượt. Tuy nhiên, nếu chỉ muốn học final response hoặc có một số assistant messages là analysis/internal metadata không dùng làm output, cần định nghĩa mask cụ thể theo template.

### 9.6. Mất cân bằng theo số token

Nếu loss lấy trung bình trên mọi token target, ví dụ có response dài sẽ đóng góp nhiều token hơn response ngắn. Điều này có thể làm các task có output dài chi phối objective.

Có thể theo dõi:

- Số record mỗi task.
- Số target tokens mỗi task.
- Loss theo task type.
- Độ dài response trung bình và phân vị.

Nếu cần, cân nhắc weighting theo record/task thay vì chỉ trung bình token toàn batch; phải hiểu cách thay đổi weighting ảnh hưởng objective.

## 10. Chuẩn bị dataset bằng Transformers và PyTorch

### 10.1. Dùng chat template đúng checkpoint

Với Transformers, tokenizer có thể cung cấp chat template. Một record messages được render bằng template của model:

~~~python
messages = [
    {
        "role": "user",
        "content": "Giải thích overfitting bằng một ví dụ ngắn."
    },
    {
        "role": "assistant",
        "content": "Overfitting xảy ra khi mô hình học quá sát dữ liệu huấn luyện..."
    }
]

rendered = tokenizer.apply_chat_template(
    messages,
    tokenize=False,
    add_generation_prompt=False,
)
print(rendered)
~~~

Tên role và special tokens do chat template quyết định. Khi tokenize chuỗi đã render, tránh tự thêm special tokens lần thứ hai nếu template đã đưa chúng vào; nếu không, có thể tạo token boundary trùng lặp.

### 10.2. Assistant token mask

Một số chat templates có đánh dấu vùng sinh của assistant bằng generation markers. Với phiên bản Transformers và template hỗ trợ, có thể yêu cầu assistant token mask:

~~~python
import torch

encoded = tokenizer.apply_chat_template(
    messages,
    tokenize=True,
    return_dict=True,
    return_assistant_tokens_mask=True,
    add_generation_prompt=False,
)

input_ids = torch.as_tensor(
    encoded["input_ids"], dtype=torch.long
).squeeze(0)
assistant_mask = torch.as_tensor(
    encoded["assistant_masks"], dtype=torch.bool
).squeeze(0)
assert input_ids.shape == assistant_mask.shape
~~~

API và tên trường có thể thay đổi theo phiên bản. Không phải template nào cũng có generation markers; nếu mask trả về thiếu hoặc không đánh dấu đúng target span, không được tiếp tục training với giả định response-only loss đang hoạt động. Hãy kiểm tra mask trên vài ví dụ đã biết trước khi xử lý toàn bộ dataset.

### 10.3. Tạo labels

Với một record đã tokenize và có assistant mask:

~~~python
import torch

def make_labels(input_ids, assistant_mask):
    labels = input_ids.clone()
    labels[assistant_mask == 0] = -100
    return labels
~~~

Trong pipeline thực tế, có thể cần điều chỉnh mask để:

- Giữ token kết thúc assistant turn trong target.
- Bỏ padding.
- Bỏ tool output nếu model không cần học sinh tool output.
- Chỉ tính loss trên assistant spans đã được xác nhận.

Hãy kiểm tra trực tiếp các token được giữ trong labels bằng tokenizer.decode; không chỉ nhìn số lượng mask.

### 10.4. Collator cho causal LM với labels đã chuẩn bị

Ví dụ collator dưới đây giả định mỗi record đã có input_ids và labels cùng độ dài. Nó pad input và labels; padding labels luôn là -100:

~~~python
import torch

def collate_sft_features(features, pad_token_id):
    max_len = max(len(item["input_ids"]) for item in features)
    batch_size = len(features)

    input_ids = torch.full(
        (batch_size, max_len),
        pad_token_id,
        dtype=torch.long,
    )
    attention_mask = torch.zeros(
        (batch_size, max_len),
        dtype=torch.long,
    )
    labels = torch.full(
        (batch_size, max_len),
        -100,
        dtype=torch.long,
    )

    for row, item in enumerate(features):
        length = len(item["input_ids"])
        input_ids[row, :length] = item["input_ids"]
        attention_mask[row, :length] = 1
        labels[row, :length] = item["labels"]

    return {
        "input_ids": input_ids,
        "attention_mask": attention_mask,
        "labels": labels,
    }
~~~

Đây là collator right-padding tối giản. Nếu checkpoint/pipeline dùng left padding, position IDs đặc biệt hoặc packing, cần điều chỉnh tương ứng. Cũng cần bảo đảm labels đã mask prompt và mọi vị trí padding; attention mask và loss mask là hai cơ chế khác nhau.

### 10.5. Training step

~~~python
model.train()
batch = {
    key: value.to(device)
    for key, value in batch.items()
}

outputs = model(**batch)
loss = outputs.loss

optimizer.zero_grad(set_to_none=True)
loss.backward()
optimizer.step()
~~~

Đoạn mã giả định model causal LM hỗ trợ nhận labels và tự dịch labels để tính next-token loss theo implementation chuẩn. Với mixed precision, gradient accumulation, clipping hoặc distributed training, cần bổ sung đúng quy trình của framework.

## 11. Kiểm tra dataset trước khi huấn luyện

### 11.1. Schema validation

Mỗi record cần kiểm tra:

- ID không rỗng và không trùng ngoài chủ đích.
- Messages là danh sách hợp lệ.
- Role nằm trong tập role cho phép.
- Content có kiểu dữ liệu đúng.
- Thứ tự hội thoại hợp lệ.
- Có target assistant khi yêu cầu SFT.
- Metadata tuân thủ schema.

### 11.2. Kiểm tra nội dung

Các kiểm tra tự động có thể phát hiện:

- Nội dung rỗng hoặc quá ngắn.
- Prompt và response giống hệt nhau bất thường.
- Response bị cắt giữa câu hoặc giữa JSON.
- Placeholder chưa được thay thế.
- Ngôn ngữ không đúng với nhãn.
- Chuỗi lỗi encoding.
- Số liệu hoặc format không hợp lệ theo rule của tác vụ.

Kiểm tra tự động chỉ lọc được một phần. Vẫn cần audit thủ công theo sampling và review các nhóm có rủi ro cao.

### 11.3. Kiểm tra tokenization và loss mask

Trước khi training quy mô lớn:

1. Lấy mẫu từ từng task type.
2. Render chat template.
3. Tokenize và decode ngược để xem ranh giới.
4. In assistant mask và labels.
5. Xác nhận prompt bị ignore nếu dùng response-only loss.
6. Xác nhận assistant target và end-of-turn token được tính.
7. Kiểm tra padding không đóng góp loss.

Một mask sai có thể khiến mô hình học dự đoán prompt thay vì response, hoặc không học cách kết thúc câu trả lời.

### 11.4. Audit theo lát cắt

Đừng chỉ kiểm tra ngẫu nhiên toàn dataset. Hãy lấy mẫu theo:

- Task type.
- Ngôn ngữ.
- Độ dài token.
- Nguồn dữ liệu.
- Annotator.
- Synthetic/human-authored.
- Structured output và tool-use examples.
- Nhóm có nhãn confidence thấp.

Điều này giúp tìm lỗi tập trung ở một nguồn hoặc một loại tác vụ.

## 12. Huấn luyện: batch, learning rate và regularization

### 12.1. Learning rate

SFT thường dùng learning rate nhỏ hơn pretraining vì mô hình đã có trọng số được học từ trước và tập dữ liệu mới thường nhỏ hơn nhiều. Learning rate quá cao có thể làm mất năng lực đã có hoặc gây dao động loss; quá thấp có thể không học đủ hành vi mới.

Không có một giá trị chung. Cần thử trên validation, theo dõi loss và năng lực nền.

### 12.2. Effective batch size

Khi dùng gradient accumulation:

\[
B_{\mathrm{effective}}
=B_{\mathrm{device}}\times N_{\mathrm{devices}}
\times N_{\mathrm{accumulation}}.
\]

Đây là số mẫu tương đương được tích lũy trước một optimizer step, nếu batch size được hiểu theo cùng quy ước. Với dữ liệu độ dài khác nhau, số token thực tế mỗi step cũng cần được theo dõi.

### 12.3. Weight decay và gradient clipping

Weight decay có thể giúp regularize tham số; gradient clipping giới hạn norm gradient để tránh update quá lớn. Cả hai cần được chọn theo optimizer, model và recipe.

Ví dụ clipping:

~~~python
loss.backward()
torch.nn.utils.clip_grad_norm_(
    model.parameters(),
    max_norm=1.0,
)
optimizer.step()
~~~

Không áp dụng clipping trước backward hoặc sau optimizer step; vị trí thao tác ảnh hưởng trực tiếp đến hiệu quả.

### 12.4. LoRA và full fine-tuning

Instruction tuning có thể cập nhật toàn bộ tham số hoặc dùng parameter-efficient fine-tuning như LoRA:

- **Full fine-tuning:** cập nhật toàn bộ hoặc phần lớn trọng số; linh hoạt nhưng tốn bộ nhớ và compute.
- **LoRA:** thêm các ma trận hạng thấp vào một số phép chiếu; giảm số tham số trainable và dễ quản lý adapter.

LoRA thay đổi cách tham số được cập nhật, không thay thế yêu cầu dữ liệu tốt. Một adapter được huấn luyện trên target sai vẫn học hành vi sai.

### 12.5. Theo dõi catastrophic forgetting

Fine-tuning quá mạnh hoặc dữ liệu quá hẹp có thể làm mô hình suy giảm năng lực nền. Cần giữ một evaluation suite cho các năng lực không phải mục tiêu trực tiếp, chẳng hạn ngôn ngữ, kiến thức chung, coding hoặc format.

Nếu một nhóm metric tăng nhưng nhóm khác giảm đáng kể, cần xem xét learning rate, data mixture, số bước, regularization hoặc rehearsal data phù hợp.

## 13. Đánh giá instruction tuning

### 13.1. Tách tập đánh giá

Ít nhất cần có:

- **Train:** dùng để cập nhật trọng số.
- **Validation:** chọn checkpoint, hyperparameters và data mixture.
- **Test:** báo cáo cuối sau khi đã khóa lựa chọn.

Không dùng test để liên tục sửa dữ liệu hoặc chọn checkpoint. Nếu benchmark công khai đã có trong training corpus hoặc synthetic generation source, phải ghi nhận khả năng contamination.

### 13.2. Exact match và task metrics

Với tác vụ có đáp án xác định:

- Exact match cho câu trả lời/chuỗi chuẩn hóa.
- Accuracy hoặc macro F1 cho phân loại.
- Precision/recall/F1 cho extraction.
- JSON/schema validity cho structured output.
- Unit tests hoặc execution tests cho code.
- ROUGE/BERTScore có thể tham khảo cho summarization, nhưng không thay thế đánh giá factuality và nội dung.

Metric phải phù hợp task. Một câu trả lời có thể khác wording nhưng đúng ý; exact match khi đó quá nghiêm. Ngược lại, similarity score cao không chứng minh số liệu và điều kiện đều đúng.

### 13.3. Instruction-following evaluation

Có thể xây rubric cho:

- Tuân thủ đúng nhiệm vụ.
- Tuân thủ giới hạn định dạng/độ dài.
- Sử dụng đúng context.
- Không bịa dữ kiện khi thiếu thông tin.
- Hỏi làm rõ khi yêu cầu mơ hồ và thông tin thiếu là thiết yếu.
- Duy trì ngữ cảnh qua nhiều lượt.
- Gọi tool đúng schema khi cần.

Nên có ví dụ kiểm tra dương tính, âm tính, trường hợp biên và prompt có xung đột.

### 13.4. Human evaluation và model-based evaluation

Human evaluation có thể đánh giá tính hữu ích, độ đúng và phù hợp ngữ cảnh nhưng tốn thời gian. Model-based judge có thể mở rộng đánh giá nhưng dễ thiên lệch theo phong cách, độ dài hoặc vị trí câu trả lời.

Một quy trình tốt:

1. Viết rubric và hướng dẫn chấm.
2. Ẩn danh/hoán đổi thứ tự câu trả lời khi so sánh.
3. Dùng nhiều annotator cho mẫu quan trọng.
4. Đo độ đồng thuận.
5. Audit model-judge với human judgments.
6. Báo riêng metric tự động và đánh giá con người.

### 13.5. Regression suite

Sau mỗi checkpoint, chạy lại các trường hợp từng hoạt động tốt:

- Tuân thủ JSON schema.
- Không bỏ qua phủ định.
- Không nhầm phiên bản hoặc đơn vị.
- Xử lý tiếng Việt có dấu.
- Giữ nguyên code block khi được yêu cầu.
- Không trả lời quá phạm vi context.
- Kết thúc turn đúng cách.

Regression suite giúp phát hiện mô hình cải thiện một tác vụ nhưng làm hỏng hành vi khác.

## 14. Ví dụ thiết kế một mini instruction dataset

Giả sử mục tiêu là trợ lý hỗ trợ học Deep Learning bằng tiếng Việt. Dataset pilot có thể có các nhóm:

| Task type | Số record pilot | Mục tiêu |
|---|---:|---|
| Giải thích khái niệm | 100 | Trình bày rõ và đúng |
| Hỏi đáp theo context | 100 | Chỉ dùng dữ kiện được cung cấp |
| Viết/sửa PyTorch | 80 | Mã có thể kiểm tra |
| Trích xuất JSON | 60 | Tuân thủ schema |
| Debug lỗi | 80 | Chẩn đoán và đề xuất kiểm tra |
| Làm rõ yêu cầu | 40 | Hỏi khi thiếu thông tin thiết yếu |

Đây là số lượng minh họa để thiết kế pilot, không phải tỷ lệ huấn luyện tối ưu. Sau pilot, cần đánh giá độ khó, chất lượng nhãn, mức trùng lặp và metric từng nhóm trước khi mở rộng.

### 14.1. Ví dụ context-grounded QA

~~~json
{
  "id": "qa_context_0001",
  "messages": [
    {
      "role": "user",
      "content": "Dựa vào đoạn sau, learning rate của thí nghiệm là bao nhiêu? Đoạn: Nhóm sử dụng AdamW với learning rate 0.0003 và weight decay 0.01."
    },
    {
      "role": "assistant",
      "content": "Learning rate là 0.0003."
    }
  ],
  "task_type": "context_qa",
  "language": "vi"
}
~~~

### 14.2. Ví dụ yêu cầu thiếu dữ kiện

~~~json
{
  "id": "clarify_0001",
  "messages": [
    {
      "role": "user",
      "content": "Hãy chọn mô hình tốt nhất cho tôi."
    },
    {
      "role": "assistant",
      "content": "Bạn đang giải quyết tác vụ nào và có giới hạn nào về dữ liệu, độ trễ hoặc bộ nhớ? Tôi cần các thông tin đó để đề xuất mô hình phù hợp."
    }
  ],
  "task_type": "clarification",
  "language": "vi"
}
~~~

Ví dụ này dạy hành vi hỏi làm rõ khi thông tin thiết yếu chưa có, thay vì tự đoán nhiệm vụ.

### 14.3. Ví dụ structured output

~~~json
{
  "id": "json_extract_0001",
  "messages": [
    {
      "role": "user",
      "content": "Trích xuất tên framework và learning rate từ câu: Mô hình được huấn luyện bằng PyTorch với learning rate 0.001. Chỉ trả JSON theo schema {\"framework\": \"string\", \"learning_rate\": \"number\"}."
    },
    {
      "role": "assistant",
      "content": "{\"framework\":\"PyTorch\",\"learning_rate\":0.001}"
    }
  ],
  "task_type": "structured_extraction",
  "language": "vi"
}
~~~

Target JSON phải parse được và kiểu learning_rate là number, không phải chuỗi. Nếu yêu cầu schema nghiêm ngặt, không thêm lời dẫn bên ngoài JSON.

## 15. Phân tích lỗi sau SFT

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Mô hình lặp lại prompt | Loss mask sai hoặc template lỗi | Decode labels và kiểm tra assistant spans |
| Câu trả lời bị cắt | Truncation mất target/EOS hoặc context limit | Thống kê token length, kiểm tra tail token |
| Không kết thúc turn | End-of-turn token không nằm trong target hoặc template sai | Kiểm tra target special tokens |
| Output JSON sai | Ít dữ liệu schema, target không hợp lệ | Parse toàn bộ targets và test schema |
| Chỉ giỏi một loại tác vụ | Dataset imbalance hoặc token weighting lệch | Metric theo task và số target tokens |
| Trả lời tự tin nhưng sai | Target sai, synthetic data thiếu review | Audit nguồn, chuyên gia kiểm tra |
| Quên context ở hội thoại dài | Multi-turn data ít hoặc truncation mất lượt trước | Test theo số lượt và độ dài context |
| Suy giảm năng lực nền | Learning rate cao, bước quá nhiều, data hẹp | Chạy regression suite và so checkpoint |
| Validation rất cao nhưng test thấp | Leakage, split dễ hoặc distribution shift | Dedup cross-split, đánh giá temporal/domain |
| Tool call sai schema | Dữ liệu tool call thiếu nhất quán | Validate arguments và tool result pairing |
| Padding ảnh hưởng loss | Labels padding không phải -100 | Kiểm tra collator và loss mask |
| Mô hình học văn phong nhưng không làm đúng | Dataset tối ưu style thay vì task success | Chấm theo rubric tác vụ, không chỉ preference văn phong |

Một bước debug hữu ích là xem các ví dụ model sai cùng với prompt, rendered tokens, labels, task type và nguồn dữ liệu. Không nên chỉ nhìn training loss tổng.

## 16. Quy trình xây dựng và phát hành instruction dataset

### 16.1. Pipeline đề xuất

~~~mermaid
flowchart TD
    A["Define model behavior and task taxonomy"] --> B["Collect / author examples"]
    B --> C["Annotate targets and metadata"]
    C --> D["Validate schema and content"]
    D --> E["Deduplicate and audit conflicts"]
    E --> F["Split by source / family / time"]
    F --> G["Render chat template and tokenize"]
    G --> H["Check truncation, masks and token counts"]
    H --> I["Train SFT / instruction tuning"]
    I --> J["Evaluate by task and regression suite"]
    J --> K["Review data, checkpoint and release"]
~~~

### 16.2. Data lineage

Mỗi bản dataset nên lưu:

- Dataset version và thời điểm tạo.
- Nguồn dữ liệu và quyền sử dụng.
- Phiên bản guideline/annotation schema.
- Quy tắc làm sạch và dedup.
- Train/validation/test split IDs.
- Tokenizer và chat template version.
- Số record và số token theo task type.
- Các bước lọc, loại bỏ và lý do.

Nhờ vậy, khi metric thay đổi, nhóm có thể truy ngược thay đổi đến nguồn dữ liệu hoặc bước xử lý.

### 16.3. Privacy và dữ liệu nhạy cảm

Trước khi dùng dữ liệu hội thoại hoặc dữ liệu nội bộ, cần xác minh quyền sử dụng và quy tắc quản trị dữ liệu. Loại bỏ hoặc xử lý thông tin nhận dạng cá nhân theo chính sách áp dụng; không đưa bí mật, credential, token truy cập hoặc dữ liệu không được phép vào tập huấn luyện.

Việc ẩn danh cần được kiểm tra vì tên, địa chỉ, mã định danh hoặc tổ hợp chi tiết có thể vẫn nhận dạng được một người. Giới hạn quyền truy cập dataset và lưu dấu ai đã xuất dữ liệu.

### 16.4. Release gate

Trước khi phát hành checkpoint:

1. Dataset schema và provenance hợp lệ.
2. Không có lỗi nghiêm trọng trong audit mẫu.
3. Train/validation/test đã kiểm tra leakage.
4. Chat template, tokenizer và loss mask được xác minh.
5. Metric theo task đạt ngưỡng đã định.
6. Regression suite không có suy giảm không chấp nhận được.
7. Checkpoint, adapter, tokenizer và dataset version được gắn cùng metadata.

## 17. Bài tập thực hành và lời giải tự đối chiếu

Các bài tập dùng dữ kiện giả định độc lập. Hãy tự giải trước khi xem phần đối chiếu.

### Bài 1 — Phân biệt giai đoạn huấn luyện

Một nhóm có mô hình pretrained và 20.000 cặp instruction-response được chuyên gia duyệt. Nhóm cập nhật mô hình bằng cross-entropy trên response. Đây là giai đoạn nào? Nó khác pretraining ở mục tiêu dữ liệu ra sao?

### Bài 2 — Response-only masking

Một chuỗi sau tokenize có 12 token prompt và 8 token assistant response. Nếu dùng response-only loss, có bao nhiêu vị trí target trước khi tính đến padding và special-token policy? Những token prompt có được dùng làm context không?

### Bài 3 — Sampling mixture

Ba task có trọng số 6, 3 và 1. Tính xác suất chọn từng task. Nếu task thứ ba quan trọng nhưng ít dữ liệu, nêu một rủi ro khi tăng trọng số quá cao.

### Bài 4 — Phát hiện leakage

Một tài liệu có 10 chunk được chia ngẫu nhiên: 7 chunk vào train và 3 chunk vào test. Vì sao benchmark có thể đánh giá quá lạc quan? Đề xuất cách split khác.

### Bài 5 — Truncation

Một record có prompt dài 7.000 token và target dài 1.500 token, trong khi giới hạn chuỗi là 8.192 token. Vì sao cắt ngẫu nhiên 308 token cuối có thể gây hại? Nêu hai cách xử lý.

### Bài 6 — Chat template

Một pipeline tự nối chuỗi role rồi tokenizer lại với add_special_tokens=True, trong khi chat template đã chèn special tokens. Lỗi nào có thể xảy ra và cách kiểm tra?

### Bài 7 — Đánh giá output JSON

Mô hình trả lời đúng nội dung nhưng thêm câu “Đây là kết quả:” trước JSON, trong khi instruction yêu cầu chỉ trả JSON. Record đó đạt hay không đạt tiêu chí format? Nên đánh giá bằng gì?

### Bài 8 — Synthetic data

Một model sinh 50.000 instruction-response pairs và chính model đó chấm tất cả là tốt. Vì sao chưa đủ bằng chứng chất lượng? Đề xuất quy trình kiểm định.

### Bài 9 — Catastrophic forgetting

Sau SFT, metric tuân thủ JSON tăng nhưng năng lực dịch tiếng Việt-Anh giảm rõ rệt. Nêu các nguyên nhân có thể và cách kiểm tra.

### Lời giải tự đối chiếu

**Bài 1.** Đây là SFT/instruction tuning. Dữ liệu gồm chỉ dẫn và phản hồi mục tiêu, tập trung vào hành vi thực hiện yêu cầu; pretraining thường dự đoán token tiếp theo trên văn bản quy mô lớn không nhất thiết có cặp instruction-target rõ ràng.

**Bài 2.** Có 8 vị trí response target nếu cả 8 token được tính theo policy. 12 token prompt vẫn được dùng làm context để dự đoán response nhưng labels tại đó bị ignore. Nếu end-of-turn token nằm ngoài 8 token thì cần xem policy và có thể bổ sung vào target.

**Bài 3.** Tổng trọng số là 10; xác suất lần lượt 0,6; 0,3; 0,1. Nếu tăng trọng số task thứ ba quá cao, mô hình có thể overfit nhóm nhỏ hoặc làm giảm năng lực ở task khác; cần theo dõi metric và số lần lặp thực tế.

**Bài 4.** Chunk test gần như có cùng ngữ cảnh hoặc nội dung với chunk train, nên mô hình có thể ghi nhớ tài liệu thay vì tổng quát hóa. Split theo document family/source hoặc theo thời gian để toàn bộ tài liệu cùng họ nằm trong một split.

**Bài 5.** 308 token cuối có thể chứa một phần target, EOS hoặc cấu trúc kết thúc; ví dụ bị cắt sẽ không còn câu trả lời hoàn chỉnh. Có thể rút gọn context có kiểm soát, chia tài liệu thành chunk, hoặc loại record nếu không thể bảo toàn target và điều kiện cần thiết.

**Bài 6.** Special tokens có thể bị chèn hai lần, làm template lệch so với pretraining format. Render và decode một số mẫu, kiểm tra token IDs ở ranh giới role, EOS và số lượng special tokens.

**Bài 7.** Không đạt tiêu chí format vì có văn bản ngoài JSON. Dùng JSON parser/schema validator để kiểm tra tính hợp lệ và không có phần dư ngoài cấu trúc.

**Bài 8.** Model có thể thiên lệch, bỏ qua lỗi thực tế hoặc đánh giá theo phong cách của chính nó. Cần kiểm tra tự động, audit người/chuyên gia trên mẫu phân tầng, đánh giá bằng judge độc lập đã hiệu chuẩn và test trên benchmark riêng.

**Bài 9.** Có thể do SFT data quá thiên về JSON, learning rate cao, huấn luyện quá lâu hoặc mixture thiếu dữ liệu dịch. Kiểm tra metric theo task, data proportions/token counts, learning curves và regression suite; thử điều chỉnh mixture, learning rate hoặc số bước.

## 18. Checklist thiết kế instruction tuning

- [ ] Đã xác định hành vi mục tiêu và taxonomy tác vụ.
- [ ] Mỗi instruction đủ rõ để xác định target tốt.
- [ ] Target đúng, liên quan, đầy đủ và tuân thủ ràng buộc.
- [ ] Hội thoại dùng đúng role và chat template của checkpoint.
- [ ] Tool calls và tool results đúng cấu trúc nếu có.
- [ ] Dataset có metadata, provenance và quyền sử dụng rõ ràng.
- [ ] Đã kiểm tra chất lượng annotation và bất đồng nhãn.
- [ ] Synthetic data được kiểm chứng độc lập.
- [ ] Đã deduplicate và audit các prompt-target conflicts.
- [ ] Split theo nguồn/document family/thời gian để giảm leakage.
- [ ] Tokenization dùng tokenizer đúng model.
- [ ] Truncation không cắt target hoặc EOS âm thầm.
- [ ] Packing xử lý đúng ranh giới mẫu và attention policy.
- [ ] Padding labels được ignore.
- [ ] Response-only loss mask đã được decode và xác minh.
- [ ] End-of-turn tokens cần thiết được học.
- [ ] Sampling cân bằng theo task và token counts được theo dõi.
- [ ] Validation/test độc lập với train và synthetic generation.
- [ ] Đánh giá có metric theo task, human review và regression suite.
- [ ] Dataset, tokenizer, template, checkpoint và adapter được version hóa.

**Ghi nhớ:** Instruction tuning là SFT được thiết kế để mô hình làm theo chỉ dẫn. Kết quả phụ thuộc cả chất lượng prompt-target lẫn định dạng hội thoại, tokenizer, sampling và loss mask. Response-only loss dùng prompt làm context nhưng chỉ tính loss trên vùng assistant được chọn; special tokens kết thúc turn cần được xử lý đúng. Dataset phải đa dạng, đúng, nhất quán, có provenance và được kiểm tra duplicate/leakage. Sau huấn luyện, đánh giá theo từng năng lực và chạy regression suite để phát hiện suy giảm. Một pipeline tốt nối liền **thiết kế hành vi, chất lượng dữ liệu, huấn luyện có kiểm soát và đánh giá độc lập**.
