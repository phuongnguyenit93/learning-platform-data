# Xác minh thông tin ưu tiên và diện tuyển thẳng

> **Trọng tâm bài học:** Xác minh một yêu cầu ưu tiên hoặc tuyển thẳng theo đúng người, minh chứng, phạm vi xét tuyển và phiên bản chính sách của cơ sở đào tạo. **Nguyên tắc cốt lõi:** Tách việc công nhận điều kiện khỏi áp dụng quyền lợi và phân bổ chỉ tiêu; một kết luận xác minh đủ điều kiện không tự trở thành quyết định trúng tuyển.

## Mục tiêu học tập

- Phân biệt thông tin tự khai, kết luận xác minh, quyền lợi áp dụng và kết quả tuyển sinh trong một hồ sơ cụ thể.
- Xác lập phạm vi xác minh bằng cơ sở đào tạo, kỳ/đợt tuyển sinh, phương thức, chương trình và phiên bản chính sách.
- Lập bảng đối chiếu danh tính, nguồn, thời điểm và phạm vi minh chứng để tách chưa đủ căn cứ khỏi không đáp ứng điều kiện.
- Kiểm chứng phép kết hợp ưu tiên và phân bổ một suất cuối bằng quy tắc đã cho, không tự thêm quyền chuyển phương thức hoặc danh sách chờ.
- Thiết kế dấu vết đánh giá lại sau khóa và bàn giao sang nhập học mà không suy ra miễn học phần hay công nhận tín chỉ.

## 1. Phạm vi nghiệp vụ

Trong tuyển sinh, thông tin thí sinh tự khai chưa phải là quyền lợi đã được công nhận. Một hồ sơ có thể đính kèm đủ giấy tờ nhưng vẫn không đáp ứng điều kiện của cơ sở đào tạo, kỳ tuyển sinh, phương thức xét tuyển hoặc ngành đã chọn. Ngược lại, hồ sơ thiếu một minh chứng có thể chỉ cần bổ sung, chưa đủ căn cứ kết luận thí sinh không thuộc diện ưu tiên.

Bài học tập trung vào cách phân tích nghiệp vụ để:

- Xác định thí sinh đang yêu cầu công nhận quyền lợi gì và cho phạm vi xét tuyển nào.
- Đối chiếu người, sự kiện, thời điểm và minh chứng với đúng phiên bản chính sách.
- Tách kết luận xác minh khỏi tính điểm, phân bổ chỉ tiêu và quyết định trúng tuyển.
- Xử lý bổ sung hồ sơ, mâu thuẫn dữ liệu, rà soát lại và khiếu nại mà không mất dấu quyết định cũ.
- Chuyển kết quả đã xác nhận sang nhập học đúng chương trình và khóa, không tự suy ra miễn học phần hay công nhận tín chỉ.

Kiến thức nền về thu thập yêu cầu, use case hay viết acceptance criteria thuộc module BUSINESS_ANALYSIS. Ở đây, trọng tâm là ý nghĩa và ranh giới nghiệp vụ của hồ sơ ưu tiên, tuyển thẳng trong quản lý đào tạo.

> Các chính sách, mã trường, điểm, ngày và hồ sơ trong bài là dữ liệu giả lập để học phân tích. Chúng không mô tả quy định đang có hiệu lực của một trường hay quy định chung tại Việt Nam. Khi triển khai thực tế, phải dùng văn bản có thẩm quyền của đúng cơ sở đào tạo và kỳ tuyển sinh.

## 2. Bốn khái niệm không được nhập làm một

| Khái niệm | Câu hỏi nghiệp vụ | Ví dụ kết quả |
|---|---|---|
| Thông tin tự khai | Thí sinh cho rằng mình thuộc diện nào? | Yêu cầu công nhận ưu tiên U1 |
| Kết quả xác minh | Minh chứng và điều kiện có chứng minh được yêu cầu trong phạm vi xét tuyển không? | U1 được xác nhận cho hồ sơ A, phương thức P1 |
| Quyền lợi được áp dụng | Với kết quả xác minh đó, chính sách cho phép tính toán hay xử lý thế nào? | Cộng mức ưu tiên theo hàm của P1 hoặc chuyển sang luồng tuyển thẳng |
| Kết quả tuyển sinh | Sau khi xét đầy đủ điều kiện và phân bổ chỉ tiêu, thí sinh nhận kết quả gì? | Trúng tuyển, chờ xét, không trúng tuyển |

Hai ranh giới quan trọng:

1. **Ưu tiên không đồng nghĩa với tuyển thẳng.** Ưu tiên có thể tác động đến điểm, thứ tự xét hoặc một cách xử lý khác do chính sách quy định. Không mặc định mọi diện ưu tiên đều là điểm cộng.
2. **Đủ điều kiện xem xét tuyển thẳng không đồng nghĩa với đã trúng tuyển.** Có thể còn điều kiện tốt nghiệp, phạm vi ngành phù hợp, chỉ tiêu, thứ tự xử lý, xác nhận nhập học hoặc bước phê duyệt được quy định riêng.

Một thí sinh có thể đồng thời khai nhiều quyền lợi. Hệ thống vẫn phải lưu từng yêu cầu độc lập trước khi áp dụng quy tắc kết hợp. Không chọn quyền lợi “có lợi nhất” bằng suy đoán của người thiết kế.

### 2.1. Xác minh không được thay thế quyết định tuyển sinh

Ví dụ, kết luận “giải thưởng đúng người, đúng loại, đúng năm và thuộc phạm vi được xét” chỉ chứng minh một tập điều kiện. Nó không tự trả lời:

- Thí sinh đã đáp ứng điều kiện tốt nghiệp chưa?
- Ngành đăng ký có nằm trong danh sách ngành được chấp nhận cho loại giải đó không?
- Tuyển thẳng có giới hạn chỉ tiêu riêng không?
- Có yêu cầu đăng ký nguyện vọng hoặc xác nhận trong thời hạn không?
- Cơ quan hoặc hội đồng nào có thẩm quyền ra quyết định cuối cùng?

Vì vậy, dữ liệu nên thể hiện được ít nhất ba trục riêng: **tình trạng minh chứng**, **kết luận điều kiện**, **trạng thái xét tuyển**.

## 3. Xác định đúng đơn vị được xác minh

### 3.1. Không gắn một cờ vĩnh viễn vào thí sinh

Một thiết kế như sau làm mất ngữ cảnh:

```text
ThiSinh.duocUuTien = true
ThiSinh.duocTuyenThang = true
```

Hai giá trị này không cho biết quyền lợi áp dụng năm nào, cho trường nào, phương thức nào, ngành nào và dựa trên văn bản nào. Chúng cũng không phân biệt xác nhận tại một thời điểm với kết luận mới sau khi rà soát.

Đơn vị nghiệp vụ hợp lý hơn là:

```text
Yêu cầu công nhận quyền lợi
  → người nộp và hồ sơ tuyển sinh
  → kỳ tuyển sinh, đợt xét, phương thức
  → ngành/chương trình đích nếu điều kiện phụ thuộc lựa chọn đó
  → loại quyền lợi và dữ kiện tự khai
  → minh chứng và nguồn xác thực
  → kết luận theo một phiên bản chính sách
```

Một minh chứng có thể hỗ trợ nhiều yêu cầu, nhưng không được sao chép nguyên kết luận từ yêu cầu trước sang yêu cầu sau. Mỗi kết luận phải kiểm tra phạm vi mới.

### 3.2. Các khóa tham chiếu cần làm rõ

| Đối tượng | Ý nghĩa cần giữ |
|---|---|
| Thí sinh | Một cá nhân được đối chiếu danh tính; không đồng nhất chỉ bằng họ tên |
| Hồ sơ tuyển sinh | Hồ sơ của cá nhân cho một kỳ tuyển sinh tại cơ sở đào tạo |
| Lựa chọn xét tuyển | Phương thức, ngành/chương trình, cơ sở hoặc hình thức đào tạo liên quan |
| Yêu cầu ưu tiên | Một quyền lợi được khai và cần xác minh |
| Yêu cầu tuyển thẳng | Yêu cầu được xem xét theo một căn cứ tuyển thẳng cụ thể |
| Minh chứng | Tài liệu hoặc dữ liệu từ nguồn được chấp nhận, có phiên bản và dấu vết |
| Kết luận xác minh | Kết quả đánh giá yêu cầu theo chính sách, thời điểm và phạm vi đã xác định |
| Quyết định tuyển sinh | Quyết định từ luồng xét tuyển, tham chiếu kết luận đã sử dụng |

