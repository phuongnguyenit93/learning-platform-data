# Tiền huấn luyện, fine-tuning và khác biệt về dữ liệu cần thiết

Một mô hình ngôn ngữ lớn thường được phát triển qua nhiều giai đoạn. Trước tiên, mô hình được **tiền huấn luyện (pretraining)** trên lượng văn bản hoặc dữ liệu đa phương thức lớn để học biểu diễn và quy luật tổng quát. Sau đó, mô hình có thể được **fine-tuning** trên dữ liệu hẹp hơn để thực hiện một nhiệm vụ, tuân theo chỉ dẫn hoặc thích nghi với một miền chuyên môn.

Hai giai đoạn này khác nhau về mục tiêu học, phân phối dữ liệu, cách tổ chức nhãn, lượng dữ liệu và cách đánh giá. Pretraining thường cần dữ liệu rộng, đa dạng và đủ lớn để mô hình học kiến thức/ngôn ngữ tổng quát. Fine-tuning thường cần ít dữ liệu hơn, nhưng dữ liệu phải sát mục tiêu, có chất lượng cao và đại diện đúng cho cách mô hình sẽ được sử dụng. “Ít hơn” không có nghĩa là vài ví dụ luôn đủ: nhu cầu thực tế phụ thuộc độ lớn mô hình, mức khác biệt miền dữ liệu, độ khó nhiệm vụ và mức chất lượng mong muốn.

Bài thuộc chương **Mô hình ngôn ngữ** của module **AI_DEEP_LEARNING**: thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

Sau bài học, người học có thể:

- Giải thích mục tiêu và quy trình của pretraining, supervised fine-tuning và domain adaptation.
- Phân biệt causal language modeling, masked language modeling và các mục tiêu tiền huấn luyện khác.
- Phân tích vì sao dữ liệu pretraining cần rộng, đa dạng, còn dữ liệu fine-tuning cần sát mục tiêu và được tuyển chọn kỹ.
- Ước lượng ảnh hưởng của số token, số epoch, dữ liệu lặp, chất lượng và contamination.
- Chọn full fine-tuning hoặc parameter-efficient fine-tuning như LoRA.
- Xây dựng pipeline fine-tuning causal language model với nhãn bỏ qua padding.
- Đánh giá khả năng tổng quát hóa, overfitting, catastrophic forgetting và rò rỉ dữ liệu.

## 1. Bức tranh tổng thể: pretraining và fine-tuning

Một quy trình phát triển mô hình ngôn ngữ có thể gồm:

~~~text
Dữ liệu thô quy mô lớn
        |
        v
Lọc, chuẩn hóa, khử trùng lặp, trộn dữ liệu
        |
        v
PRETRAINING
Học dự đoán token / biểu diễn tổng quát
        |
        v
Base language model
        |
        +-------------------------------+
        |                               |
        v                               v
Supervised fine-tuning             Domain adaptation
Học cách làm theo tác vụ           Thích nghi phân phối chuyên ngành
        |                               |
        +---------------+---------------+
                        |
                        v
                 Mô hình downstream
                        |
                        v
         Đánh giá, kiểm thử, triển khai
~~~

Đây là sơ đồ khái quát, không phải pipeline bắt buộc duy nhất. Một hệ thống có thể dùng instruction tuning, preference optimization, reinforcement learning, continued pretraining hoặc nhiều bước fine-tuning nối tiếp.

### 1.1. Pretraining học điều gì?

Pretraining cung cấp một mục tiêu tự giám sát hoặc giám sát yếu có thể tạo tín hiệu học từ lượng dữ liệu lớn mà không cần con người gán nhãn từng ví dụ. Với causal language model, mô hình học dự đoán token tiếp theo dựa trên các token trước đó.

Qua quá trình này, mô hình có thể học:

- Cấu trúc cú pháp và quan hệ ngữ nghĩa.
- Cách dùng từ, phong cách và quy luật diễn ngôn.
- Một phần kiến thức được phản ánh trong dữ liệu huấn luyện.
- Các mẫu suy luận hoặc thao tác ngôn ngữ xuất hiện trong dữ liệu.
- Cách biểu diễn token và ngữ cảnh trong không gian ẩn.

Pretraining không bảo đảm mọi kiến thức đều đúng, cập nhật hoặc được ghi nhớ chính xác. Mô hình phản ánh phân phối, độ phủ, thiên lệch và lỗi trong dữ liệu đã học.

### 1.2. Fine-tuning học điều gì?

Fine-tuning tiếp tục cập nhật một phần hoặc toàn bộ tham số của mô hình đã được pretrain để tối ưu cho một mục tiêu cụ thể:

- Phân loại văn bản hoặc gán nhãn token.
- Trích xuất thông tin, tóm tắt hoặc trả lời câu hỏi.
- Tuân theo định dạng đầu ra và chỉ dẫn.
- Dùng thuật ngữ, quy trình hoặc phong cách của một miền chuyên môn.
- Thích nghi với ngôn ngữ, dữ liệu hoặc phân phối đầu vào đặc thù.

Fine-tuning không phải lúc nào cũng dạy kiến thức mới. Nó có thể chủ yếu thay đổi hành vi, cách ưu tiên thông tin, cấu trúc đầu ra hoặc ranh giới quyết định của mô hình.

## 2. Pretraining: mục tiêu học và dữ liệu

### 2.1. Causal language modeling

Với chuỗi token \(x_1,x_2,\ldots,x_T\), causal language model phân rã xác suất chuỗi:

$$
P(x_1,\ldots,x_T)=
\prod_{t=1}^{T}P(x_t\mid x_{<t}).
$$

Mục tiêu huấn luyện thường là negative log-likelihood:

$$
\mathcal{L}_{\mathrm{CLM}}=
-\sum_{t=1}^{T}\log P_\theta(x_t\mid x_{<t}).
$$

Trong thực tế, loss thường được tính trung bình trên các token hợp lệ trong batch. Token đầu chuỗi có thể có quy tắc đặc biệt tùy BOS và cách dịch input/target.

Ví dụ chuỗi:

~~~text
Input:  [BOS, Mô, hình, học]
Target: [Mô, hình, học, máy]
~~~

Ở mỗi vị trí, mô hình chỉ được dùng ngữ cảnh bên trái để dự đoán token mục tiêu tiếp theo. Causal mask ngăn thông tin từ tương lai lọt vào dự đoán.

### 2.2. Masked language modeling

Masked language modeling (MLM) che một số token trong đầu vào rồi yêu cầu mô hình dự đoán lại chúng từ ngữ cảnh hai chiều:

~~~text
Input:  [Mô, hình, [MASK], ngôn, ngữ]
Target: [          học          ]
~~~

MLM thường dùng encoder hai chiều. Mô hình có thể nhìn cả token bên trái và bên phải vị trí bị che, khác với causal LM chỉ nhìn quá khứ.

MLM phù hợp với một số mục tiêu học biểu diễn và tác vụ hiểu ngôn ngữ. Causal LM phù hợp với sinh chuỗi tự hồi quy. Không nên so sánh loss hoặc perplexity của hai mục tiêu như thể chúng cùng một đại lượng.

### 2.3. Span corruption và mục tiêu encoder-decoder

Một số mô hình encoder-decoder che một đoạn (span) trong văn bản đầu vào và học sinh lại phần bị che. Mục tiêu này kết hợp hiểu ngữ cảnh nguồn với sinh chuỗi đích.

Các dạng corruption khác nhau tạo inductive bias và cách sử dụng dữ liệu khác nhau. Khi chọn mô hình nền, phải xem mục tiêu pretraining có phù hợp với downstream task hay không.

### 2.4. Vì sao pretraining thường cần dữ liệu lớn?

Mô hình phải học từ nhiều chủ đề, cách diễn đạt, cấu trúc và ngữ cảnh khác nhau. Nếu dữ liệu quá hẹp, mô hình có thể học tốt phân phối nhỏ nhưng yếu khi gặp cách diễn đạt hoặc miền chưa thấy.

Nhu cầu dữ liệu còn phụ thuộc:

- Số tham số và kiến trúc mô hình.
- Tokenizer và số token thực tế sau tokenization.
- Độ đa dạng, độ sạch và mức lặp của corpus.
- Số bước tối ưu và batch token.
- Chất lượng/độ phủ của các miền, ngôn ngữ và thể loại.
- Mục tiêu pretraining và mức độ khó của dữ liệu.

Không có một con số token chung phù hợp mọi mô hình. Mô hình nhỏ, mục tiêu hẹp có thể học hữu ích từ corpus nhỏ hơn; mô hình lớn muốn có năng lực rộng thường cần dữ liệu và compute đáng kể.

## 3. Dữ liệu pretraining: quy mô, độ phủ và chất lượng

### 3.1. Độ rộng và đa dạng

Corpus pretraining thường kết hợp nhiều nguồn:

- Sách, bài viết, tài liệu tham khảo và nội dung giáo dục.
- Trang web, diễn đàn và tài liệu kỹ thuật.
- Mã nguồn và tài liệu lập trình nếu mục tiêu cần năng lực code.
- Nhiều ngôn ngữ, thể loại và mức độ chuyên môn.
- Dữ liệu hình ảnh, âm thanh hoặc video nếu mô hình đa phương thức.

Mục tiêu là tạo phân phối dữ liệu đủ rộng để mô hình học các quy luật có khả năng tái sử dụng. Tuy nhiên, tăng số nguồn không tự động làm corpus tốt hơn. Nguồn kém chất lượng, spam, nội dung sao chép hoặc sai lệch có thể làm giảm chất lượng huấn luyện.

### 3.2. Chất lượng dữ liệu

Các bước xử lý phổ biến:

1. Loại tài liệu rỗng, hỏng mã hóa, quá ngắn hoặc không đúng định dạng.
2. Phát hiện spam, boilerplate, nội dung tự động sinh chất lượng thấp và trang lặp.
3. Chuẩn hóa Unicode, khoảng trắng và định dạng theo quy tắc nhất quán.
4. Khử trùng lặp chính xác và gần đúng.
5. Lọc theo ngôn ngữ, miền và chất lượng nếu cần.
6. Loại hoặc xử lý dữ liệu nhạy cảm theo chính sách và cơ sở pháp lý phù hợp.
7. Tách tập đánh giá và kiểm tra contamination trước khi huấn luyện.

Lọc quá mạnh cũng có rủi ro: mô hình có thể mất dữ liệu hiếm, phương ngữ, ngôn ngữ ít tài nguyên hoặc phong cách chuyên ngành. Vì vậy, cần đo cả chất lượng và độ đa dạng sau mỗi bước lọc.

### 3.3. Deduplication

Trùng lặp làm tăng số lần mô hình nhìn thấy cùng nội dung mà không tăng tương ứng độ phủ thông tin. Nó có thể khiến mô hình ghi nhớ ví dụ lặp, làm sai lệch thống kê dữ liệu và tạo rò rỉ giữa train với validation/test.

Có thể khử trùng lặp:

- **Exact deduplication:** so sánh hash của văn bản đã chuẩn hóa.
- **Near-duplicate detection:** dùng shingles, MinHash hoặc embedding để phát hiện nội dung gần giống.
- **Document-level và paragraph-level:** phát hiện bản sao toàn tài liệu hoặc đoạn văn được sao chép giữa các tài liệu.

Near-duplicate threshold cần điều chỉnh theo miền. Hai tài liệu cùng mẫu biểu có thể giống nhau về cấu trúc nhưng chứa dữ kiện khác; xóa nhầm có thể làm mất ví dụ hợp lệ.

### 3.4. Data mixture và sampling

Khi corpus có nhiều miền, có thể trộn dữ liệu theo tỷ lệ. Tỷ lệ lấy mẫu không nhất thiết bằng tỷ lệ nguồn thô. Ví dụ, một ngôn ngữ ít dữ liệu có thể được oversample để mô hình học tốt hơn, nhưng oversampling quá mức có thể làm mô hình lệch khỏi phân phối triển khai.

