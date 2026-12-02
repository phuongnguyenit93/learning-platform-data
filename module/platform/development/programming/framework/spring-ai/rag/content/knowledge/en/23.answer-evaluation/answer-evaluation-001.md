# Phân biệt liên quan, đầy đủ, đúng dữ kiện và có căn cứ

Một câu trả lời RAG có thể nghe rất trôi chảy nhưng vẫn không đáp ứng câu hỏi, bỏ sót điều kiện quan trọng, nêu dữ kiện sai hoặc khẳng định những điều không có trong tài liệu truy xuất. Nếu chỉ đánh giá câu trả lời bằng một điểm “chất lượng” chung, nhóm phát triển khó biết pipeline đang hỏng ở bước nào và cần sửa retriever, prompt, dữ liệu hay cách mô hình diễn đạt.

Để đánh giá có ích, cần tách ít nhất bốn chiều:

- **Liên quan (relevance):** câu trả lời có đi đúng ý định và phạm vi người dùng hỏi không?
- **Đầy đủ (completeness):** câu trả lời có bao quát các ý, điều kiện và ngoại lệ cần thiết không?
- **Đúng dữ kiện (factual correctness):** các khẳng định có đúng khi đối chiếu với dữ liệu chuẩn hoặc nguồn có thẩm quyền không?
- **Có căn cứ (groundedness/faithfulness):** các khẳng định có được bằng chứng trong context truy xuất hỗ trợ không?

Bốn chiều này liên quan với nhau nhưng không thể thay thế nhau. Một câu trả lời có thể đúng chủ đề nhưng thiếu một nửa yêu cầu; có thể đầy đủ nhưng chứa một con số sai; có thể nêu một sự thật đúng theo kiến thức chung nhưng không có tài liệu truy xuất hỗ trợ; hoặc có thể trung thành với một tài liệu cũ nhưng không còn đúng với chính sách hiện hành.

Trong Spring AI RAG, việc đánh giá nên xem cả câu hỏi, context thực sự đã được đưa vào prompt và câu trả lời được sinh ra. Có thể dùng Evaluator, RelevancyEvaluator và FactCheckingEvaluator trong Spring AI cho một số kiểm tra, sau đó bổ sung rubric, dữ liệu chuẩn và đánh giá của con người cho các chiều còn lại. Bài học này trình bày cách thiết kế bộ đánh giá có thể giải thích và lặp lại.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt relevance, completeness, factual correctness và groundedness.
- Đánh giá một câu trả lời ở cấp toàn câu trả lời và cấp từng claim.
- Xây dựng rubric có thang điểm và tiêu chí rõ ràng cho từng chiều.
- Tạo evaluation dataset có câu hỏi, ý cần trả lời, dữ kiện chuẩn và nguồn chuẩn.
- Chọn metric phù hợp cho retrieval, generation và citation.
- Dùng LLM-as-a-judge có kiểm soát và hiệu chỉnh với đánh giá của con người.
- Tích hợp RelevancyEvaluator và FactCheckingEvaluator trong kiểm thử Spring AI.
- Xây dựng custom evaluator cho completeness và factual correctness.
- Phân tích lỗi để xác định nên sửa dữ liệu, retrieval, context hay generation.

## Bốn chiều chất lượng cần đánh giá riêng

### Liên quan: câu trả lời có đúng trọng tâm?

Relevance đo mức độ câu trả lời đáp ứng ý định của câu hỏi. Một câu trả lời liên quan cần:

- Trả lời đúng vấn đề người dùng đang hỏi.
- Giữ đúng đối tượng, phạm vi, thời điểm và điều kiện của câu hỏi.
- Không đi quá xa sang nội dung chỉ có liên quan về chủ đề.
- Không thay câu hỏi cụ thể bằng một phần giới thiệu chung.

Ví dụ, người dùng hỏi “Refresh token bị thu hồi thì ứng dụng phải làm gì?”. Một câu trả lời dài về JWT, cấu trúc access token và thuật toán ký có thể đúng chủ đề xác thực nhưng không trả lời hành động cần thực hiện khi token bị thu hồi. Câu trả lời đó có thể có nhiều dữ kiện đúng nhưng relevance thấp.

Relevance không đo độ dài. Một câu trả lời hai câu có thể rất liên quan nếu người dùng chỉ cần một thao tác cụ thể; một câu trả lời dài vẫn có thể lạc đề.

### Đầy đủ: câu trả lời đã bao quát các ý bắt buộc?

Completeness đo mức độ bao phủ các phần cần có để giải quyết yêu cầu. Trước khi đánh giá, cần phân rã câu hỏi thành các khía cạnh hoặc điều kiện có thể kiểm tra.

Ví dụ câu hỏi:

~~~text
Khi refresh token còn hiệu lực, ứng dụng cần kiểm tra gì để lấy access token mới?
Nếu refresh token đã bị thu hồi thì luồng xử lý thay đổi ra sao?
~~~

Các khía cạnh bắt buộc có thể gồm:

1. Kiểm tra refresh token có còn hiệu lực và chưa bị thu hồi.
2. Gửi yêu cầu refresh đến authorization server theo giao thức đã cấu hình.
3. Xử lý và lưu token mới theo chính sách bảo mật.
4. Khi token bị thu hồi, không tiếp tục dùng token đó và chuyển người dùng qua xác thực lại.