Không dùng số điện thoại hoặc email làm bằng chứng duy nhất để hợp nhất hai thí sinh. Những thông tin đó có thể thay đổi hoặc được dùng chung. Trường hợp trùng hoặc sai định danh cần quy trình đối chiếu riêng, không tự bỏ qua một hồ sơ vì “giống tên”.

## 4. Gắn từng điều kiện với cơ sở đào tạo và phiên bản chính sách

### 4.1. Hồ sơ chính sách tối thiểu

Một bộ điều kiện có thể biểu diễn bằng:

```text
policy_id
institution_id
version
admission_cycle_id
applicable_rounds
admission_method_ids
eligible_program_ids hoặc quy tắc ánh xạ ngành
effective_from / effective_to
eligibility_reference_dates
evidence_deadline
correction_deadline
source_document_reference
approval_authority
supersedes_version
transition_rule
```

Các mốc thời gian có ý nghĩa khác nhau:

- **Thời điểm đáp ứng điều kiện:** ngày được dùng để xác định thí sinh có thuộc diện hay không.
- **Thời điểm sự kiện được chứng minh:** ví dụ ngày đạt giải hoặc giai đoạn cư trú.
- **Ngày cấp minh chứng:** ngày cơ quan có thẩm quyền phát hành tài liệu.
- **Hạn nộp/bổ sung minh chứng:** hạn tiếp nhận bằng chứng của hồ sơ.
- **Ngày cán bộ xác minh:** ngày thực hiện nghiệp vụ.
- **Ngày chính sách được công bố và thời gian hiệu lực:** dùng để xác định văn bản nào áp dụng.

Ngày cấp giấy tờ không tự thay thế thời điểm đáp ứng điều kiện. Một giấy xác nhận được cấp sau có thể chứng minh sự kiện trước đó nếu chính sách chấp nhận, nhưng không vì thế mà tự động được tiếp nhận sau hạn.

### 4.2. Phiên bản mới không tự ghi đè kết luận cũ

Giả sử phiên bản V1 dùng một nhóm ngành được xét tuyển thẳng. V2 bổ sung ngành mới sau khi một đợt xét đã khóa dữ liệu. Không được tự cho tất cả hồ sơ cũ chạy theo V2.

Cần làm rõ:

1. V2 áp dụng từ đợt nào và cho đối tượng nào?
2. Hồ sơ đang xử lý có chuyển sang V2 không?
3. Kết quả đã công bố có được xét lại không?
4. Ai phê duyệt việc chạy lại và thí sinh được thông báo thế nào?
5. Hệ thống giữ cả kết quả cũ và mới bằng cách nào?

Một kết luận cần lưu dấu phiên bản chính sách, phiên bản hồ sơ và tập minh chứng đã sử dụng. Nhờ đó có thể giải thích vì sao hai hồ sơ tương tự nhưng nộp ở hai đợt khác nhau lại có kết quả khác nhau.

### 4.3. Đọc điều kiện thành câu hỏi có thể quyết định

Với mỗi diện, cần chỉ rõ:

- Điều kiện về chủ thể: người nào, thuộc nhóm nào, có yêu cầu định danh gì?
- Điều kiện về thành tích hoặc tình trạng: loại sự kiện, mức, đơn vị tổ chức hoặc nguồn chứng minh nào được chấp nhận?
- Điều kiện thời gian: sự kiện được tính trong khoảng nào, xác định tại mốc nào?
- Điều kiện phạm vi: trường, phương thức, ngành, chương trình, hình thức đào tạo nào?
- Điều kiện hoàn tất: điều kiện nào phải có ngay, điều kiện nào có thể xác nhận sau theo quy định?
- Quy tắc kết hợp: các diện được cộng dồn, loại trừ, lấy một mức, hay cần lựa chọn?
- Quy tắc ngoại lệ: ai được xử lý, dựa trên thẩm quyền nào và có cần văn bản riêng không?

Không chuyển câu mơ hồ như “thành tích phù hợp ngành” thành thao tác tùy ý của cán bộ. Cần danh mục ánh xạ hoặc quy trình đánh giá được phê duyệt, kèm lý do khi kết luận.

## 5. Phân tích minh chứng theo chuỗi đối chiếu

### 5.1. “Có tệp đính kèm” chỉ là bước tiếp nhận

Một chuỗi đối chiếu đầy đủ gồm:

1. **Đọc được:** đúng loại tài liệu, đủ trang, không mất thông tin cần thiết.
2. **Đúng người:** các trường định danh phù hợp với thí sinh hoặc có tài liệu giải thích thay đổi.
3. **Đúng sự kiện:** tài liệu chứng minh đúng dữ kiện được khai, không chỉ có tiêu đề gần giống.
4. **Đúng nguồn:** cơ quan hoặc hệ thống phát hành thuộc nguồn được chính sách chấp nhận.
5. **Đúng thời gian:** sự kiện và thời hạn đáp ứng điều kiện phù hợp.
6. **Đúng phạm vi quyền lợi:** tài liệu hỗ trợ diện đang yêu cầu trong phương thức và ngành đã chọn.
7. **Đúng mức tin cậy để kết luận:** đáp ứng cách xác thực mà cơ sở đào tạo quy định.

OCR hoặc dữ liệu tự trích từ ảnh chỉ là dữ liệu hỗ trợ. Tên, số hiệu hay ngày trích sai không được âm thầm trở thành sự thật của hồ sơ.

### 5.2. Phân biệt ba loại tình huống

| Tình huống | Ý nghĩa | Cách xử lý thích hợp |
|---|---|---|
| Chưa đủ căn cứ | Thiếu trang, thiếu trường dữ liệu hoặc chưa nhận được xác thực | Yêu cầu bổ sung hoặc chờ xác thực, có hạn và lý do |
| Có căn cứ không đáp ứng | Dữ kiện đã xác thực nhưng ngoài thời gian hoặc phạm vi chính sách | Kết luận không đủ điều kiện cho yêu cầu cụ thể |
| Có dấu hiệu bất thường | Dữ liệu mâu thuẫn, số hiệu không khớp hoặc có dấu hiệu sửa đổi | Chuyển rà soát theo quy trình, chưa kết luận gian lận chỉ từ nghi ngờ |

Lỗi tra cứu hoặc dịch vụ nguồn tạm ngừng không tương đương với “không có quyền lợi”. Trạng thái phụ thuộc xác thực phải thể hiện rõ việc gì đang chờ, người chịu trách nhiệm và cách xử lý trước hạn xét tuyển.

### 5.3. Lưu nguồn và phiên bản minh chứng

Một bản ghi minh chứng nên giữ:

- Mã minh chứng, loại, người cung cấp và thời điểm tiếp nhận.
- Tài liệu gốc hoặc tham chiếu được bảo vệ; dấu kiểm tra toàn vẹn nếu có.
- Số hiệu, đơn vị cấp, ngày cấp, sự kiện và các trường cần đối chiếu.
- Các yêu cầu quyền lợi đang sử dụng minh chứng đó.
- Kết quả đối chiếu nguồn, ngày kiểm tra, người hoặc hệ thống kiểm tra.
- Phiên bản trước và lý do thay thế khi thí sinh bổ sung.
- Phạm vi truy cập, thời hạn lưu và cách xử lý theo chính sách bảo vệ dữ liệu của cơ sở đào tạo.

Không sửa trực tiếp tệp cũ để biến thành tài liệu mới. Giữ lịch sử cho phép trả lời “tại thời điểm ra quyết định, hội đồng đã thấy tài liệu nào?”.

### 5.4. Xác thực bên ngoài cần là một bước được cho phép

Nếu phải đối chiếu với đơn vị cấp tài liệu, cần xác định kênh, người được phép thực hiện, thông tin tối thiểu được gửi và cách ghi nhận phản hồi. Không mặc định cán bộ có thể gửi toàn bộ hồ sơ cá nhân cho mọi bên có liên quan.

Một email hoặc cuộc gọi chưa xác minh nguồn không đủ để tự thay thế kết luận có thẩm quyền. Khi nguồn trả lời mâu thuẫn, hồ sơ đi vào luồng rà soát chứ không tự chọn phản hồi mới nhất.