Một cách biểu diễn mixture:

$$
P_{\mathrm{mix}}(x)=\sum_{i=1}^{K}\alpha_iP_i(x),
\qquad
\sum_{i=1}^{K}\alpha_i=1,
$$

trong đó \(P_i\) là phân phối của nguồn/miền i và \(\alpha_i\) là trọng số lấy mẫu.

Tỷ lệ tốt phụ thuộc mục tiêu, chất lượng từng nguồn, mức độ hiếm và yêu cầu downstream. Nên lưu manifest và phiên bản mixture để tái lập thí nghiệm.

### 3.5. Token count khác document count

Một triệu tài liệu ngắn không tương đương một triệu tài liệu dài. Với mô hình ngôn ngữ, số token sau tokenizer thường là thước đo hữu ích hơn số file hoặc số câu.

Hai corpus có cùng số từ cũng có thể tạo số token khác nhau vì tokenizer, ngôn ngữ, mã nguồn và ký hiệu. Báo cáo dữ liệu nên nêu:

- Số tài liệu và số token sau tokenizer.
- Phân phối độ dài.
- Tỷ lệ theo ngôn ngữ/miền/nguồn.
- Tỷ lệ dữ liệu bị lọc, trùng lặp hoặc cắt.
- Phiên bản tokenizer và quy trình tiền xử lý.

## 4. Scaling: quan hệ giữa mô hình, token và compute

Kết quả pretraining phụ thuộc đồng thời vào kích thước mô hình, số token và ngân sách tính toán. Tăng tham số nhưng không tăng dữ liệu hoặc compute tương ứng có thể dẫn đến mô hình chưa được huấn luyện đủ; tăng token mà mô hình quá nhỏ cũng có thể không tận dụng hết dữ liệu.

Các nghiên cứu scaling law và compute-optimal training cho thấy có sự đánh đổi giữa số tham số và số token trong một ngân sách compute nhất định. Tuy nhiên, tỷ lệ tối ưu thay đổi theo kiến trúc, dữ liệu, mục tiêu và cách đo; không nên dùng một quy tắc cố định như định luật cho mọi dự án.

### 4.1. Token lặp và số epoch

Nếu corpus có N token và mô hình được huấn luyện E epoch, số token mà pipeline đưa qua mô hình gần:

$$
N_{\mathrm{seen}}\approx E N,
$$

nếu mỗi epoch duyệt toàn bộ corpus đúng một lần. Với sampling, packing, filtering hoặc training schedule phức tạp, cần tính theo token thực tế đã xử lý.

Lặp dữ liệu có thể hữu ích khi corpus nhỏ hoặc cần tiếp tục huấn luyện, nhưng lặp quá nhiều làm giảm tính đa dạng hiệu dụng và tăng nguy cơ memorization/overfitting.

### 4.2. Packing sequence

Các tài liệu ngắn thường được ghép vào một chuỗi dài để tận dụng context window và giảm padding. Khi packing, phải xác định ranh giới tài liệu:

- Có chèn EOS giữa các tài liệu không?
- Attention có được phép đi qua ranh giới tài liệu không?
- Loss có tính trên token đặc biệt hay không?
- Position IDs được reset hay tiếp tục?

Nếu mục tiêu yêu cầu các tài liệu độc lập, attention không nên vô tình truyền thông tin từ tài liệu trước sang tài liệu sau. Có thể dùng document boundary mask hoặc packing strategy tương ứng.

### 4.3. Context length không phải số token dữ liệu tổng

Context length là số token mô hình xử lý trong một đoạn hoặc một lần forward. Tổng số token pretraining là lượng dữ liệu mô hình đã thấy qua nhiều bước. Tăng context length không thay thế nhu cầu có corpus đa dạng; tăng corpus cũng không tự làm mô hình xử lý được chuỗi dài hơn giới hạn kiến trúc.

## 5. Fine-tuning: thích nghi mô hình đã pretrain

Fine-tuning bắt đầu từ checkpoint đã có tham số học được. Thay vì học mọi quy luật từ đầu, mô hình điều chỉnh biểu diễn và hành vi dựa trên dữ liệu downstream.

### 5.1. Supervised fine-tuning (SFT)

SFT dùng các cặp input-target hoặc instruction-response:

~~~text
Instruction: Tóm tắt đoạn văn sau trong ba câu.
Input:       [nội dung nguồn]
Target:      [bản tóm tắt tham chiếu]
~~~

Với causal LM, mô hình được huấn luyện dự đoán các token của target theo ngữ cảnh prompt và các token target trước đó. Tùy định dạng, loss có thể chỉ tính trên phần response, không tính prompt.

SFT thường nhằm:

- Dạy mô hình làm theo chỉ dẫn.
- Chuẩn hóa phong cách và định dạng đầu ra.
- Cải thiện tác vụ cụ thể như trích xuất, phân loại bằng văn bản hoặc tóm tắt.
- Giúp mô hình dùng kiến thức đã học theo một cách hữu ích hơn.

Chất lượng cặp prompt-response thường quan trọng hơn việc chỉ tăng số lượng ví dụ một cách thiếu kiểm soát.

### 5.2. Domain-adaptive fine-tuning và continued pretraining

Khi cần thích nghi với miền chuyên ngành, có thể tiếp tục pretraining trên văn bản miền đó bằng cùng mục tiêu tự giám sát. Cách này thường gọi là continued pretraining hoặc domain-adaptive pretraining.

Sau đó, có thể SFT trên ví dụ có nhãn/đầu ra mong muốn.

Ví dụ một hệ thống hỗ trợ kỹ thuật y tế:

1. Continued pretraining trên tài liệu y khoa được phép sử dụng để tăng độ quen thuộc thuật ngữ và văn phong.
2. SFT trên ví dụ hỏi-đáp đã được chuyên gia rà soát để học cách trả lời theo nhiệm vụ.
3. Đánh giá bằng bộ câu hỏi độc lập, có chuyên gia chấm độ chính xác và mức độ an toàn.