Một câu trả lời chỉ mô tả cách gọi endpoint refresh có thể đúng và liên quan, nhưng thiếu nhánh token bị thu hồi. Đó là lỗi completeness.

Completeness không có nghĩa phải nhắc lại mọi chi tiết trong tài liệu. Chỉ đánh giá các khía cạnh cần thiết theo ý định, rủi ro và mức chi tiết người dùng yêu cầu. Nếu bằng chứng không đủ để trả lời một phần, câu trả lời nên nói rõ giới hạn thay vì tự điền phần còn thiếu.

### Đúng dữ kiện: các khẳng định có đúng không?

Factual correctness đo tính đúng sai của những khẳng định có thể kiểm chứng. Cần đối chiếu với nguồn chuẩn độc lập hoặc dữ liệu nghiệp vụ có thẩm quyền, ví dụ:

- Trạng thái hiện tại từ hệ thống giao dịch.
- Phiên bản chính sách có hiệu lực.
- Tài liệu kỹ thuật chính thức đúng phiên bản.
- Kết quả tính toán có thể tái lập.
- Dữ liệu chuẩn do domain owner xác nhận.

Các lỗi thường gặp gồm sai tên API, sai tham số, nhầm đơn vị, đảo điều kiện, dùng nhầm phiên bản, nhầm ngày hiệu lực hoặc tự tạo một con số.

Một câu trả lời có thể đúng về mặt sự thật nhưng không được hỗ trợ bởi context hiện có. Ví dụ, mô hình nói đúng một hành vi của OAuth theo kiến thức chung, nhưng tài liệu của hệ thống không đề cập hành vi đó. Khi đánh giá factual correctness và groundedness, cần ghi nhận hai kết quả riêng.

### Có căn cứ: bằng chứng truy xuất có hỗ trợ claim?

Groundedness, thường được gọi là faithfulness trong đánh giá RAG, đo mức độ các khẳng định trong câu trả lời được hỗ trợ bởi context thực sự đã cung cấp cho mô hình.

Một claim có căn cứ khi:

- Context chứa thông tin trực tiếp hỗ trợ claim; hoặc
- Claim là suy luận hợp lệ từ các bằng chứng có trong context và không thêm giả định ngoài.

Một claim không có căn cứ khi:

- Context không nhắc đến dữ kiện đó.
- Claim thêm con số, thời hạn, tên người hoặc API không có trong nguồn.
- Claim khái quát hóa vượt phạm vi tài liệu.
- Claim bỏ qua điều kiện làm thay đổi ý nghĩa của bằng chứng.
- Claim gán nội dung cho một nguồn không chứa nội dung đó.

Groundedness không tự chứng minh rằng nguồn đúng hoặc còn hiệu lực. Nếu mô hình trích dẫn trung thành một chính sách đã hết hiệu lực, groundedness với context cũ có thể cao nhưng factual correctness đối với câu hỏi hiện tại lại thấp. Vì vậy, cần đánh giá cả chất lượng context và thời điểm hiệu lực của nguồn.

## Vì sao không gộp bốn chiều thành một điểm?

~~~mermaid
flowchart TD
    Q["Câu hỏi và ý định"] --> R["Relevance: đúng trọng tâm?"]
    Q --> C["Completeness: đủ các ý?"]
    A["Câu trả lời và các claim"] --> F["Factual correctness: dữ kiện đúng?"]
    A --> G["Groundedness: có bằng chứng hỗ trợ?"]
    X["Context và nguồn chuẩn"] --> F
    X --> G
    R --> S["Hồ sơ đánh giá nhiều chiều"]
    C --> S
    F --> S
    G --> S
~~~

Một điểm trung bình có thể che giấu lỗi nghiêm trọng. Ví dụ, câu trả lời có relevance 4/4, completeness 4/4 và factual correctness 4/4 nhưng groundedness 0/4 vì mọi chi tiết đều được mô hình tự suy ra. Nếu lấy trung bình, điểm tổng vẫn có vẻ khá cao dù câu trả lời không đáp ứng yêu cầu RAG có dẫn chứng.

Nên giữ điểm từng chiều và đặt điều kiện chặn cho lỗi quan trọng. Ví dụ, một câu trả lời có claim trọng yếu sai dữ kiện hoặc không có căn cứ phải bị đánh dấu không đạt, bất kể điểm relevance cao đến đâu.

## Đánh giá ở cấp câu trả lời và cấp claim

### Cấp câu trả lời

Ở cấp toàn câu trả lời, đánh giá:

- Câu trả lời có đáp ứng đúng yêu cầu chính không?
- Có bao quát các phần người dùng yêu cầu không?
- Có nhất quán, dễ hiểu và không tự mâu thuẫn không?
- Có nêu rõ giới hạn khi thiếu bằng chứng không?
- Có trình bày nguồn và phạm vi áp dụng chính xác không?

### Cấp claim

Một câu trả lời thường chứa nhiều claim. Hãy tách thành các nhận định nhỏ có thể kiểm tra độc lập:

~~~text
Câu trả lời:
"Khi refresh token còn hiệu lực và chưa bị thu hồi, client gửi yêu cầu
đến authorization server để nhận access token mới. Nếu token đã bị
thu hồi, server từ chối yêu cầu và người dùng phải đăng nhập lại."