## 6. Luồng xử lý từ tự khai đến khóa kết quả

```mermaid
flowchart TD
    A[Thí sinh khai quyền lợi] --> B[Tiếp nhận và kiểm tra tối thiểu]
    B --> C{Đủ dữ liệu để xác minh?}
    C -- Chưa --> D[Yêu cầu bổ sung có hạn]
    D --> B
    C -- Đủ --> E[Đối chiếu danh tính và nguồn]
    E --> F{Có mâu thuẫn cần rà soát?}
    F -- Có --> G[Rà soát theo thẩm quyền]
    G --> H[Đánh giá điều kiện theo phiên bản chính sách]
    F -- Không --> H
    H --> I[Ghi kết luận và lý do]
    I --> J[Phê duyệt nếu chính sách yêu cầu]
    J --> K[Chuyển kết quả hợp lệ cho xét tuyển]
    K --> L[Khóa tập dữ liệu đã sử dụng]
    L --> M{Có yêu cầu xem xét lại được tiếp nhận?}
    M -- Có --> N[Tạo lần rà soát mới, giữ lịch sử]
    N --> H
```

Sơ đồ mô tả luồng nghiệp vụ, không hàm ý mọi hồ sơ phải được hai người phê duyệt. Cơ sở đào tạo quyết định trường hợp nào được tự động xác nhận, trường hợp nào cần người kiểm tra hoặc hội đồng.

### 6.1. Trạng thái phải tách đúng cấp

**Minh chứng** có thể ở các trạng thái: đã nhận, cần bổ sung, chờ xác thực, đã đối chiếu, không được chấp nhận, đã được thay thế.

**Yêu cầu quyền lợi** có thể ở các trạng thái: nháp, đã nộp, đang xác minh, cần bổ sung, chờ rà soát, đã kết luận, đã rút.

**Kết luận** có thể là: đủ điều kiện, không đủ điều kiện hoặc chưa đủ căn cứ. Trạng thái kết luận còn cần phân biệt bản đang dự thảo, đã phê duyệt và đã bị thay thế bởi lần đánh giá sau.

**Kết quả xét tuyển** là luồng riêng. “Không đủ điều kiện tuyển thẳng” không tự chuyển toàn bộ hồ sơ thành “không trúng tuyển”. Thí sinh có thể còn lựa chọn khác nếu chính sách và đăng ký của họ cho phép.

### 6.2. Quyền thao tác theo trách nhiệm thực tế

| Vai trò | Trách nhiệm trong luồng |
|---|---|
| Thí sinh | Khai, gửi minh chứng, bổ sung, theo dõi kết luận và đề nghị xem xét lại |
| Bộ phận tiếp nhận | Kiểm tra mức đầy đủ, phân luồng, hướng dẫn bổ sung trong phạm vi được giao |
| Người xác minh | Đối chiếu danh tính, nguồn và điều kiện, lập kết luận có lý do |
| Người/hội đồng có thẩm quyền | Phê duyệt kết luận hoặc ngoại lệ khi chính sách yêu cầu |
| Bộ phận xét tuyển | Sử dụng tập kết luận đã được chấp nhận cho đợt xét |
| Bộ phận nhập học | Đối chiếu điều kiện còn phải hoàn tất và tiếp nhận kết quả tuyển sinh |

Cần tránh người tiếp nhận tự sửa nội dung thí sinh khai mà không để lại dấu vết. Nếu cán bộ được phép hiệu chỉnh hộ, phải lưu nội dung trước/sau, căn cứ, người thực hiện và cách thông báo.

### 6.3. Điều kiện có thể hoàn tất sau

Một chính sách có thể cho phép đánh giá sớm khi một điều kiện chưa đến thời điểm kiểm chứng, chẳng hạn việc hoàn tất tốt nghiệp. Khi đó phải biểu diễn:

```text
Căn cứ thành tích: đã được xác nhận
Điều kiện tốt nghiệp: đang chờ hoàn tất theo chính sách
Quyền đưa vào xét tuyển: theo quy tắc của đợt xét
Quyền ra quyết định/nhập học cuối cùng: chưa được suy ra
Hạn kiểm chứng lại: mốc được chính sách quy định
```

Không dùng “đủ điều kiện có điều kiện” nếu thông báo không chỉ ra điều kiện gì còn thiếu và hậu quả khi không hoàn tất. Tên trạng thái phải giúp cán bộ và thí sinh hiểu cùng một ý.

## 7. Quy tắc kết hợp ưu tiên và xử lý tuyển thẳng

### 7.1. Không mặc định cộng dồn

Ví dụ giả lập: chính sách của Trường Minh Hải quy định hai nhóm U1 và U2 không cộng với nhau trong phương thức P1; nếu cả hai được xác nhận thì lấy mức cao hơn. Một nhóm khác có thể chịu quy tắc riêng.

Cần lưu cả U1 và U2 cùng kết luận, sau đó ghi rõ phép kết hợp đã dùng:

```text
U1 được xác nhận → mức 0,50
U2 được xác nhận → mức 0,75
Quy tắc P1/V1 → max(U1, U2)
Mức ưu tiên áp dụng → 0,75, không phải 1,25
```

Những câu hỏi phải được trả lời trước khi triển khai:

- Mức ưu tiên là hằng số hay phụ thuộc điểm gốc?
- Có ngưỡng áp dụng, giới hạn trên hoặc công thức giảm dần không?
- Thang điểm và quy tắc làm tròn nằm ở bước nào?
- Ưu tiên dùng trong tính điểm hay chỉ khi đồng điểm?
- Nếu một quyền lợi bị rút sau khi khóa kết quả thì những lần xét nào bị ảnh hưởng?

Không nhúng mức điểm vào kết luận “được xác nhận” nếu cùng diện có cách tính khác nhau giữa các phương thức.

### 7.2. Xác minh tuyển thẳng theo tập điều kiện

Một yêu cầu tuyển thẳng thường cần đối chiếu nhiều điều kiện cùng lúc:

```text
Đúng danh tính
AND căn cứ tuyển thẳng được chấp nhận
AND thời điểm thành tích phù hợp
AND lựa chọn ngành thuộc phạm vi
AND các điều kiện chung được đáp ứng tại mốc cần thiết
AND hồ sơ được tiếp nhận đúng hạn hoặc có căn cứ tiếp nhận ngoại lệ
```

Đây là khung phân tích, không phải công thức áp dụng chung cho mọi cơ sở đào tạo. Có trường hợp cần điều kiện thay thế hoặc quy trình đánh giá chuyên môn; phải biểu diễn đúng văn bản.

Không được bổ sung điều kiện chỉ vì thấy trường khác sử dụng. Cũng không được bỏ điều kiện về ngành vì tên giải nghe “liên quan”.

### 7.3. Xác minh và phân bổ chỉ tiêu là hai quyết định khác nhau

Nếu chính sách giả lập chỉ có một suất tuyển thẳng còn lại nhưng hai hồ sơ đều đủ điều kiện, cả hai vẫn có thể mang kết luận xác minh “đủ điều kiện”. Kết quả phân bổ mới xác định ai nhận suất.

Cần quy định:

- Chỉ tiêu thuộc ngành, chương trình, phương thức hay nhóm nào.
- Thứ tự chọn và quy tắc xử lý bằng nhau.
- Khi nào giữ chỗ, khi nào xác nhận chính thức, khi nào giải phóng.
- Danh sách chờ có được sử dụng không và theo thứ tự nào.
- Cách kiểm soát hai quyết định đồng thời để không cấp quá chỉ tiêu.

Không dùng thời điểm cán bộ bấm “xác minh xong” làm thứ tự ưu tiên nếu chính sách không quy định. Danh sách chờ tuyển sinh cũng không phải danh sách chờ đăng ký lớp học phần.

## 8. Sản phẩm mẫu: một kỳ tuyển sinh giả lập

### 8.1. Bối cảnh và chính sách đã cho

Cơ sở đào tạo **MH01 – Trường Minh Hải** tổ chức kỳ tuyển sinh **TS-2030**, đợt **D1**, cho chương trình **CT-CNTT-2030**, dự kiến áp dụng cho khóa nhập học **K2030**.

Chính sách **MH01/TS-2030/V1** trong tình huống có các quy tắc:

| Mã | Quy tắc giả lập |
|---|---|
| R1 | P1 là phương thức xét bằng điểm, thang 30; U1 = 0,50 và U2 = 0,75 |
| R2 | Nếu cả U1 và U2 được xác nhận trong P1 thì lấy mức cao hơn; không có ưu tiên khác hoặc công thức giảm dần trong bài tập này |
| R3 | U1 dựa trên tình trạng tại ngày 30/06/2030; tài liệu phải chứng minh tình trạng tại mốc này |
| R4 | U2 dựa trên thành tích nhóm B; bảng điều kiện đã duyệt xác định nhóm B trong năm 2029 được chấp nhận cho P1 |
| R5 | P2 là luồng xét tuyển thẳng; chấp nhận giải nhóm A năm 2028–2029 cho CT-CNTT-2030 |
| R6 | Một loại giải nhóm C không nằm trong phạm vi P2; không được tự quy đổi thành nhóm A |
| R7 | Với P2, căn cứ thành tích có thể được xác minh trước; điều kiện tốt nghiệp phải được xác nhận trước quyết định trúng tuyển cuối cùng |
| R8 | Hồ sơ và minh chứng được nhận đến 17:00 ngày 10/07/2030 theo giờ của cơ sở đào tạo; bổ sung đúng phạm vi yêu cầu đến 17:00 ngày 15/07/2030 |
| R9 | Đợt D1 khóa tập kết luận dùng cho xét tuyển lúc 17:00 ngày 16/07/2030; xử lý sau khóa cần lần rà soát và phê duyệt riêng |
| R10 | P2 còn một suất cho CT-CNTT-2030; trong tập hồ sơ ví dụ, nếu cùng đủ điều kiện thì điểm đánh giá phụ cao hơn được chọn; bằng điểm thì chuyển hội đồng, không tự chọn theo thứ tự hoàn tất |
| R11 | P1 và P2 là các lựa chọn xử lý độc lập theo đăng ký; bị từ chối P2 không tự tạo một đăng ký P1 mới |
| R12 | Khi minh chứng có mâu thuẫn định danh, phải giải quyết mâu thuẫn trước khi chấp nhận; yêu cầu bổ sung hợp lệ không bảo đảm sẽ được kết luận đủ điều kiện |

Ví dụ không cung cấp toàn bộ đề án tuyển sinh. Mọi kết luận dưới đây chỉ nằm trong những quy tắc đã cho; không suy thêm điều kiện, quyền nộp muộn hoặc thẩm quyền ngoại lệ ngoài R9.

### 8.2. Hồ sơ cần xử lý

| Hồ sơ | Dữ kiện |
|---|---|
| HS-01 | Đăng ký P1, điểm gốc 24,00. Khai U1 và U2. Minh chứng U1 xác nhận đúng tình trạng tại 30/06/2030. Thành tích nhóm B năm 2029 đã đối chiếu đúng người, đúng nguồn |
| HS-02 | Đăng ký P2 cho CT-CNTT-2030. Giải nhóm A năm 2029 đã xác thực, danh tính phù hợp. Chưa có kết quả tốt nghiệp tại ngày xác minh 09/07/2030 |
| HS-03 | Đăng ký P2. Nộp giải nhóm C năm 2029. Tài liệu thật, đúng người; không có căn cứ nhóm A |
| HS-04 | Đăng ký P1 và khai U1. Giấy xác nhận có cùng tên nhưng ngày sinh khác hồ sơ. Được yêu cầu bổ sung lúc 14:00 ngày 10/07/2030; đến 12/07/2030 mới gửi tài liệu giải thích, chưa hoàn tất đối chiếu nguồn |
| HS-05 | Đăng ký P1 và khai U1. Giấy cấp ngày 08/07/2030 chỉ mô tả tình trạng bắt đầu ngày 05/07/2030; không chứng minh được tình trạng tại 30/06/2030 |
| HS-06 | Đăng ký P2 cho CT-CNTT-2030. Giải nhóm A năm 2028, danh tính và nguồn đã xác thực; tốt nghiệp đã được xác nhận |
 
Giả sử đến ngày 14/07/2030, HS-02 cũng được xác nhận tốt nghiệp; điểm đánh giá phụ của HS-02 là 8,60 và HS-06 là 8,40. Không có hồ sơ P2 khác trong phạm vi bài tập. Các hồ sơ đều được nộp trong hạn R8.

### 8.3. Tự phân tích trước khi xem phần đối chiếu

1. Với từng hồ sơ, đâu là dữ kiện đã xác minh và đâu là điều kiện còn mở?
2. HS-01 được áp dụng mức ưu tiên bao nhiêu, điểm sau ưu tiên là bao nhiêu?
3. Có thể tuyên bố HS-02 trúng tuyển cuối cùng vào ngày 09/07 không?
4. HS-03 có bị kết luận tài liệu giả không? Có tự được chuyển sang P1 không?
5. HS-04 được coi là đủ điều kiện chỉ vì đã bổ sung trước 15/07 hay không?
6. Ngày cấp giấy của HS-05 có làm thỏa mãn điều kiện tại ngày 30/06 không?
7. Sau ngày 14/07, HS-02 và HS-06 có cùng đủ điều kiện xác minh không? Ai được phân bổ suất cuối theo dữ kiện đã cho?

### 8.4. Phần đối chiếu

<details>
<summary>Mở kết quả đối chiếu bảy câu hỏi của tình huống xuyên suốt</summary>

| Hồ sơ | Kết luận và lý do |
|---|---|
| HS-01 | U1 và U2 đều được xác nhận. Theo R2, mức áp dụng là max(0,50; 0,75) = 0,75; điểm sau ưu tiên là 24,75. Chưa đủ dữ kiện để kết luận trúng tuyển P1 |
| HS-02 tại 09/07 | Căn cứ thành tích P2 đã được xác nhận nhưng điều kiện tốt nghiệp còn chờ. Theo R7, chưa được ra quyết định trúng tuyển cuối cùng |
| HS-02 sau 14/07 | Điều kiện tốt nghiệp đã hoàn tất; trong phạm vi R5–R7, hồ sơ đủ điều kiện để tham gia phân bổ suất P2 |
| HS-03 | Minh chứng thật nhưng căn cứ không thuộc P2 theo R6. Không đủ điều kiện P2 với căn cứ này, không có cơ sở kết luận giả mạo. R11 không cho phép tự tạo lựa chọn P1 |
| HS-04 | Bổ sung đúng hạn chỉ giải quyết vấn đề tiếp nhận. Khi mâu thuẫn định danh chưa được xử lý theo R12, vẫn chưa đủ căn cứ chấp nhận U1 |
| HS-05 | Giấy cấp trong hạn không chứng minh tình trạng tại mốc R3. Với bộ minh chứng hiện có, U1 chưa có căn cứ đáp ứng; nếu thông tin đã xác thực cho thấy tình trạng chỉ bắt đầu 05/07 thì không thỏa R3 |
| HS-06 | Đủ điều kiện trong phạm vi đã cho, nhưng không tự nhận suất vì hoàn tất xác minh sớm hơn HS-02 |

Khi cả HS-02 và HS-06 đủ điều kiện tham gia phân bổ, R10 chọn HS-02 vì 8,60 > 8,40. HS-06 không nhận suất cuối trong tập hồ sơ này. Chỉ được đưa HS-06 vào danh sách chờ nếu có quy định cho phép; tình huống chưa cung cấp quyền đó.

Điểm cần thấy: **HS-06 không được phân bổ suất không làm kết luận xác minh của hồ sơ trở thành “không đủ điều kiện”.** Nguyên nhân thuộc phân bổ chỉ tiêu, không thuộc tính xác thực của minh chứng.

</details>

### 8.5. Mẫu đầu ra bàn giao và tiêu chí chấp nhận

Luồng đầu-cuối trong phạm vi xác minh của HS-02 là: tiếp nhận đúng hạn R8 → đối chiếu giải nhóm A năm 2029, danh tính và nguồn → ghi nhận ngày 09/07 còn chờ tốt nghiệp → nhận xác nhận tốt nghiệp ngày 14/07 → tạo kết luận cập nhật → đưa kết luận vào tập dữ liệu D1 để xét phân bổ → khóa tập đã dùng theo R9. Quyết định trúng tuyển cuối cùng vẫn thuộc bộ phận có thẩm quyền, không do màn hình xác minh tự phát hành.