Không nên xem continued pretraining là cách tự động biến dữ liệu thành tri thức chính xác; nó vẫn học phân phối và có thể hấp thụ lỗi trong tài liệu.

### 5.3. Instruction tuning và preference alignment

Instruction tuning là dạng SFT dùng chỉ dẫn đa dạng để mô hình học cách làm theo yêu cầu. Preference optimization hoặc các phương pháp alignment tiếp theo có thể dùng cặp câu trả lời được ưu tiên/không ưu tiên để điều chỉnh hành vi.

Các bước này không đồng nghĩa:

- SFT học từ câu trả lời mục tiêu.
- Preference learning học từ quan hệ ưu tiên giữa các câu trả lời.
- Reinforcement learning có thể tối ưu theo reward signal và chính sách cụ thể.

Chúng có thể được kết hợp, nhưng dữ liệu, mục tiêu và đánh giá cần được thiết kế riêng.

## 6. Fine-tuning cần bao nhiêu dữ liệu?

Không có ngưỡng số mẫu áp dụng chung. Một bộ dữ liệu vài trăm ví dụ được chọn kỹ có thể cải thiện một định dạng hẹp; cùng số lượng đó có thể không đủ cho nhiệm vụ nhiều miền, nhiều lớp hoặc yêu cầu độ bao phủ cao.

Nhu cầu dữ liệu phụ thuộc:

- **Khoảng cách miền:** dữ liệu downstream giống pretraining đến đâu.
- **Độ khó và phạm vi nhiệm vụ:** một format hẹp hay nhiều năng lực khác nhau.
- **Năng lực checkpoint:** mô hình đã biết ngôn ngữ/kiến thức nền cần thiết chưa.
- **Độ sạch của nhãn:** nhãn sai làm tín hiệu fine-tuning nhiễu.
- **Độ đa dạng:** số tình huống, cách diễn đạt, nhóm người dùng và trường hợp biên.
- **Mức cập nhật tham số:** full fine-tuning, LoRA hay chỉ train head.
- **Mục tiêu tổng quát hóa:** dùng trong một tập tình huống cố định hay phục vụ nhiều đầu vào chưa thấy.

### 6.1. Ít dữ liệu nhưng chất lượng cao

Một tập fine-tuning nhỏ có thể hữu ích nếu:

- Ví dụ đúng với hành vi cần học.
- Input và output được định dạng nhất quán.
- Có đủ các trường hợp thường gặp và trường hợp biên.
- Không chứa mâu thuẫn hoặc câu trả lời sai.
- Bao phủ các biến thể ngôn ngữ và cấu trúc đầu vào thực tế.

Tuy nhiên, tập nhỏ dễ khiến mô hình ghi nhớ mẫu, học shortcut hoặc thất bại trên ví dụ ngoài phân phối. Cần validation độc lập và phân tích lỗi theo nhóm.

### 6.2. Tăng dữ liệu có ích khi nào?

Thêm dữ liệu có thể cải thiện:

- Độ bao phủ tình huống.
- Khả năng xử lý cách diễn đạt đa dạng.
- Độ bền vững với nhiễu và trường hợp hiếm.
- Cân bằng giữa các lớp hoặc miền.

Nhưng thêm dữ liệu sai, trùng lặp, mâu thuẫn hoặc không liên quan có thể làm giảm chất lượng. Hãy xem learning curve theo số ví dụ/token và đo chất lượng từng lát dữ liệu.

### 6.3. Ví dụ learning curve

Có thể tạo các tập con tăng dần, ví dụ 10%, 25%, 50%, 75%, 100% dữ liệu fine-tuning; giữ validation cố định và so sánh metric:

~~~text
Số ví dụ train:   10%   25%   50%   75%   100%
Validation score:  ...   ...   ...   ...   ...
~~~

Nếu metric tăng đều, thêm dữ liệu có thể còn hữu ích. Nếu đường cong bão hòa, nên xem lại chất lượng, nhãn, kiến trúc, prompt format hoặc mục tiêu. Nếu metric validation giảm trong khi train tăng, có thể mô hình đang overfit hoặc dữ liệu mới làm lệch phân phối.

## 7. Full fine-tuning và Parameter-Efficient Fine-Tuning

### 7.1. Full fine-tuning

Full fine-tuning cập nhật hầu hết hoặc toàn bộ tham số mô hình:

$$
\theta\leftarrow\theta-\eta\nabla_\theta\mathcal{L}.
$$

Ưu điểm:

- Linh hoạt, có thể thay đổi mọi lớp biểu diễn.
- Phù hợp khi dữ liệu đủ và cần thích nghi sâu.
- Không cần thiết kế adapter riêng nếu chỉ cần một checkpoint.

Hạn chế:

- Tốn bộ nhớ optimizer state, gradient và activation.
- Lưu checkpoint lớn.
- Có thể làm mất một phần năng lực nền nếu dữ liệu hẹp hoặc learning rate quá cao.
- Mỗi nhiệm vụ có thể cần một bản checkpoint riêng.

### 7.2. LoRA

Low-Rank Adaptation (LoRA) giữ trọng số gốc \(W_0\) cố định và học một cập nhật hạng thấp:

$$
W=W_0+\Delta W,
\qquad
\Delta W=\frac{\alpha}{r}BA,
$$

trong đó:

- \(A\in\mathbb{R}^{r\times d_{\mathrm{in}}}\).
- \(B\in\mathbb{R}^{d_{\mathrm{out}}\times r}\).
- r là rank nhỏ hơn nhiều so với kích thước trọng số.
- \(\alpha\) là hệ số scale.

Số tham số adapter là \(r(d_{\mathrm{in}}+d_{\mathrm{out}})\), thường nhỏ hơn \(d_{\mathrm{in}}d_{\mathrm{out}}\) khi r nhỏ.

LoRA thường gắn vào các projection như query/value hoặc các linear layers khác tùy mô hình. Chỉ tham số adapter được cập nhật; trọng số gốc được giữ nguyên trong quá trình huấn luyện adapter.

### 7.3. Các phương pháp PEFT khác