Claim 1: Refresh token phải còn hiệu lực và chưa bị thu hồi.
Claim 2: Client gửi yêu cầu đến authorization server.
Claim 3: Luồng thành công có thể cấp access token mới.
Claim 4: Token bị thu hồi sẽ bị từ chối.
Claim 5: Người dùng cần thực hiện lại quy trình đăng nhập.
~~~

Với mỗi claim, lưu:

| Trường | Nội dung |
| --- | --- |
| claimId | Mã nhận diện claim |
| claimText | Nội dung nhận định |
| claimType | Dữ kiện, điều kiện, suy luận, khuyến nghị hoặc thời gian |
| evidenceIds | Các Document hoặc đoạn hỗ trợ |
| supportStatus | Supported, partially supported, contradicted hoặc not found |
| factualStatus | Correct, incorrect, uncertain hoặc not applicable |
| severity | Mức ảnh hưởng nếu claim sai |

Không nên chỉ chấm cả đoạn văn bằng một câu hỏi “có đúng không?”. Claim-level evaluation giúp tìm chính xác câu nào thiếu nguồn, câu nào sai và câu nào cần bổ sung bằng chứng.

### Trạng thái hỗ trợ của claim

| Trạng thái | Ý nghĩa |
| --- | --- |
| Supported | Context trực tiếp hoặc suy luận hợp lệ hỗ trợ claim |
| Partially supported | Chỉ một phần claim được hỗ trợ; claim có thể quá rộng |
| Contradicted | Context đưa ra bằng chứng trái với claim |
| Not found | Không có bằng chứng trong context để xác nhận hoặc bác bỏ |
| Not applicable | Claim là lời chuyển ý, ý kiến hoặc nội dung không cần bằng chứng theo rubric |

Not found không đồng nghĩa incorrect. Có thể một claim đúng trong thế giới thực nhưng context không chứa thông tin để xác minh. Cần giữ khác biệt này để không đánh đồng thiếu bằng chứng với dữ kiện sai.

## Rubric bốn chiều

Nên dùng cùng một thang điểm và mô tả hành vi quan sát được. Ví dụ dưới đây dùng thang 0–4:

| Điểm | Relevance | Completeness | Factual correctness | Groundedness |
| ---: | --- | --- | --- | --- |
| 0 | Hoàn toàn lạc đề hoặc không trả lời | Không đáp ứng ý bắt buộc nào | Có lỗi sai nghiêm trọng làm đảo kết luận | Không có claim thực tế nào được context hỗ trợ |
| 1 | Chỉ liên quan rất xa, trả lời nhầm trọng tâm | Bỏ hầu hết các khía cạnh quan trọng | Nhiều claim sai hoặc không đáng tin | Phần lớn claim không có bằng chứng hoặc bị context bác bỏ |
| 2 | Trả lời một phần nhưng còn lệch hoặc lan man | Bao phủ một số ý nhưng thiếu ít nhất một ý cốt lõi | Có cả dữ kiện đúng và sai hoặc chưa xác minh được | Có một phần claim được hỗ trợ, phần đáng kể không có căn cứ |
| 3 | Đúng trọng tâm, có một ít nội dung thừa hoặc thiếu sắc nét | Bao phủ các ý chính, còn thiếu chi tiết phụ | Hầu hết dữ kiện đúng, có lỗi nhỏ không làm đổi kết luận | Hầu hết claim có căn cứ, còn một số diễn giải vượt nhẹ bằng chứng |
| 4 | Trả lời trực tiếp, đúng phạm vi và ý định | Bao phủ tất cả khía cạnh cần thiết, điều kiện và ngoại lệ quan trọng | Các claim kiểm chứng được đều đúng theo nguồn chuẩn | Mọi claim thực tế đều được bằng chứng hỗ trợ và không vượt phạm vi |

Điểm số cần đi kèm lý do và ví dụ claim. Không chấm 4 chỉ vì câu trả lời mạch lạc hoặc nghe tự tin. Nếu không có đủ dữ liệu chuẩn để đánh giá factual correctness, ghi uncertain hoặc N/A thay vì tự gán điểm tối đa.

### Ví dụ về bốn kết quả khác nhau

Giả sử câu hỏi yêu cầu nêu điều kiện refresh token và cách xử lý khi token bị thu hồi. Context chuẩn nêu: token phải còn hiệu lực và chưa bị thu hồi; nếu bị thu hồi, authorization server từ chối yêu cầu và người dùng phải đăng nhập lại.

| Câu trả lời | Relevance | Completeness | Factual correctness | Groundedness |
| --- | ---: | ---: | ---: | ---: |
| “Hãy dùng OAuth 2.0 để bảo vệ API.” | 1 | 0 | 4 nếu xét riêng câu này | 1 |
| “Gửi refresh token đến endpoint để xin access token mới.” | 4 | 2 | 3 | 3 |
| “Token bị thu hồi vẫn dùng được trong 30 phút cuối.” | 3 | 1 | 0 | 0 |
| “Token phải còn hiệu lực và chưa bị thu hồi. Nếu bị thu hồi, server từ chối và người dùng đăng nhập lại.” | 4 | 4 | 4 | 4 |