Mẫu bản ghi bàn giao dưới đây tổng hợp đúng các dữ kiện đã cho; mã đánh giá là mã minh họa để liên kết lịch sử, không phải chính sách mới:

| Trường | Giá trị đầu ra của HS-02 sau ngày 14/07 |
|---|---|
| Hồ sơ và lựa chọn | HS-02 / P2 / CT-CNTT-2030 |
| Phạm vi | MH01 / TS-2030 / D1 / khóa dự kiến K2030 |
| Chính sách | MH01/TS-2030/V1; căn cứ R5, R7, R8 |
| Lần đánh giá trước | XM-HS02-01 tại 09/07: thành tích đã xác nhận, tốt nghiệp còn chờ |
| Lần đánh giá hiện tại | XM-HS02-02 sau xác nhận tốt nghiệp ngày 14/07; liên kết XM-HS02-01, không xóa lần trước |
| Điều kiện đã đối chiếu | Giải nhóm A năm 2029, đúng người và nguồn, đúng chương trình; tốt nghiệp đã xác nhận; hồ sơ trong hạn theo giả định |
| Kết luận trong phạm vi đã cho | Đủ điều kiện tham gia phân bổ suất P2, không còn điều kiện tốt nghiệp đang chờ |
| Đầu vào chuyển xét tuyển | Tham chiếu kết luận hiện tại và bộ minh chứng đã dùng; điểm đánh giá phụ 8,60 |
| Kết quả phân bổ trong tập ví dụ | HS-02 được chọn cho một suất theo R10; HS-06 vẫn đủ điều kiện nhưng không nhận suất |
| Trạng thái quyết định cuối cùng | Chưa suy ra việc đã ký quyết định trúng tuyển hoặc đã nhập học |

Trong hệ thống thật, tham chiếu bộ minh chứng phải trỏ đến đúng mã và phiên bản tệp đã đối chiếu; người lập, người duyệt nếu cần và thời điểm thao tác phải là dữ liệu thực tế, không điền giả để đóng hồ sơ. Mẫu này là sản phẩm phân tích nghiệp vụ, không phải biên bản phê duyệt đã được ký.

| Mã | Given – dữ kiện | When – thao tác | Then – kết quả chấp nhận |
|---|---|---|---|
| AC1 | HS-01 có U1 và U2 đều xác nhận theo V1 | Áp dụng ưu tiên P1 | Lưu cả hai kết luận, áp dụng 0,75 và chuyển điểm 24,75; không cộng thành 25,25 |
| AC2 | HS-02 tại 09/07 còn chờ tốt nghiệp | Cán bộ hoàn tất xác minh thành tích | Ghi riêng điều kiện tốt nghiệp đang chờ; không tạo quyết định trúng tuyển cuối cùng |
| AC3 | HS-02 được xác nhận tốt nghiệp ngày 14/07 | Cập nhật đánh giá điều kiện | Tạo XM-HS02-02 liên kết lần trước, giữ căn cứ và phạm vi V1; bàn giao đúng kết luận hiện tại |
| AC4 | HS-02 và HS-06 đều đủ điều kiện, điểm phụ 8,60 và 8,40; chỉ một suất | Phân bổ theo R10 | Chọn HS-02 đúng một suất; HS-06 không bị đổi thành không đủ điều kiện và không tự được thêm vào danh sách chờ |
| AC5 | HS-04 bổ sung đúng hạn nhưng mâu thuẫn ngày sinh chưa giải quyết | Đánh giá yêu cầu U1 | Giữ chưa đủ căn cứ và công việc đối chiếu còn mở; không chấp nhận U1 chỉ vì có tệp bổ sung |
| AC6 | Phát hiện sai sau mốc khóa R9 | Yêu cầu sửa kết luận đã dùng | Mở lần rà soát và phê duyệt theo thẩm quyền; không âm thầm thay tập đã khóa hoặc tự chuyển suất |

Ba lựa chọn thiết kế cần bảo vệ:

1. **Kết luận gắn lựa chọn và phiên bản:** HS-02 chỉ được đánh giá cho P2/CT-CNTT-2030 trong V1; cách này ngăn quyền lợi lan sang ngành hoặc kỳ khác.
2. **Điều kiện được ghi riêng và có lịch sử:** thành tích đúng ngày 09/07 không che điều kiện tốt nghiệp còn chờ. Lần cập nhật sau giữ được lý do vì sao chưa thể kết luận cuối cùng trước ngày 14/07.
3. **Xác minh tách phân bổ:** R10 chọn theo điểm phụ trong tập hồ sơ, không theo thời điểm hoàn tất xác minh; vì thế không cấp quá một suất và không bóp méo kết luận của HS-06.

Nhánh biên cần bàn giao rõ: khi hai điểm phụ bằng nhau, R10 yêu cầu chuyển hội đồng. Nếu chưa có quyết định thì không tự chọn người nộp sớm hơn, không tự tạo danh sách chờ và không phát hành hai kết quả nhận cùng một suất.

## 9. Rà soát lại, khiếu nại và tác động sau công bố

### 9.1. Giữ quyết định cũ, tạo lần đánh giá mới

Khi thí sinh yêu cầu xem xét lại, cần ghi:

- Họ đang phản đối kết luận nào và lý do gì.
- Đó là bổ sung minh chứng, sửa sai dữ liệu, phản đối cách áp dụng chính sách hay đề nghị ngoại lệ.
- Yêu cầu có được tiếp nhận theo hạn và thẩm quyền không.
- Dữ kiện mới có thay đổi sự kiện tại mốc điều kiện hay chỉ phát sinh quyền lợi sau mốc đó.
- Ai thẩm định, ai quyết định và kết luận mới thay thế phần nào của kết luận cũ.

Không sửa một kết luận “không đủ điều kiện” thành “đủ điều kiện” rồi xóa lý do cũ. Phải giữ chuỗi quyết định để giải thích kết quả đã công bố.

### 9.2. Rà soát kết quả xét tuyển phải có phạm vi

Nếu sau khóa dữ liệu phát hiện U2 của HS-01 bị áp sai:

1. Xác định lần xét tuyển nào đã sử dụng kết luận đó.
2. Đóng băng bằng chứng liên quan để tránh mất dấu.
3. Đánh giá lại quyền lợi theo đúng chính sách áp dụng, không tự chọn phiên bản mới nhất.
4. Xác định tác động lên điểm, thứ tự, chỉ tiêu và các hồ sơ liên quan.
5. Xin phê duyệt việc điều chỉnh theo thẩm quyền.
6. Thông báo kết quả và chuyển thay đổi đến bộ phận xét tuyển, nhập học.
7. Ghi nhận việc đã hoàn tất từng tác động.

Đây không phải phép cập nhật cục bộ vào một ô điểm. Thay đổi một hồ sơ có thể ảnh hưởng một quyết định đã trao cho hồ sơ khác. Cách xử lý quyền lợi đã phát sinh phải theo quy định và quyết định có thẩm quyền, không tự động thu hồi hoặc chuyển suất chỉ bằng một lần tính lại.

### 9.3. Không nhầm với phúc khảo điểm thi

- **Xem xét lại quyền lợi tuyển sinh:** kiểm tra dữ kiện, minh chứng hoặc cách áp dụng chính sách ưu tiên/tuyển thẳng.
- **Phúc khảo điểm thi:** kiểm tra kết quả đánh giá của một lần thi theo quy trình khảo thí.
- **Điều chỉnh kết quả xét tuyển:** cập nhật quyết định xét tuyển sau khi có căn cứ và phê duyệt phù hợp.

Điểm thi có thể là đầu vào xét tuyển, nhưng kết luận phúc khảo không tự công nhận ưu tiên. Ngược lại, công nhận ưu tiên không làm thay đổi điểm gốc của lần thi. Hai luồng chỉ liên kết bằng các đầu vào có phiên bản và lần xét chịu ảnh hưởng.

## 10. Chuyển tiếp sang nhập học và chương trình theo khóa

Khi kết quả tuyển sinh được chấp nhận, bộ phận nhập học cần nhận đúng:

- Định danh cá nhân và hồ sơ tuyển sinh đã đối chiếu.
- Quyết định tuyển sinh, chương trình/ngành, cơ sở, hình thức và khóa dự kiến.
- Kết luận quyền lợi đã dùng và các điều kiện còn cần kiểm chứng nếu chính sách cho phép.
- Phiên bản chính sách và mốc thời gian quan trọng.
- Việc rà soát hoặc khiếu nại còn mở có thể ảnh hưởng quyết định.