- **Adapters:** thêm các module nhỏ vào giữa block và chỉ huấn luyện module đó.
- **Prefix tuning:** học các vector prefix được đưa vào attention như key/value bổ sung.
- **Prompt tuning:** học embedding prompt mềm thay vì chỉ dùng token văn bản rời rạc.
- **IA3 và các phương pháp scale:** học các vector điều chỉnh activation theo một số chiều.

PEFT giảm số tham số cần train và dung lượng adapter, nhưng không tự động loại bỏ chi phí forward/backward activation của mô hình nền. Mức tiết kiệm bộ nhớ và tốc độ phụ thuộc cách triển khai.

### 7.4. Khi nào chọn phương pháp nào?

| Tình huống | Lựa chọn nên thử | Lý do |
|---|---|---|
| Dataset nhỏ, GPU hạn chế | LoRA/adapter | Giảm số tham số train và optimizer state |
| Nhiều tác vụ dùng chung một base model | Adapter/LoRA riêng từng tác vụ | Dễ quản lý checkpoint nhỏ |
| Cần thay đổi sâu mô hình và có đủ compute | Full fine-tuning | Linh hoạt cập nhật mọi trọng số |
| Chỉ cần phân loại bằng biểu diễn có sẵn | Linear probe hoặc train head | Giữ nguyên backbone để kiểm tra chất lượng representation |
| Cần thêm kiến thức miền qua văn bản thô | Continued pretraining rồi SFT | Tách học phân phối miền khỏi học hành vi nhiệm vụ |

Đây là các điểm khởi đầu để thử nghiệm, không phải quy tắc tuyệt đối. Cần so sánh chất lượng, tài nguyên và độ ổn định trên cùng validation protocol.

## 8. Ví dụ PyTorch: fine-tuning causal language model

Ví dụ khái niệm dưới đây giả định tokenizer và model causal LM đã được tải từ một thư viện tương thích. Mục tiêu là làm rõ cách tạo input, labels, attention mask và bỏ qua padding trong loss.

### 8.1. Chuẩn bị batch

Với right padding, mỗi mẫu có input token IDs. Padding mask đánh dấu token thật; labels có thể đặt thành -100 ở PAD để CrossEntropyLoss bỏ qua.

~~~python
import torch
from torch.nn.utils.rnn import pad_sequence

def collate_causal_lm(batch, pad_token_id):
    # Mỗi item là tensor token IDs [L_i].
    input_ids = pad_sequence(
        batch,
        batch_first=True,
        padding_value=pad_token_id,
    )
    attention_mask = input_ids.ne(pad_token_id).long()

    labels = input_ids.clone()
    labels[attention_mask == 0] = -100

    return {
        "input_ids": input_ids,
        "attention_mask": attention_mask,
        "labels": labels,
    }
~~~

Nếu PAD token ID cũng có thể xuất hiện như token nội dung hợp lệ, không suy ra mask bằng phép so sánh token ID; hãy tạo mask từ lengths hoặc metadata trước padding. Một số tokenizer dùng EOS làm PAD; khi đó phải tạo attention mask theo độ dài thật để không che EOS hợp lệ.

### 8.2. Training step

Nhiều causal LM implementation tự dịch logits và labels bên trong model khi nhận labels. Nếu tự tính loss, phải shift đúng một bước:

~~~python
import torch
import torch.nn.functional as F

def causal_lm_loss(logits, labels):
    # logits: [B, T, V], labels: [B, T]
    shift_logits = logits[:, :-1, :].contiguous()
    shift_labels = labels[:, 1:].contiguous()
    return F.cross_entropy(
        shift_logits.view(-1, shift_logits.size(-1)),
        shift_labels.view(-1),
        ignore_index=-100,
    )
~~~

Token ở vị trí t được dự đoán từ prefix kết thúc tại t-1. Vì vậy, logits và labels phải được dịch đúng hướng. Không dịch hai lần nếu model.forward đã tự xử lý causal shift.

### 8.3. Vòng fine-tuning tối giản

~~~python
def train_one_epoch(model, dataloader, optimizer, device):
    model.train()
    total_loss = 0.0
    total_steps = 0

    for batch in dataloader:
        batch = {
            key: value.to(device)
            for key, value in batch.items()
        }
        optimizer.zero_grad(set_to_none=True)

        outputs = model(
            input_ids=batch["input_ids"],
            attention_mask=batch["attention_mask"],
        )
        loss = causal_lm_loss(outputs.logits, batch["labels"])
        loss.backward()
        optimizer.step()

        total_loss += loss.detach().item()
        total_steps += 1

    return total_loss / max(total_steps, 1)
~~~

Đây là khung huấn luyện tối giản. Trong dự án thực tế có thể cần gradient clipping, mixed precision, learning-rate scheduler, gradient accumulation, checkpointing và logging. Nếu dùng model API đã nhận labels và trả loss, không tự tính lại loss nếu chưa xác nhận semantics của model.

### 8.4. Chỉ tính loss trên response

Với instruction tuning, có thể không tính loss trên prompt mà chỉ tính trên response:

~~~text
Input:  [system tokens] [user prompt] [assistant response]
Labels: [-100 ...      ] [-100 ...    ] [response token IDs]
~~~

Mask labels cho prompt bằng -100, còn giữ token response và EOS theo mục tiêu. Cách này khiến gradient tập trung vào phần mô hình cần sinh. Một số recipe vẫn tính loss trên toàn chuỗi hội thoại; phải ghi rõ lựa chọn và dùng nhất quán.

## 9. Ví dụ LoRA với thư viện PEFT

Ví dụ dưới đây minh họa cách gắn LoRA vào các projection của một causal LM bằng thư viện PEFT. Tên target module phụ thuộc kiến trúc cụ thể; cần kiểm tra tên module thực tế của checkpoint trước khi cấu hình.

~~~python
from peft import LoraConfig, get_peft_model, TaskType

lora_config = LoraConfig(
    task_type=TaskType.CAUSAL_LM,
    r=8,
    lora_alpha=16,
    lora_dropout=0.05,
    target_modules=["q_proj", "v_proj"],
)