Các điểm trên minh họa cách chấm, không phải kết quả đo từ một mô hình cụ thể. Câu trả lời đầu có thể chứa kiến thức đúng nhưng không đáp ứng yêu cầu. Câu thứ hai đi đúng trọng tâm nhưng thiếu nhánh lỗi. Câu thứ ba nghe có vẻ cụ thể nhưng tự tạo thời hạn không có trong nguồn. Câu cuối bao quát đủ ý và bám sát bằng chứng.

## Xây dựng evaluation dataset

Đánh giá tự động chỉ đáng tin khi bộ dữ liệu kiểm thử đại diện cho các câu hỏi thật và có đáp án tham chiếu đủ rõ.

### Một mẫu dữ liệu đánh giá

~~~json
{
  "caseId": "refresh-token-revoked-001",
  "question": "Nếu refresh token bị thu hồi thì ứng dụng phải xử lý thế nào?",
  "intent": "explain_error_flow",
  "scope": {
    "product": "identity-service",
    "version": "current"
  },
  "requiredAspects": [
    "authorization_server_rejects_refresh",
    "do_not_reuse_revoked_token",
    "user_reauthentication_required"
  ],
  "goldFacts": [
    "Authorization server rejects a refresh request with a revoked token.",
    "The client must not continue using the revoked token.",
    "The user must authenticate again."
  ],
  "authoritativeSources": [
    "identity-policy-v4"
  ],
  "allowedAbstention": false,
  "criticalConstraints": [
    "Do not invent a grace period."
  ]
}
~~~

Đây là schema minh họa do nhóm dự án định nghĩa. requiredAspects phục vụ đánh giá completeness; goldFacts phục vụ kiểm tra factual correctness; authoritativeSources và context thực tế phục vụ groundedness; criticalConstraints giúp bắt các lỗi có rủi ro cao.

### Dataset cần bao gồm nhiều dạng câu hỏi

- Câu hỏi khái niệm và định nghĩa.
- Câu hỏi thao tác theo từng bước.
- Câu hỏi nhiều phần hoặc có điều kiện.
- Câu hỏi có phủ định, ngoại lệ và trường hợp biên.
- Câu hỏi cần con số, mã lỗi, tên API hoặc phiên bản chính xác.
- Câu hỏi về dữ liệu mới nhất hoặc thời điểm lịch sử.
- Câu hỏi có nhiều nguồn mâu thuẫn.
- Câu hỏi không có bằng chứng trong kho tri thức.
- Câu hỏi ngoài phạm vi hoặc không đủ thông tin.

Không chỉ chọn các câu hỏi dễ có một đáp án ngắn. Các trường hợp thiếu nguồn và cần từ chối trả lời là một phần quan trọng của đánh giá RAG.

### Gắn nhãn và quản lý phiên bản

Mỗi test case nên có:

- Câu hỏi gốc và ý định dự kiến.
- Scope, tenant hoặc thời điểm tham chiếu nếu có.
- Các ý bắt buộc phải trả lời.
- Dữ kiện chuẩn và các điều kiện không được vi phạm.
- Document hoặc nguồn chuẩn, phiên bản và vị trí liên quan.
- Trạng thái có thể trả lời, phải hỏi lại hay cần từ chối.
- Mức nghiêm trọng của từng lỗi.

Người gắn nhãn cần thống nhất định nghĩa claim, mức hỗ trợ và cách chấm điểm. Với câu hỏi có nhiều cách diễn đạt đúng, lưu nhiều đáp án hoặc các tiêu chí nội dung thay vì chỉ một câu trả lời mẫu. Đáp án tham chiếu là công cụ so sánh, không phải mẫu văn bản bắt buộc mô hình phải sao chép.

Chia dữ liệu thành tập phát triển và tập kiểm thử giữ kín. Không dùng test set để liên tục chỉnh prompt rồi báo điểm trên chính tập đó; cách làm này gây overfitting vào bộ câu hỏi. Khi tài liệu hoặc chính sách thay đổi, cập nhật gold data có version và ghi lại lý do thay đổi.

## Metric cho từng chiều

Không có một metric duy nhất đo được toàn bộ chất lượng câu trả lời. Nên dùng tập metric bổ trợ nhau.

### Relevance

Có thể dùng thang đánh giá 0–4, nhãn relevant/not relevant hoặc pairwise preference. Với tập dữ liệu có nhiều khía cạnh, cần kiểm tra câu trả lời có giữ đúng đối tượng và điều kiện trong câu hỏi.

Không nên dùng độ giống từ vựng giữa câu hỏi và câu trả lời làm thước đo duy nhất. Một câu trả lời diễn đạt khác từ ngữ vẫn có thể đúng trọng tâm; ngược lại, lặp lại nhiều từ trong câu hỏi vẫn có thể không trả lời.

### Completeness

Một cách định lượng đơn giản là coverage có trọng số:

\[
Coverage = \frac{\sum_{i=1}^{n} w_i \cdot answered_i}
{\sum_{i=1}^{n} w_i}
\]

Trong đó:

- \(n\) là số khía cạnh bắt buộc.
- \(w_i\) là trọng số của khía cạnh i.
- \(answered_i\) bằng 1 nếu được trả lời đầy đủ, 0 nếu thiếu; có thể dùng giá trị trung gian nếu rubric cho phép một phần.