Sau nhập học, sinh viên được gắn với **chương trình áp dụng cho khóa** theo quy định của cơ sở đào tạo. Điều này không có nghĩa hồ sơ tuyển thẳng đã được quyền bỏ qua các điều kiện học vụ.

| Đối tượng hoặc nghiệp vụ học vụ | Ranh giới với xác minh tuyển sinh |
|---|---|
| Học phần | Một đơn vị trong chương trình; không đồng nhất với thành tích dùng để tuyển thẳng |
| Lớp học phần | Một lần tổ chức giảng dạy học phần, có lịch và sức chứa; không phải chỉ tiêu tuyển sinh |
| Kỳ học | Khoảng tổ chức học tập theo lịch đào tạo; khác kỳ tuyển sinh |
| Lần đăng ký | Một lần sinh viên đăng ký vào lớp học phần, có trạng thái và lịch sử riêng |
| Lần thi | Một lần dự thi hoặc được đánh giá theo quy định; không đồng nhất với lần đăng ký |
| Công nhận tín chỉ | Cần đối chiếu kết quả đã học với chương trình áp dụng cho khóa và chính sách công nhận riêng |

Ví dụ, sinh viên trúng tuyển P2 vào CT-CNTT-2030 vẫn phải đáp ứng điều kiện tiên quyết khi đăng ký học phần. Thành tích dùng trong tuyển sinh không tự tạo điểm học phần, không tự làm lần đăng ký được chấp nhận khi trùng lịch và không tạo quyền tranh suất cuối hoặc chen danh sách chờ.

Tương tự, quyền học lại, điều kiện dự thi, phúc khảo và công nhận tín chỉ phải dựa vào chính sách học vụ của cơ sở đào tạo cùng phiên bản áp dụng. Nếu có miễn hoặc công nhận một phần chương trình, phải có quyết định riêng liên kết với hồ sơ chứng minh tương ứng.

## 11. Những kiểm soát nghiệp vụ cần kiểm chứng

Các tình huống dưới đây giúp phát hiện thiết kế sai ranh giới, không thay thế nội dung chính sách.

| Tình huống kiểm chứng | Kết quả mong đợi |
|---|---|
| Một người dùng cùng minh chứng ở hai ngành, chỉ một ngành thuộc phạm vi tuyển thẳng | Kết luận theo từng lựa chọn; không lan quyền lợi sang ngành ngoài phạm vi |
| Minh chứng hợp lệ nhưng quá hạn sự kiện được tính | Không chấp nhận căn cứ chỉ vì tài liệu thật |
| Minh chứng cấp sau mốc điều kiện nhưng chứng minh tình trạng tại đúng mốc | Đánh giá theo nội dung và quy tắc tiếp nhận, không bác chỉ bằng ngày cấp |
| Hai diện ưu tiên cùng được xác nhận nhưng thuộc nhóm loại trừ | Lưu cả hai kết luận; áp dụng đúng quy tắc kết hợp, không cộng tự động |
| Đã nộp bản bổ sung nhưng chưa giải quyết mâu thuẫn định danh | Không chuyển sang đủ điều kiện chỉ vì đã có tệp mới |
| Nguồn xác thực tạm ngừng trả lời | Giữ trạng thái chờ phù hợp, có xử lý trước hạn; không kết luận không đủ điều kiện do lỗi kết nối |
| Chính sách có bản mới sau khi đợt xét đã khóa | Không tự thay kết luận cũ; kiểm tra quy định chuyển tiếp và thẩm quyền |
| Hai cán bộ kết luận đồng thời trên các phiên bản hồ sơ khác nhau | Phát hiện kết luận dựa trên bản cũ; không âm thầm ghi đè |
| Hai hồ sơ đủ điều kiện cho một suất cuối | Kiểm soát phân bổ không vượt chỉ tiêu; giữ nguyên tính độc lập của kết luận xác minh |
| Hồ sơ không đủ tuyển thẳng nhưng chưa đăng ký phương thức khác | Không tự tạo nguyện vọng hoặc tự xét theo phương thức khác |
| Quyền lợi thay đổi sau công bố | Tạo lần rà soát, xác định tác động và phê duyệt; không cập nhật lịch sử như chưa từng thay đổi |
| Thí sinh xin xem hồ sơ của người khác để so sánh | Chỉ cung cấp thông tin thuộc quyền truy cập; không lộ minh chứng cá nhân |

### 11.1. Dấu vết cần giải thích được một kết luận

Một kết luận tốt phải trả lời được:

```text
Ai được đánh giá?
Đánh giá quyền lợi nào, cho lựa chọn xét tuyển nào?
Dựa vào dữ kiện và phiên bản minh chứng nào?
Đối chiếu với cơ sở đào tạo và phiên bản chính sách nào?
Điều kiện nào đạt, không đạt hoặc chưa đủ căn cứ?
Ai lập, ai phê duyệt, vào lúc nào?
Kết luận đã được dùng trong lần xét tuyển nào?
Có lần đánh giá sau thay thế không?
```

Nhật ký hệ thống chỉ ghi “cập nhật thành công” không đủ cho các câu hỏi này.

### 11.2. Theo dõi chất lượng xử lý mà không gây lệch hành vi

Có thể theo dõi số hồ sơ chờ xác thực, số yêu cầu bổ sung sắp hết hạn, thời gian ở từng bước, số kết luận bị thay thế do sai áp dụng chính sách và số hồ sơ bị ảnh hưởng sau khóa.

Không dùng tỷ lệ chấp nhận quyền lợi làm chỉ tiêu thành tích cho người xác minh. Điều đó dễ tạo động lực duyệt nhanh hoặc bác nhanh thay vì kết luận đúng. Cần xem nguyên nhân, loại hồ sơ và mức độ phức tạp khi đánh giá thời gian xử lý.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể: Sai → Đúng |
|---|---|---|---|
| 1 | Có giấy thật thì cho hưởng quyền lợi ngay | Tính xác thực không chứng minh mọi điều kiện; giấy đúng người nhưng ngoài năm được chấp nhận vẫn có thể bị duyệt sai | “Có giấy = đạt” → đối chiếu nguồn, danh tính, thời gian, phạm vi; HS-03 có giấy thật vẫn không đáp ứng P2 |
| 2 | Một trường “ưu tiên” chứa cả tự khai, kết luận và mức điểm | Không biết dữ liệu đã được xác nhận chưa, không xử lý được nhiều yêu cầu hoặc quy tắc loại trừ; dễ cộng U1 và U2 thành 1,25 | “ưu tiên = 1,25” → lưu hai yêu cầu và hai kết luận; P1/V1 áp dụng max bằng 0,75 |
| 3 | Dùng tên ngành hiện tại để xét hồ sơ kỳ cũ | Danh mục ngành và ánh xạ điều kiện thay đổi; dùng bản mới có thể trao hoặc bác quyền lợi sai cho đợt cũ | “Tra danh mục mới nhất” → tham chiếu danh mục, chương trình áp dụng cho kỳ/khóa liên quan và phiên bản chính sách đã dùng |
| 4 | Không tuyển thẳng thì loại toàn bộ hồ sơ hoặc tự chuyển sang P1 | Nhầm điều kiện của một phương thức với trạng thái mọi lựa chọn; làm mất lựa chọn hợp lệ hoặc tạo nguyện vọng chưa đăng ký | “Trượt P2 = loại hồ sơ” → kết luận đúng yêu cầu P2, xử lý lựa chọn khác theo đăng ký và quy tắc chuyển nếu có; R11 không cho tự tạo P1 |
| 5 | Chấp nhận khiếu nại rồi sửa trực tiếp kết quả cũ | Mất lịch sử, không giải thích được kết quả đã công bố và bỏ qua người khác chịu ảnh hưởng bởi điểm/chỉ tiêu thay đổi | “Ghi đè kết luận” → tạo lần đánh giá mới, liên kết trước/sau, xác định lần xét chịu ảnh hưởng rồi phê duyệt tác động |
| 6 | Tuyển thẳng đồng nghĩa miễn học hoặc công nhận tín chỉ | Trộn chính sách đầu vào với chính sách đào tạo; có thể bỏ điều kiện tiên quyết hoặc tạo tín chỉ không có căn cứ | “P2 = miễn học phần” → dùng luồng miễn/công nhận riêng, đối chiếu chương trình áp dụng cho khóa và quyết định có thẩm quyền |