peft_model = get_peft_model(base_model, lora_config)
peft_model.print_trainable_parameters()
~~~

Nếu model dùng tên khác như c_attn, query_key_value hoặc fused projection, danh sách target_modules trên sẽ không phù hợp. Phải inspect model.named_modules() và xác nhận adapter được gắn vào đúng layer.

Sau huấn luyện, lưu adapter và cấu hình đi kèm. Khi inference, tải đúng base checkpoint/version và gắn adapter tương ứng; adapter không phải lúc nào cũng là một model độc lập có thể chạy mà không có base weights.

## 10. Learning rate, số epoch và nguy cơ overfitting

Fine-tuning thường dùng learning rate nhỏ hơn so với huấn luyện mô hình từ đầu, nhưng giá trị cụ thể phụ thuộc optimizer, batch/token budget, kích thước mô hình, PEFT/full tuning và dữ liệu.

Các yếu tố cần kiểm soát:

- Learning rate và warmup.
- Số epoch hoặc số optimizer steps.
- Effective batch size theo token.
- Weight decay và dropout.
- Gradient clipping nếu cần.
- Scheduler và tiêu chí dừng.
- Checkpoint selection trên validation.

### 10.1. Dấu hiệu overfitting

- Train loss tiếp tục giảm nhưng validation loss tăng.
- Chất lượng tốt trên prompt quen thuộc nhưng giảm trên cách diễn đạt mới.
- Mô hình lặp lại nguyên văn ví dụ train.
- Đầu ra bị thu hẹp vào một phong cách hoặc mẫu câu.
- Hiệu năng giảm trên các nhóm dữ liệu ngoài miền fine-tuning.

Có thể giảm overfitting bằng cách tăng độ đa dạng và chất lượng dữ liệu, giảm số epoch/learning rate, regularization, PEFT hoặc dừng sớm theo validation.

### 10.2. Catastrophic forgetting

Fine-tuning quá mạnh trên một miền hẹp có thể làm mô hình giảm năng lực ở các miền hoặc tác vụ trước đó. Hiện tượng này gọi là catastrophic forgetting.

Các cách giảm rủi ro:

- Giữ learning rate phù hợp và hạn chế số bước.
- Trộn một phần dữ liệu nền hoặc dữ liệu đa miền khi mục tiêu cho phép.
- Dùng PEFT để hạn chế số tham số thay đổi.
- Theo dõi một bộ đánh giá tổng quát bên cạnh validation chuyên ngành.
- Lưu checkpoint gốc để có thể so sánh hoặc quay lại.

PEFT giảm phạm vi cập nhật nhưng không bảo đảm không quên; adapter vẫn có thể làm thay đổi mạnh hành vi khi được áp dụng.

## 11. Đánh giá pretraining và fine-tuning

### 11.1. Perplexity

Với causal LM, perplexity trên tập đánh giá có thể viết:

$$
\operatorname{PPL}=
\exp\left(
-\frac{1}{N}\sum_{i=1}^{N}\log P_\theta(x_i\mid x_{<i})
\right),
$$

trong đó N là số token được tính. PPL thấp hơn biểu thị mô hình gán xác suất cao hơn cho chuỗi đánh giá theo tokenizer và mục tiêu đã dùng.

Chỉ so sánh PPL khi tokenizer, cách chuẩn hóa, dữ liệu, mask và mục tiêu đủ tương đồng. PPL không trực tiếp đo độ hữu ích của câu trả lời, độ chính xác sự kiện hay mức tuân thủ chỉ dẫn.

### 11.2. Task metrics

Chọn metric theo nhiệm vụ:

- Classification: accuracy, macro-F1, precision/recall.
- Extraction: exact match, token/span F1.
- Summarization: ROUGE hoặc metric phù hợp, kèm đánh giá con người nếu cần.
- Generation: chất lượng nội dung, factuality, format validity, latency và chi phí.
- Instruction following: tỷ lệ hoàn thành yêu cầu, tính nhất quán và độ an toàn theo rubric.

Metric tự động có thể không phản ánh đầy đủ chất lượng sinh. Với nhiệm vụ quan trọng, nên có đánh giá chuyên gia hoặc human evaluation với rubric rõ ràng và quy trình giảm thiên lệch.

### 11.3. Validation và test

Validation được dùng để chọn checkpoint, learning rate, epoch và cấu hình. Test chỉ nên được dùng để đánh giá cuối sau khi đã khóa quyết định.

Nếu liên tục thay đổi mô hình dựa trên test score, test dần trở thành một phần của quá trình huấn luyện và kết quả cuối bị lạc quan.

## 12. Contamination, leakage và quản trị dữ liệu

### 12.1. Data contamination

Contamination xảy ra khi nội dung của bộ validation/test xuất hiện trong pretraining hoặc fine-tuning, trực tiếp hoặc dưới dạng gần trùng lặp. Mô hình có thể đạt điểm cao do đã nhìn thấy nội dung hoặc đáp án, không phải do tổng quát hóa.

Biện pháp:

- Deduplicate train với validation/test ở cấp tài liệu và đoạn.
- Dùng câu hỏi/benchmark mới hoặc dữ liệu đánh giá được giữ kín khi phù hợp.
- Kiểm tra near-duplicate và prompt/answer leakage.
- Ghi rõ ngày chốt dữ liệu và nguồn corpus.

Với mô hình pretrained từ bên ngoài, có thể không biết toàn bộ corpus. Khi đó cần nêu giới hạn này và tránh khẳng định tuyệt đối rằng benchmark chưa từng xuất hiện trong pretraining.

### 12.2. Data leakage trong fine-tuning

Rò rỉ có thể xảy ra khi:

- Một người dùng/bệnh nhân/tài liệu xuất hiện ở cả train và test.
- Các bản sao hoặc biến thể rất gần của một mẫu bị chia sang hai split.
- Nhãn hoặc trường kết quả bị đưa vào input.
- Dữ liệu tương lai được dùng để dự đoán quá khứ trong time series.
- Prompt đánh giá chứa đáp án hoặc metadata không có trong thực tế.