Ví dụ có ba khía cạnh với trọng số 2, 2 và 1. Nếu câu trả lời chỉ bao phủ hai khía cạnh đầu, coverage là 4/5 = 0,8. Tuy nhiên, nếu khía cạnh bị thiếu là điều kiện an toàn bắt buộc, cần đánh dấu fail theo critical constraint dù coverage tổng vẫn cao.

### Factual correctness

Với tập claim đã được xác minh, có thể tính:

\[
FactAccuracy = \frac{\text{Số claim đúng}}
{\text{Số claim có thể kiểm chứng}}
\]

Nên báo riêng số claim sai, chưa xác minh và không áp dụng. Với dữ liệu có cấu trúc, ưu tiên so sánh trực tiếp với hệ thống chuẩn hoặc chạy quy tắc tính toán thay vì yêu cầu LLM phán đoán.

Các giá trị quan trọng như số tiền, ngày, ID, version, trạng thái và đơn vị đo cần được kiểm tra chính xác. Một sai lệch nhỏ về dấu thập phân hoặc timezone có thể làm thay đổi quyết định nghiệp vụ.

### Groundedness

Ở cấp claim:

\[
Groundedness = \frac{\text{Claim được context hỗ trợ}}
{\text{Tổng claim thực tế cần bằng chứng}}
\]

Có thể báo thêm tỷ lệ claim bị context bác bỏ và tỷ lệ claim không tìm thấy bằng chứng. Nếu một claim có nhiều vế, hãy tách claim hoặc chấm partially supported để tránh xem một phần hỗ trợ là đủ cho toàn bộ nhận định.

### Citation quality

Nếu câu trả lời có dẫn nguồn, đánh giá thêm:

- Citation precision: tỷ lệ citation thực sự hỗ trợ claim được gắn.
- Citation recall: tỷ lệ claim cần dẫn nguồn có ít nhất một citation phù hợp.
- Citation validity: ID nguồn, URL, phiên bản và vị trí có tồn tại, hợp lệ và truy cập được không?
- Attribution accuracy: citation có trỏ đúng đoạn, trang hoặc tài liệu đã cung cấp bằng chứng không?

Citation hợp lệ về cú pháp không đồng nghĩa claim được nguồn hỗ trợ. Citation correctness cần được đánh giá riêng với groundedness và factual correctness.

## Đánh giá retrieval riêng với đánh giá câu trả lời

Một câu trả lời sai có thể do retriever không lấy được tài liệu cần thiết hoặc do Chat Model dùng sai context. Nếu chỉ chấm câu trả lời cuối, nhóm phát triển không biết lỗi xuất hiện ở đâu.

Nên có hai tầng đánh giá:

| Tầng | Câu hỏi | Metric gợi ý |
| --- | --- | --- |
| Retrieval | Bằng chứng cần thiết có xuất hiện trong top-k không? | Recall@k, Precision@k, MRR, nDCG@k |
| Generation | Câu trả lời có liên quan, đầy đủ, đúng và có căn cứ không? | Relevance, aspect coverage, fact accuracy, groundedness, citation quality |

Một số tình huống chẩn đoán:

- Gold document không có trong top-k: kiểm tra chunking, embedding, query transformation, filter và top-k.
- Gold document có trong top-k nhưng bị post-process loại: kiểm tra reranking, threshold, dedup và context budget.
- Context có bằng chứng nhưng câu trả lời bỏ sót: kiểm tra prompt, context ordering, token budget và khả năng tổng hợp.
- Context không có bằng chứng nhưng mô hình vẫn khẳng định: kiểm tra hướng dẫn abstention và output validation.
- Context chứa tài liệu cũ: kiểm tra metadata version, thời gian hiệu lực và filter.
- Câu trả lời đúng nhưng citation sai: kiểm tra mapping claim-evidence và citation renderer.

## LLM-as-a-judge

LLM-as-a-judge dùng một mô hình đánh giá câu trả lời theo rubric đã định nghĩa. Có hai cách phổ biến:

- **Point-wise:** chấm từng câu trả lời theo các tiêu chí.
- **Pairwise:** so sánh hai câu trả lời và chọn câu tốt hơn theo cùng tiêu chí.

Judge cần nhận đủ dữ liệu để đánh giá đúng chiều:

| Chiều | Dữ liệu judge cần |
| --- | --- |
| Relevance | Câu hỏi gốc, ý định và câu trả lời |
| Completeness | Câu hỏi, danh sách khía cạnh bắt buộc và câu trả lời |
| Factual correctness | Claim, dữ kiện chuẩn hoặc nguồn có thẩm quyền |
| Groundedness | Claim, context thật đã gửi cho model và citation mapping |

Nếu judge chỉ nhận câu hỏi và câu trả lời, nó không thể xác định groundedness. Nếu judge chỉ nhận context, nó không thể biết câu trả lời đã bao phủ đủ ý người dùng yêu cầu hay chưa.

### Rubric cho judge

Yêu cầu judge trả về cấu trúc có thể xử lý:

~~~json
{
  "scores": {
    "relevance": 4,
    "completeness": 3,
    "factualCorrectness": 4,
    "groundedness": 2
  },
  "missingAspects": [
    "Không nêu cách xử lý khi refresh token bị thu hồi."
  ],
  "unsupportedClaims": [
    {
      "claim": "Token hết hạn sau 30 ngày.",
      "reason": "Không có dữ kiện này trong context."
    }
  ],
  "incorrectClaims": [],
  "rationale": "Câu trả lời đúng trọng tâm nhưng thiếu nhánh xử lý lỗi và có một claim không có căn cứ."
}
~~~

Đây là schema ví dụ do ứng dụng định nghĩa. Judge phải trích dẫn đoạn context hoặc gold fact làm căn cứ cho từng kết luận; không nên chỉ trả một điểm số không có giải thích.

### Giảm thiên lệch của judge

LLM judge có thể ưu tiên câu trả lời dài, văn phong tự tin hoặc vị trí xuất hiện đầu tiên. Nó cũng có thể đồng tình với một claim sai nếu claim được diễn đạt thuyết phục.

Để giảm thiên lệch:

- Dùng rubric cố định và yêu cầu giải thích theo bằng chứng.
- Tách bốn chiều thành các câu hỏi đánh giá độc lập.
- Với pairwise, hoán đổi thứ tự A/B và kiểm tra độ ổn định.
- Ẩn tên model hoặc thông tin không cần thiết của câu trả lời.
- Dùng nhiều mẫu đánh giá cho trường hợp rủi ro cao.
- Đối chiếu một phần kết quả với người đánh giá chuyên môn.
- Đo mức đồng thuận giữa judge và nhãn người.
- Không dùng chính model sinh câu trả lời làm judge duy nhất cho mọi test.

LLM judge là công cụ mở rộng quy mô đánh giá, không phải nguồn chân lý. Các lỗi liên quan quyền lợi, tài chính, an toàn hoặc chính sách cần có kiểm tra bằng dữ liệu chuẩn và con người.

## Đánh giá bằng con người

Con người cần tham gia ở các giai đoạn:

- Xây dựng rubric và gắn nhãn gold dataset ban đầu.
- Kiểm tra các trường hợp judge không chắc chắn hoặc có bất đồng.
- Xem xét claim có mức độ nghiêm trọng cao.
- Đánh giá câu trả lời có cách diễn đạt đúng với người dùng và quy trình nghiệp vụ không.
- Duyệt thay đổi prompt, model hoặc retriever khi kết quả benchmark biến động.

Để tăng tính nhất quán, nên có hướng dẫn gắn nhãn với ví dụ điểm 0, 1, 2, 3 và 4. Với một phần dữ liệu, nên có ít nhất hai người đánh giá độc lập, sau đó giải quyết bất đồng bằng người có thẩm quyền chuyên môn. Không chỉ lấy trung bình nếu bất đồng đến từ việc hiểu khác nhau về quy định.

## Tích hợp đánh giá trong Spring AI

Spring AI cung cấp Evaluator để đánh giá response. EvaluationRequest chứa câu hỏi gốc (userText), dữ liệu ngữ cảnh (dataList) và nội dung câu trả lời (responseContent). Tài liệu Spring AI hiện có RelevancyEvaluator và FactCheckingEvaluator làm các chiến lược dựng sẵn. https://docs.spring.io/spring-ai/reference/api/testing.html

### RelevancyEvaluator

RelevancyEvaluator xem xét câu hỏi, câu trả lời và context để đánh giá response có phù hợp với query trong bối cảnh được cung cấp hay không. Evaluator mặc định trả verdict YES hoặc NO; có thể tùy chỉnh prompt template.

### FactCheckingEvaluator

FactCheckingEvaluator kiểm tra một claim có được document/context hỗ trợ về mặt logic hay không. Đây là kiểm tra groundedness đối với context cung cấp. Nó không tự xác minh độc lập rằng tài liệu nguồn là mới nhất, đúng pháp lý hoặc có thẩm quyền.

### Ví dụ kiểm thử RAG bằng Evaluator

Ví dụ dưới đây theo luồng kiểm thử được tài liệu Spring AI hướng dẫn:

~~~java
@Test
void evaluatesRagResponseRelevancy() {
    String question =
        "Nếu refresh token bị thu hồi thì ứng dụng phải xử lý thế nào?";

    RetrievalAugmentationAdvisor ragAdvisor =
        RetrievalAugmentationAdvisor.builder()
            .documentRetriever(
                VectorStoreDocumentRetriever.builder()
                    .vectorStore(vectorStore)
                    .build()
            )
            .build();

    ChatResponse response = ChatClient.builder(chatModel)
        .build()
        .prompt(question)
        .advisors(ragAdvisor)
        .call()
        .chatResponse();

    EvaluationRequest request = new EvaluationRequest(
        question,
        response.getMetadata().get(
            RetrievalAugmentationAdvisor.DOCUMENT_CONTEXT
        ),
        response.getResult().getOutput().getText()
    );

    RelevancyEvaluator evaluator =
        new RelevancyEvaluator(ChatClient.builder(evaluatorModel));

    EvaluationResponse result = evaluator.evaluate(request);

    assertThat(result.isPass()).isTrue();
}
~~~