## Bài thực hành

Bốn bài dưới đây độc lập, không cộng gộp hồ sơ hoặc chỉ tiêu giữa các bài. Mỗi bài dùng đúng dữ kiện đã cho; quy tắc giả lập không phải quy định hiện hành.

### Bài 1 — Đối chiếu mốc điều kiện và điểm ưu tiên

**Đầu vào:** MH01/TS-2030/V1, P1, thang 30; U1 cộng 0,50 nếu chứng minh tình trạng tại 30/06/2030. HS-B11 có điểm gốc 22,50, chỉ khai U1; giấy cấp ngày 08/07/2030 chứng minh rõ tình trạng tại 30/06/2030, đã đối chiếu đúng người và nguồn. Hồ sơ, giấy đều nộp trước hạn 17:00 ngày 10/07/2030. Không có công thức giảm dần hoặc điều kiện khác trong bài này.

**Đầu ra:** Lập một dòng kết luận U1 gồm phạm vi, mốc điều kiện, căn cứ và mức áp dụng; tính điểm chuyển xét tuyển. Giải thích vì sao ngày cấp giấy không làm hồ sơ bị bác và vì sao chưa kết luận trúng tuyển.

### Bài 2 — Mâu thuẫn danh tính chưa được giải quyết

**Đầu vào:** MH01/TS-2030/V1, P2 cho CT-CNTT-2030 chấp nhận nhóm A năm 2028–2029; phải giải quyết mâu thuẫn định danh trước khi công nhận. HS-B21 nộp đúng hạn giấy nhóm A năm 2029, tốt nghiệp đã xác nhận. Giấy cùng họ tên nhưng ngày sinh khác hồ sơ; nguồn cấp chưa phản hồi. Cán bộ được phép yêu cầu bổ sung đến 17:00 ngày 15/07/2030; hiện tại là 12/07/2030.

**Đầu ra:** Lập bảng ba cột “đã xác nhận / còn mở / bước tiếp theo”, chọn kết luận phù hợp và nêu tối thiểu bốn dữ kiện cần ghi trong yêu cầu đối chiếu. Phân biệt việc chưa đủ căn cứ với kết luận giả mạo hoặc không đáp ứng nhóm giải.

### Bài 3 — Hai hồ sơ bằng điểm cho một suất cuối

**Đầu vào:** MH01/TS-2030/V1, D1, P2, CT-CNTT-2030 còn một suất. HS-B31 và HS-B32 đều đã xác minh đầy đủ danh tính, nguồn, tốt nghiệp, phạm vi và hạn nộp; thành tích lần lượt là nhóm A năm 2029 và 2028. Cả hai có điểm phụ 8,50. R10 chọn điểm phụ cao hơn; bằng nhau phải chuyển hội đồng. HS-B31 hoàn tất xác minh trước HS-B32 hai ngày. Chưa có quy định danh sách chờ.

**Đầu ra:** Viết bảng kết luận xác minh và tình trạng phân bổ của từng hồ sơ, ba tiêu chí Given–When–Then cho ca bằng điểm, và điều kiện kiểm soát không cấp quá một suất khi hai cán bộ thao tác đồng thời. Không tự tạo tiêu chí phá hòa.

### Bài 4 — Sửa sai ưu tiên sau khóa dữ liệu

**Đầu vào:** MH01/TS-2030/V1, D1 khóa 17:00 ngày 16/07/2030. HS-B41 xét P1 có điểm gốc 24,00; U1 = 0,50 đã xác nhận, U2 = 0,75 đã được chấp nhận nhầm. Quy tắc lấy max, không có ưu tiên khác. Ngày 18/07, xác thực nguồn cho thấy thành tích không thuộc nhóm B năm 2029 nên không đáp ứng U2. Kết luận cũ đã dùng trong tập xét XT-D1-01 nhưng chưa có dữ kiện thứ hạng hoặc quyền điều chỉnh kết quả đã công bố. R9 yêu cầu lần rà soát và phê duyệt riêng sau khóa.

**Đầu ra:** Tính mức và điểm đề xuất sửa; thiết kế bản ghi trước/sau với ít nhất sáu trường truy vết; lập kế hoạch xử lý từ phát hiện đến bàn giao lại. Chỉ rõ điều gì chưa thể quyết định về trúng tuyển hoặc chuyển suất và vì sao.

## Câu hỏi tự kiểm tra

1. Vì sao giấy tờ thật, đúng người vẫn có thể không chứng minh đủ điều kiện tuyển thẳng?
2. Ngày cấp minh chứng, mốc đáp ứng điều kiện và hạn tiếp nhận có thể thay thế cho nhau không?
3. Nguồn xác thực tạm ngừng trả lời có đủ để kết luận không đủ điều kiện hoặc gian lận không? Cần giữ công việc gì đang mở?
4. Vì sao cần lưu hai kết luận U1 và U2 dù P1 chỉ áp dụng mức cao nhất?
5. Phiên bản chính sách mới mở rộng ngành sau khi đợt cũ khóa có tự thay kết luận đã dùng không?
6. Tuyển thẳng, phúc khảo một lần thi và công nhận tín chỉ cho chương trình theo khóa khác nhau ở quyết định nào?

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

**Bài 1.** Kết luận U1: được xác nhận cho HS-B11 / MH01 / TS-2030 / P1 theo V1, vì giấy đã xác thực chứng minh tình trạng tại đúng 30/06 và được tiếp nhận đúng hạn. Ngày cấp 08/07 không thay mốc sự kiện; tài liệu cấp sau vẫn có thể chứng minh tình trạng trước đó theo dữ kiện đã cho. Mức áp dụng 0,50; điểm chuyển xét tuyển = 22,50 + 0,50 = **23,00**. Chưa biết điều kiện phân bổ, thứ hạng và quyết định cuối cùng nên không kết luận trúng tuyển.

**Bài 2.** Bảng xử lý phù hợp:

| Đã xác nhận | Còn mở | Bước tiếp theo |
|---|---|---|
| Hồ sơ trong hạn; tốt nghiệp đã xác nhận; giấy thể hiện nhóm A năm 2029 thuộc thời gian và chương trình được chấp nhận | Giấy có thực sự thuộc HS-B21 không; nguyên nhân chênh ngày sinh; phản hồi của nguồn | Yêu cầu giải thích và minh chứng định danh theo kênh được phép, đối chiếu nguồn, theo dõi trước hạn; chưa công nhận P2 khi mâu thuẫn còn mở |

Kết luận hiện tại là **chưa đủ căn cứ**, không phải không thuộc nhóm A và cũng chưa phải giả mạo. Yêu cầu đối chiếu cần ghi mã hồ sơ/yêu cầu P2, tham chiếu phiên bản giấy, hai giá trị ngày sinh đang mâu thuẫn, câu hỏi cần nguồn xác nhận, kênh được phép, người phụ trách và hạn theo dõi. Các dữ kiện này giúp phản hồi giải quyết đúng mâu thuẫn thay vì chỉ nhận thêm một tệp; dữ liệu gửi ra ngoài giới hạn ở mức cần thiết và được phép.

**Bài 3.** Cả HS-B31 và HS-B32 đều giữ kết luận **đủ điều kiện**; phân bổ là **chờ hội đồng giải quyết bằng điểm**, chưa xác định ai được chọn. Ba tiêu chí nghiệm thu:

- Given hai hồ sơ điểm phụ 8,50 và một suất, When áp dụng R10, Then chuyển hội đồng, không dùng thời điểm hoàn tất xác minh để phá hòa.
- Given hội đồng chưa quyết định và chưa có quy định danh sách chờ, When xuất kết quả, Then không gán một người nhận suất hoặc tự thêm người còn lại vào danh sách chờ.
- Given có quyết định hợp lệ chọn một hồ sơ và hai cán bộ cùng ghi nhận, When chốt phân bổ, Then chỉ một kết quả nhận suất có hiệu lực; thao tác sau phải kiểm tra lại chỉ tiêu và quyết định hiện tại, không tạo suất thứ hai.