Split phải theo đơn vị độc lập phù hợp: người dùng, bệnh nhân, tài liệu, dự án, thời gian hoặc nguồn dữ liệu.

### 12.3. Quyền sử dụng và dữ liệu nhạy cảm

Trước khi đưa dữ liệu vào pretraining/fine-tuning, cần xác định quyền sử dụng, điều khoản cấp phép, cơ sở xử lý dữ liệu cá nhân, yêu cầu lưu trữ và quyền xóa. Không mặc định dữ liệu công khai có nghĩa là được phép dùng cho mọi mục đích.

Giảm thiểu dữ liệu cá nhân và bí mật không cần thiết; kiểm soát truy cập, log và bản sao checkpoint. Nếu mô hình được fine-tune trên dữ liệu nhạy cảm, cần đánh giá nguy cơ ghi nhớ và tiết lộ thông tin qua prompt hoặc extraction attack.

## 13. So sánh pretraining và fine-tuning

| Khía cạnh | Pretraining | Fine-tuning |
|---|---|---|
| Mục tiêu | Học biểu diễn/ngôn ngữ tổng quát hoặc mục tiêu nền | Thích nghi với tác vụ, hành vi hoặc miền cụ thể |
| Dữ liệu | Rộng, đa dạng, thường quy mô lớn | Hẹp hơn, sát mục tiêu, nhãn/đầu ra được kiểm soát |
| Nhãn | Thường tự giám sát hoặc tạo từ chính dữ liệu | Thường có nhãn, prompt-response hoặc preference |
| Số token | Thường rất lớn | Thường ít hơn đáng kể, tùy nhiệm vụ |
| Chi phí | Rất cao, huấn luyện từ đầu hoặc tiếp tục quy mô lớn | Thấp hơn nếu bắt đầu từ checkpoint pretrained |
| Cập nhật tham số | Thường cập nhật toàn mô hình | Full tuning hoặc PEFT |
| Rủi ro chính | Dữ liệu kém, bias, contamination, compute inefficiency | Overfitting, forgetting, nhãn sai, leakage |
| Đánh giá | Loss/PPL, benchmark rộng, khả năng chuyển giao | Task metrics, generalization, robustness và hành vi |

Khác biệt quan trọng nhất là **mục tiêu và phân phối dữ liệu**, không phải một ngưỡng số mẫu cố định. Fine-tuning dùng ít dữ liệu hơn vì mô hình đã có biểu diễn nền, nhưng vẫn cần đủ ví dụ để bao phủ nhiệm vụ và trường hợp thực tế.

## 14. Quy trình thực tế để quyết định có cần pretraining hay fine-tuning

1. **Xác định khoảng cách nhiệm vụ:** mô hình nền đã làm được bao nhiêu phần việc nếu chỉ dùng prompt?
2. **Tạo baseline không cập nhật tham số:** thử prompting, retrieval hoặc linear probe nếu phù hợp.
3. **Xây bộ đánh giá độc lập:** phân tầng theo miền, độ khó, cách diễn đạt và trường hợp biên.
4. **Nếu thiếu kiến thức miền trong biểu diễn:** cân nhắc continued pretraining trên dữ liệu miền được phép dùng.
5. **Nếu thiếu hành vi/format/năng lực tác vụ:** tạo tập SFT chất lượng cao.
6. **Chọn cập nhật tham số:** train head, LoRA/adapter hoặc full fine-tuning theo tài nguyên và mục tiêu.
7. **Tăng dữ liệu theo learning curve:** so sánh các tập con và phân tích lỗi, không chỉ tăng số dòng.
8. **Theo dõi forgetting:** đánh giá cả tác vụ mục tiêu và năng lực nền cần giữ.
9. **Kiểm tra leakage/contamination:** rà split, near-duplicates, nguồn và thời điểm dữ liệu.
10. **Đánh giá triển khai:** latency, memory, chi phí, độ ổn định và khả năng cập nhật adapter/checkpoint.

### 14.1. Ví dụ chọn chiến lược

| Bối cảnh | Chiến lược ban đầu nên thử | Lý do |
|---|---|---|
| Phân loại cảm xúc với nhãn ít | Prompt/linear probe rồi LoRA hoặc train head | Mô hình nền có thể đã có biểu diễn hữu ích |
| Trích xuất trường từ hóa đơn với format cố định | SFT trên ví dụ đa dạng, có kiểm tra schema | Cần học cách xuất cấu trúc nhất quán |
| Tài liệu chuyên ngành có nhiều thuật ngữ mới | Continued pretraining, sau đó SFT nếu cần hành vi cụ thể | Tách thích nghi ngôn ngữ miền khỏi nhiệm vụ |
| Huấn luyện mô hình ngôn ngữ mới từ đầu | Pretraining trên corpus rộng và ngân sách phù hợp | Chưa có checkpoint nền để fine-tune |
| Nhiều khách hàng cần phong cách riêng | Base model chung và adapter/LoRA theo khách hàng | Giảm việc lưu nhiều bản model đầy đủ |

Đây là lựa chọn ban đầu để thử nghiệm; phải xác nhận bằng validation và đánh giá chi phí thực tế.