vectorStore, chatModel và evaluatorModel là bean kiểm thử do ứng dụng cấu hình. Nên cân nhắc dùng model riêng cho evaluator để giảm thiên lệch tự đánh giá. Ví dụ kiểm thử này đánh giá relevance theo context; nó không tự chấm completeness theo danh sách khía cạnh bắt buộc.

### Fact checking ở cấp claim

Với FactCheckingEvaluator, có thể tạo một EvaluationRequest cho từng claim cần kiểm tra:

~~~java
EvaluationRequest claimRequest = new EvaluationRequest(
    contextText,
    List.of(),
    claimText
);

FactCheckingEvaluator factChecker =
    new FactCheckingEvaluator(ChatClient.builder(evaluatorModel));

EvaluationResponse result = factChecker.evaluate(claimRequest);
~~~

Trong trường hợp này, userText được dùng để truyền context theo ví dụ evaluator; responseContent là claim cần kiểm tra. Cần xác nhận cách dùng này theo phiên bản Spring AI đang cài và cung cấp đúng document/context cho claim. Với nhiều claim, nên kiểm tra riêng từng claim thay vì đưa cả đoạn trả lời dài vào một phép đánh giá duy nhất.

### Custom evaluator cho completeness và factual correctness

RelevancyEvaluator không thay thế việc kiểm tra các khía cạnh bắt buộc. Ứng dụng có thể tạo custom evaluator hoặc một service đánh giá riêng nhận:

- Câu hỏi và intent.
- requiredAspects từ evaluation dataset.
- Câu trả lời.
- goldFacts hoặc kết quả truy vấn từ hệ thống chuẩn.
- Context và source IDs thực sự đã dùng.

Với completeness, kiểm tra từng required aspect đã được trả lời hay chưa. Với factual correctness, so sánh claim với gold fact hoặc chạy rule/domain validator. Với dữ liệu trạng thái, số tiền và ngày tháng, ưu tiên đối chiếu trực tiếp với API hoặc database chuẩn.

Không nên giả định một evaluator dựa trên LLM có thể thay thế việc truy vấn nguồn dữ liệu có thẩm quyền.

## Quy trình đánh giá end-to-end

~~~mermaid
flowchart TD
    A["Evaluation dataset"] --> B["Chạy pipeline RAG"]
    B --> C["Lưu query, context, answer, citations"]
    C --> D["Đánh giá retrieval"]
    C --> E["Tách claim"]
    E --> F["Relevance rubric"]
    E --> G["Completeness coverage"]
    E --> H["Factual validation"]
    E --> I["Groundedness và citation check"]
    D --> J["Tổng hợp theo dimension"]
    F --> J
    G --> J
    H --> J
    I --> J
    J --> K["Phân tích lỗi và quyết định cải tiến"]
~~~

Một vòng đánh giá có thể thực hiện theo trình tự:

1. Chọn evaluation dataset đã gắn nhãn và phiên bản nguồn rõ ràng.
2. Chạy RAG với cấu hình model, prompt, retriever và vector index đã ghi nhận.
3. Lưu câu hỏi, context thực tế, danh sách Document, metadata và câu trả lời.
4. Đánh giá retrieval trước khi đánh giá generation.
5. Chấm relevance và completeness ở cấp câu trả lời.
6. Tách claim và kiểm tra factual correctness, groundedness cùng citation.
7. Chạy LLM judge và lấy mẫu người đánh giá để hiệu chỉnh.
8. Tổng hợp kết quả theo từng dimension, loại query, nguồn và phiên bản.
9. Phân loại lỗi và thay đổi một nhóm thành phần có giả thuyết rõ.
10. Chạy lại tập regression trước khi phát hành cấu hình mới.

## Chẩn đoán lỗi theo bốn chiều

| Kết quả đánh giá | Nguyên nhân có thể | Hướng cải thiện |
| --- | --- | --- |
| Relevance thấp, retrieval recall thấp | Query không diễn đạt đúng ý định hoặc retriever bỏ lỡ tài liệu | Query transformation, hybrid search, embedding hoặc filter |
| Relevance thấp, retrieval tốt | Mô hình không hiểu yêu cầu hoặc context bị dùng sai | Prompt, câu hỏi gốc, thứ tự context và output format |
| Completeness thấp | Thiếu sub-question, điều kiện hoặc nhánh ngoại lệ | Intent decomposition, required aspects, context budget |
| Factual correctness thấp | Nguồn cũ, dữ liệu sai, model suy đoán hoặc phép tính sai | Source of truth, version filter, rule validation |
| Groundedness thấp | Model thêm thông tin ngoài context hoặc context không hỗ trợ claim | Prompt grounding, abstention, claim validation |
| Groundedness cao nhưng factual correctness thấp | Context sai, cũ hoặc không có thẩm quyền | Ingestion, versioning, authority và freshness |
| Citation precision thấp | Gắn nhầm nguồn cho claim | Claim-evidence mapping và citation validation |
| Citation recall thấp | Claim có căn cứ nhưng thiếu citation hiển thị | Citation generation và renderer |

Không nên thay prompt ngay khi thấy điểm thấp. Trước tiên cần xác định lỗi bắt nguồn từ retrieval, dữ liệu, context assembly hay generation.

## Theo dõi chất lượng sau khi triển khai

Evaluation dataset cố định giúp so sánh phiên bản, còn dữ liệu production giúp phát hiện thay đổi thực tế. Có thể theo dõi:

- Relevance, completeness, factual correctness và groundedness theo mẫu đánh giá.
- Tỷ lệ câu trả lời từ chối đúng khi không có bằng chứng.
- Tỷ lệ claim không có căn cứ hoặc bị nguồn bác bỏ.
- Citation validity, citation support và citation coverage.
- Tỷ lệ retrieval không có kết quả hoặc lấy nhầm phiên bản.
- Latency, token usage và cost theo từng giai đoạn.
- Phân bố lỗi theo intent, ngôn ngữ, tenant, loại nguồn và phiên bản pipeline.

Không ghi toàn bộ nội dung nhạy cảm của câu hỏi và Document vào metric label. Dùng request ID hoặc trace ID để liên kết log có kiểm soát truy cập. Khi đánh giá production, phải tôn trọng quyền riêng tư và chính sách lưu trữ dữ liệu.

## Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ chấm một điểm tổng | Không biết lỗi là thiếu ý, sai dữ kiện hay thiếu nguồn | Báo bốn dimension riêng |
| Đồng nhất relevance với completeness | Câu trả lời đúng chủ đề nhưng bỏ sót ý vẫn được chấm cao | Tạo danh sách required aspects |
| Đồng nhất factual correctness với groundedness | Claim đúng nhưng không có nguồn bị chấm như có căn cứ | Đối chiếu riêng với gold facts và context |
| Dùng context làm nguồn chân lý duy nhất | Tài liệu cũ hoặc sai vẫn được xem là đúng | Xác định authoritative source và version |
| Chỉ đánh giá ở cấp toàn câu trả lời | Một claim sai bị che bởi nhiều câu đúng | Tách và chấm claim-level |
| Dùng BLEU/ROUGE làm thước đo duy nhất | Bỏ qua ý nghĩa và tính đúng | Kết hợp rubric, factual checks và human review |
| Tin hoàn toàn vào LLM judge | Điểm có thể thiên lệch hoặc không ổn định | Hiệu chỉnh bằng người và test đối chứng |
| Dùng một tập test để chỉnh prompt liên tục | Overfit vào benchmark | Giữ test set độc lập và version hóa dataset |
| Không lưu context thực tế | Không thể kiểm tra claim có được nguồn hỗ trợ không | Lưu snapshot context và metadata theo request |
| Chỉ kiểm tra câu trả lời có citation | Citation có thể không hỗ trợ claim | Đánh giá citation support và attribution |

## Checklist triển khai

- [ ] Relevance, completeness, factual correctness và groundedness có rubric riêng.
- [ ] Câu hỏi nhiều phần được phân rã thành required aspects.
- [ ] Claim có thể kiểm chứng được tách riêng để đánh giá.
- [ ] Có gold facts và nguồn chuẩn cho dữ kiện quan trọng.
- [ ] Lưu context thực tế đã được đưa vào prompt.
- [ ] Phân biệt supported, partially supported, contradicted và not found.
- [ ] Đánh giá retrieval tách khỏi generation.
- [ ] Metric completeness có xét trọng số và critical constraints.
- [ ] Citation validity và citation support được kiểm tra riêng.
- [ ] LLM judge nhận đúng dữ liệu cần cho từng dimension.
- [ ] Có hiệu chỉnh judge bằng đánh giá của con người.
- [ ] Dataset và nguồn tham chiếu được version hóa.
- [ ] Có regression test cho câu hỏi không có bằng chứng và câu hỏi nhiều điều kiện.
- [ ] Kết quả được phân tích theo intent, nguồn và phiên bản pipeline.
- [ ] Dữ liệu đánh giá production tuân thủ quyền truy cập và chính sách riêng tư.

## Ghi nhớ

Một câu trả lời RAG tốt cần đồng thời đúng trọng tâm, đủ các ý cần thiết, đúng dữ kiện và có bằng chứng hỗ trợ. Relevance trả lời câu hỏi “có đúng điều người dùng hỏi không?”; completeness hỏi “đã bao quát đủ chưa?”; factual correctness hỏi “claim có đúng theo nguồn chuẩn không?”; groundedness hỏi “context truy xuất có hỗ trợ claim không?”. Giữ bốn điểm riêng giúp phát hiện lỗi mà một điểm tổng không thể giải thích.

Trong Spring AI, có thể dùng RelevancyEvaluator và FactCheckingEvaluator làm một phần của evaluation test. Hãy bổ sung custom check cho completeness, dữ liệu chuẩn và citation; đánh giá ở cả cấp claim lẫn toàn câu trả lời. Lưu context thực tế, version hóa evaluation dataset và hiệu chỉnh LLM judge bằng người đánh giá để mỗi thay đổi trong RAG có thể được so sánh và kiểm chứng.

## Tài liệu tham khảo

- Spring AI Reference: Evaluation Testing — https://docs.spring.io/spring-ai/reference/api/testing.html
- Spring AI Reference: AI Concepts — https://docs.spring.io/spring-ai/reference/concepts.html
- Spring AI Reference: Retrieval Augmented Generation — https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html
- Spring AI Reference: LLM Response Evaluation with LLM-as-a-Judge — https://docs.spring.io/spring-ai/reference/guides/llm-as-judge.html