Điều kiện kiểm soát là cập nhật kết quả và tiêu thụ suất như một lần chốt nhất quán trên đúng tập chỉ tiêu; phát hiện dữ liệu cũ hoặc thao tác trùng để từ chối/chờ kiểm tra lại, vẫn giữ dấu vết. Cách thực hiện kỹ thuật có thể khác nhau, nhưng không được vượt sức chứa hoặc chọn người trái R10.

**Bài 4.** Trước sửa: max(0,50; 0,75) = 0,75, điểm 24,75. Sau rà soát đề xuất chỉ áp dụng U1 = 0,50, điểm **24,50**; chênh lệch −0,25, chưa phải kết quả sửa đã được phê duyệt. Bản ghi tối thiểu gồm hồ sơ/lựa chọn, MH01/TS-2030/V1, mã và phiên bản kết luận cũ, phiên bản minh chứng/phản hồi mới, căn cứ bác U2, mức/điểm trước và đề xuất sau, tập XT-D1-01 chịu ảnh hưởng, người và thời điểm lập, trạng thái/phê duyệt cùng liên kết quyết định thay thế.

Kế hoạch: bảo toàn kết luận và tập đã khóa → mở lần rà soát sau khóa theo R9 → xác minh nguồn và phạm vi U2 → lập đề xuất kèm tính toán → xác định các lần xét và hồ sơ liên quan → xin phê duyệt theo thẩm quyền → chỉ bàn giao/chạy điều chỉnh khi được phép → thông báo và kiểm tra hoàn tất các tác động. Không tự sửa lịch sử hoặc chuyển suất vì chưa có thứ hạng, điều kiện xử lý quyền lợi đã phát sinh và quyết định cho phép điều chỉnh; phép trừ 0,25 không đủ làm căn cứ tự thu hồi trúng tuyển.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. Giấy thật chỉ xác nhận một số dữ kiện. Thành tích có thể ngoài khoảng năm, nhóm giải hoặc ngành được chính sách chấp nhận; phải đối chiếu toàn bộ điều kiện trong đúng phạm vi trước khi công nhận.
2. Không. Mốc điều kiện xác định tình trạng phải có, ngày cấp là thời điểm phát hành bằng chứng, hạn tiếp nhận quyết định hồ sơ có được nhận không; thỏa một mốc không tự thỏa hai mốc còn lại.
3. Không. Lỗi nguồn chỉ tạo phụ thuộc chưa hoàn tất; phải ghi việc chờ xác thực, lý do, người phụ trách, mốc theo dõi và cách xử lý trước hạn theo chính sách, không suy ra bất lợi từ lỗi kết nối.
4. Vì kết luận xác minh và phép áp dụng là hai lớp khác nhau. Giữ cả hai giúp giải trình mức max đã dùng và đánh giá lại đúng khi một diện bị thay thế hoặc phương thức khác có quy tắc kết hợp khác.
5. Không. Cần xác định hiệu lực, phạm vi và quy tắc chuyển tiếp, rồi thẩm quyền cho phép rà soát; tự dùng bản mới sẽ làm sai căn cứ của kết quả đã công bố và mất khả năng giải trình.
6. Tuyển thẳng quyết định quyền được xem xét theo căn cứ đầu vào; phúc khảo xem xét điểm của một lần thi; công nhận tín chỉ đánh giá kết quả đã học so với chương trình áp dụng cho khóa. Mỗi luồng có chính sách và quyết định riêng của cơ sở đào tạo, không suy từ được tuyển thẳng sang miễn học, bỏ tiên quyết hoặc có điểm học phần.

</details>

## Checklist nghiệm thu

- [ ] Mỗi yêu cầu có đúng thí sinh, hồ sơ, phương thức, chương trình và đợt xét; không dùng cờ ưu tiên vĩnh viễn.
- [ ] Mỗi kết luận tham chiếu cơ sở đào tạo, phiên bản chính sách và danh mục ngành/chương trình áp dụng.
- [ ] Đã tách mốc sự kiện/điều kiện, ngày cấp, hạn nộp/bổ sung và mốc khóa để kiểm thử riêng.
- [ ] Minh chứng có phiên bản, nguồn đối chiếu và đủ căn cứ liên kết danh tính; tệp mới không làm mất tệp cũ.
- [ ] Ca thiếu phản hồi và ca mâu thuẫn danh tính không tự chuyển thành đủ điều kiện, không đáp ứng hoặc gian lận.
- [ ] Phép kết hợp U1/U2 được kiểm bằng kết quả 0,75 cho V1, không cộng thành 1,25.
- [ ] Điều kiện tốt nghiệp còn chờ chặn quyết định cuối cùng trong ca P2 theo R7.
- [ ] Ca hai hồ sơ tranh một suất không cấp vượt chỉ tiêu; bằng điểm chuyển hội đồng, không lấy thứ tự xác minh.
- [ ] Từ chối P2 không tự tạo P1 hoặc danh sách chờ khi không có quy tắc và đăng ký phù hợp.
- [ ] Sửa sau khóa tạo lần rà soát mới, truy được tập xét chịu ảnh hưởng và phê duyệt trước điều chỉnh.
- [ ] Bàn giao nhập học không tự tạo miễn học, điểm học phần hoặc công nhận tín chỉ trái chương trình theo khóa.
- [ ] Quyền xem, gửi đối chiếu và lưu minh chứng cá nhân đã giới hạn đúng vai trò, mục đích và chính sách bảo vệ dữ liệu.

## 13. Tổng kết

Xác minh ưu tiên và diện tuyển thẳng là việc chứng minh **một yêu cầu cụ thể**, cho **một phạm vi xét tuyển cụ thể**, bằng **minh chứng có nguồn**, theo **chính sách có phiên bản của cơ sở đào tạo**.

Thiết kế nghiệp vụ đúng phải giữ được các ranh giới:

1. Tự khai khác với đã xác minh.
2. Minh chứng thật khác với đủ điều kiện được hưởng quyền lợi.
3. Đủ điều kiện tuyển thẳng khác với đã được phân bổ chỉ tiêu và trúng tuyển.
4. Chưa đủ căn cứ khác với không đáp ứng và khác với có dấu hiệu bất thường.
5. Kết quả tuyển sinh khác với quyền lợi học vụ sau nhập học.

Khi năm ranh giới này rõ ràng, việc bổ sung, rà soát, giải trình và chuyển tiếp sang đào tạo mới có thể thực hiện nhất quán mà không làm sai quyền lợi của thí sinh.

## Tài liệu tham khảo

Các nguồn dưới đây là văn bản và hướng dẫn có phiên bản cụ thể để luyện cách truy căn cứ; không khẳng định chúng là toàn bộ quy định hiện hành hoặc là chính sách cho TS-2030. Khi dùng thực tế phải kiểm tra hiệu lực, văn bản thay thế/sửa đổi, quy định chuyển tiếp và thông tin tuyển sinh đã công bố của đúng cơ sở đào tạo.

1. [Bộ Giáo dục và Đào tạo – Thông tư 08/2022/TT-BGDĐT, ban hành Quy chế tuyển sinh đại học, tuyển sinh cao đẳng ngành Giáo dục Mầm non](https://vanban.chinhphu.vn/?docid=206332&pageid=27160).
   Dùng tra khung điều kiện dự tuyển, chính sách ưu tiên và tuyển thẳng trong bản quy chế gốc; đối chiếu với văn bản sửa đổi tương ứng kỳ áp dụng.
2. [Bộ Giáo dục và Đào tạo – Thông tư 06/2025/TT-BGDĐT sửa đổi, bổ sung Quy chế ban hành kèm Thông tư 08/2022/TT-BGDĐT](https://chinhphu.vn/?docid=213226&pageid=27160).
   Dùng luyện đối chiếu điều khoản trước/sau sửa đổi, thời điểm hiệu lực và phạm vi áp dụng; không tự dùng bản mới ghi đè kết luận của kỳ cũ.
3. [Đại học Bách khoa Hà Nội – Quy chế xét tuyển tài năng 2025 đối với tuyển sinh đại học hệ chính quy](https://ts.hust.edu.vn/vi/tin-tuc/quy-che-xet-tuyen-tai-nang-2025-doi-voi-tuyen-sinh-dai-hoc-he-chinh-quy).
   Dùng tra ví dụ một cơ sở đào tạo cụ thể quy định đối tượng, điều kiện, đăng ký và hồ sơ xét tuyển tài năng; không sao chép sang MH01 hoặc xem mọi diện tài năng đều là tuyển thẳng.