## 15. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Coi fine-tuning là pretraining thu nhỏ | Chọn sai mục tiêu và dữ liệu | Xác định rõ mục tiêu tự giám sát hay nhiệm vụ |
| Cho rằng fine-tuning luôn chỉ cần vài trăm mẫu | Thiếu độ bao phủ và tổng quát hóa | Dùng learning curve và phân tích coverage |
| Tăng dữ liệu mà không lọc | Thêm nhiễu, mâu thuẫn và bản sao | Kiểm soát chất lượng, dedup và nguồn |
| Không lưu tokenizer/version | Token count và cách xử lý input thay đổi | Lưu phiên bản tokenizer cùng checkpoint |
| Fine-tune quá nhiều epoch trên tập nhỏ | Overfit và forgetting | Theo dõi validation, giảm LR/epoch, cân nhắc PEFT |
| Chỉ đánh giá trên dữ liệu giống train | Điểm số cao nhưng không tổng quát | Tạo test độc lập theo đơn vị dữ liệu |
| Tính loss cả trên prompt khi không mong muốn | Mục tiêu tối ưu lệch khỏi response | Dùng labels mask đúng phần cần học |
| Dịch causal labels sai | Mô hình dự đoán sai vị trí token | Shift logits/labels đúng một bước |
| Dùng PAD ID để mask khi PAD trùng EOS | Che cả EOS hợp lệ hoặc sai length | Tạo attention mask từ lengths/metadata |
| Gắn LoRA vào module name không tồn tại | Adapter không được áp dụng như dự kiến | Inspect module names và trainable parameters |
| So sánh full tuning và LoRA nhưng không báo compute | Kết luận không công bằng | Báo trainable params, peak memory, latency và quality |
| Trộn benchmark vào train | Đánh giá bị contamination | Dedup, giữ test và kiểm tra leakage |
| Dùng dữ liệu công khai mà không rà quyền | Rủi ro pháp lý/quyền riêng tư | Kiểm tra license, nguồn và cơ sở sử dụng |

## 16. Bài tập tự kiểm tra

1. Nêu hai khác biệt chính giữa mục tiêu pretraining và supervised fine-tuning.
2. Vì sao causal language model dùng phân phối \(P(x_t\mid x_{<t})\)?
3. MLM khác causal LM ở quyền truy cập ngữ cảnh như thế nào?
4. Vì sao số token sau tokenizer thường hữu ích hơn số tài liệu khi báo quy mô corpus?
5. Deduplication giúp ích gì cho chất lượng pretraining và độ tin cậy benchmark?
6. Một corpus có 100 triệu token và được duyệt 3 epoch. Xấp xỉ có bao nhiêu token được mô hình nhìn thấy nếu không có filtering/packing làm thay đổi số lượng?
7. Vì sao continued pretraining và SFT có thể là hai bước liên tiếp trong domain adaptation?
8. Nêu ba yếu tố làm fine-tuning dataset nhỏ vẫn có thể cần nhiều ví dụ hơn dự kiến.
9. LoRA biểu diễn cập nhật trọng số bằng tích của hai ma trận nào? Vì sao số tham số có thể nhỏ hơn full update?
10. Vì sao PEFT không loại bỏ toàn bộ chi phí activation memory?
11. Một mô hình có train loss giảm nhưng validation loss tăng. Hãy nêu hai nguyên nhân và hai cách kiểm tra.
12. Vì sao cần đánh giá forgetting trên tác vụ nền sau fine-tuning?
13. Perplexity thấp hơn có bảo đảm câu trả lời đúng sự thật và làm theo chỉ dẫn tốt hơn không?
14. Nêu hai ví dụ data leakage trong fine-tuning hoặc đánh giá.
15. Với nhiệm vụ trích xuất thông tin từ tài liệu chuyên ngành, hãy đề xuất quy trình từ checkpoint nền tới mô hình triển khai.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Pretraining thường học mục tiêu tự giám sát trên corpus rộng; SFT học đầu ra/hành vi mục tiêu từ ví dụ có nhãn hoặc prompt-response.
2. Mô hình tự hồi quy chỉ được dùng prefix trước thời điểm t để dự đoán token tiếp theo, tránh truy cập tương lai.
3. Causal LM chỉ dùng ngữ cảnh bên trái; MLM dự đoán token bị che bằng cả ngữ cảnh hai phía.
4. Tài liệu có độ dài khác nhau và tokenizer tạo số token khác nhau theo ngôn ngữ/nội dung; token count phản ánh lượng input mô hình xử lý trực tiếp hơn.
5. Giảm việc lặp nội dung, memorization và nguy cơ cùng ví dụ xuất hiện ở train/test.
6. Xấp xỉ 300 triệu token.
7. Continued pretraining giúp mô hình thích nghi phân phối/thuật ngữ miền từ văn bản thô; SFT dạy hành vi hoặc định dạng đầu ra cụ thể.
8. Nhiệm vụ đa dạng, domain shift lớn, checkpoint nền yếu, nhãn nhiễu hoặc nhiều trường hợp biên.
9. \(\Delta W=BA\), với A và B có rank r nhỏ; số tham số là r(d_in+d_out), thường nhỏ hơn d_in×d_out.
10. Mô hình nền vẫn cần forward và lưu/tính activation để backprop qua các adapter, dù optimizer state chỉ cần cho tham số trainable.
11. Có thể overfit hoặc validation khác phân phối; kiểm tra learning curve theo epoch và lỗi theo nhóm, tăng dữ liệu/regularization hoặc giảm LR/epoch.
12. Fine-tuning có thể làm suy giảm năng lực đã học; đánh giá nền cho biết mức đánh đổi.
13. Không. PPL đo likelihood theo tokenization/mục tiêu, không trực tiếp đo factuality, usefulness hay instruction following.
14. Cùng bệnh nhân/tài liệu ở train và test; prompt chứa đáp án; near-duplicate giữa split; dùng dữ liệu tương lai để dự đoán quá khứ.
15. Kiểm tra baseline prompt/retrieval, tạo split theo tài liệu/nguồn, tiếp tục pretraining nếu thiếu kiến thức miền, SFT trên ví dụ chuyên gia kiểm tra, chọn LoRA/full tuning, đánh giá extraction metric và lỗi, rà quyền dữ liệu rồi benchmark triển khai.

</details>

**Ghi nhớ:** Pretraining học biểu diễn và quy luật tổng quát từ dữ liệu rộng, thường qua mục tiêu tự giám sát; fine-tuning điều chỉnh checkpoint đã học cho nhiệm vụ, hành vi hoặc miền cụ thể. Fine-tuning thường cần ít token hơn nhưng đòi hỏi ví dụ sát mục tiêu, nhãn đáng tin và độ bao phủ trường hợp thực tế. Hãy chọn giữa continued pretraining, SFT và PEFT theo khoảng cách miền, năng lực nền, ngân sách và kết quả validation; luôn kiểm tra overfitting, forgetting, contamination và quyền sử dụng dữ liệu.
