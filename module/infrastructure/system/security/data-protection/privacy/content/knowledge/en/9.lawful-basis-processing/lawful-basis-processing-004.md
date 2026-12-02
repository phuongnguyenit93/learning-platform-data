# Xử lý để tuân thủ nghĩa vụ

> **Chương:** Cơ sở xử lý  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập, thông báo minh bạch, quyền chủ thể, Privacy by Design, kiểm soát chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư.  
> **Đối tượng:** Product Owner, Legal/Privacy, Compliance, Security, kỹ sư phần mềm/dữ liệu, vận hành, nhân sự, tài chính và QA.  
> **Mục tiêu:** Nhận diện trường hợp xử lý dữ liệu để thực hiện **nghĩa vụ pháp luật áp dụng thực sự**, chứng minh tính cần thiết, giới hạn phạm vi, quản trị bằng chứng và tránh lạm dụng lý do “tuân thủ”.

> **Lưu ý pháp lý:** Đây là bài học về cách phân tích và thiết kế quy trình, không phải kết luận pháp lý cho một trường hợp cụ thể. Thuật ngữ “legal obligation” là một căn cứ xử lý được quy định trong **GDPR của EU**; cơ chế tương ứng ở Việt Nam **không đồng nhất** với sáu căn cứ trong GDPR. Phải xác định quốc gia, chế độ pháp lý, ngành nghề, thời điểm áp dụng và nghĩa vụ cụ thể trước khi quyết định. Các ví dụ nghiệp vụ dưới đây chỉ minh họa; không tự suy ra nghĩa vụ thu một loại trường hoặc thời hạn lưu nào nếu chưa được đối chiếu với văn bản áp dụng.

## 1. “Xử lý để tuân thủ nghĩa vụ” nghĩa là gì?

Tổ chức đôi khi phải thu, lưu, kiểm tra hoặc cung cấp dữ liệu cá nhân để thực hiện một nghĩa vụ được đặt ra bởi pháp luật. Chẳng hạn, một doanh nghiệp có thể phải lập và lưu chứng từ theo quy định thuế/kế toán; người sử dụng lao động có thể phải thực hiện các nghĩa vụ khai báo liên quan lao động; một tổ chức trong lĩnh vực được quản lý có thể phải xác minh hoặc báo cáo thông tin trong những trường hợp pháp luật yêu cầu.

Điểm cốt lõi không phải tổ chức có một “lý do tốt” để xử lý. Mà là:

**Nghĩa vụ nào, từ nguồn pháp luật nào, áp dụng lên ai, buộc phải đạt kết quả gì, và việc xử lý những dữ liệu cá nhân cụ thể nào là cần thiết để thực hiện nghĩa vụ đó?**

Ví dụ, nếu quy định áp dụng yêu cầu lưu một số thông tin trên chứng từ, tổ chức có thể cần giữ **những dữ liệu phục vụ nghĩa vụ chứng từ** trong thời hạn liên quan. Điều đó không tự cho phép dùng cùng dữ liệu để gửi quảng cáo, lập hồ sơ sở thích hoặc chia sẻ với mọi đối tác. Một dữ liệu có thể tồn tại đồng thời trong các hoạt động với **mục đích, cơ sở xử lý và thời hạn** khác nhau.

### Ba nguyên tắc phải nhớ

1. **Có nghĩa vụ thật:** Nghĩa vụ phải được xác minh từ nguồn pháp luật có hiệu lực và áp dụng cho tổ chức/hoạt động, không chỉ từ hợp đồng thương mại hay yêu cầu nội bộ.
2. **Chỉ xử lý dữ liệu cần thiết:** Phạm vi loại dữ liệu, đối tượng, người nhận, thời điểm và thời gian giữ phải có quan hệ với nghĩa vụ đó; cân nhắc cách thực hiện ít xâm phạm quyền riêng tư hơn.
3. **Không miễn các nghĩa vụ còn lại:** Cơ chế cho phép xử lý không có sự đồng ý, nếu áp dụng, **không đồng nghĩa** được bỏ qua giới hạn mục đích, bảo mật, minh bạch, kiểm soát truy cập, lưu giữ, quyền chủ thể hoặc đánh giá tác động khi cần.

### Kết quả học tập

Sau bài này, bạn sẽ:

- Phân biệt nghĩa vụ pháp lý với nghĩa vụ hợp đồng, chính sách tự đặt, yêu cầu kinh doanh hoặc nhu cầu dự phòng.
- Hiểu vị trí của **GDPR Điều 6(1)(c)** và nhận thức sự khác biệt với khung bảo vệ dữ liệu cá nhân của Việt Nam.
- Thực hiện phép kiểm tra về **nguồn nghĩa vụ, đối tượng phải tuân thủ, tính cần thiết và tính tương xứng** trước khi thu/xử lý dữ liệu.
- Thiết kế cách tiếp nhận yêu cầu từ cơ quan có thẩm quyền, rà soát phạm vi cung cấp và lưu dấu vết phù hợp.
- Phân tách dữ liệu phải giữ để thực hiện nghĩa vụ với dữ liệu có thể xóa khi kết thúc mục đích khác.
- Lập hồ sơ quyết định (legal-obligation register) và ca kiểm thử để kiểm soát luồng dữ liệu liên quan.

## 2. Khung pháp lý: phải phân biệt các hệ thống quy định

### 2.1. Ví dụ rõ ràng theo GDPR của EU

**Điều 6(1)(c) GDPR** quy định một căn cứ xử lý khi việc xử lý là cần thiết để bên kiểm soát dữ liệu (*controller*) tuân thủ nghĩa vụ pháp lý mà họ phải thực hiện. **Điều 6(3)** xác định yêu cầu về nền tảng của nghĩa vụ theo luật Liên minh hoặc luật quốc gia thành viên áp dụng cho bên kiểm soát; quy định có thể nêu mục đích xử lý và các giới hạn khác. Theo hướng dẫn của Ủy ban Bảo vệ Dữ liệu châu Âu (EDPB), cần xác định nghĩa vụ cụ thể trong luật áp dụng, do bên kiểm soát phải thực hiện, và việc xử lý phải cần thiết/tương xứng với mục tiêu đó.

Các ví dụ có thể liên quan đến báo cáo thuế, lưu chứng từ bắt buộc hoặc thực hiện yêu cầu có căn cứ pháp lý từ cơ quan có thẩm quyền. **Không phải cứ có liên quan đến luật là tự động đủ điều kiện**: phải xác định điều khoản, hoàn cảnh, chủ thể nghĩa vụ và dữ liệu cần xử lý. Nghĩa vụ chỉ từ hợp đồng với khách hàng/đối tác không mặc nhiên trở thành căn cứ “legal obligation” theo Điều 6(1)(c).

Hãy ghi nhớ rằng **Điều 6(1)(c) không phải giấy phép tổng quát**: khi xử lý dữ liệu nhạy cảm thuộc các nhóm đặc biệt theo GDPR, còn phải xem xét điều kiện tương ứng của **Điều 9**; dữ liệu về kết án/tội phạm có những quy tắc riêng ở **Điều 10**. Các yêu cầu thông báo, bảo mật, giới hạn lưu giữ và quyền cá nhân vẫn phải được xem xét theo quy định áp dụng.

**Nguồn tham chiếu:** [Văn bản GDPR tại EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/) và [hướng dẫn của EDPB về căn cứ xử lý cho doanh nghiệp](https://www.edpb.europa.eu/sme/be-compliant/process-personal-data-lawfully_en).

### 2.2. Không chuyển nguyên cấu trúc GDPR sang Việt Nam

Tại Việt Nam, **Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15** có hiệu lực từ **ngày 01/01/2026**, cùng với **Nghị định số 356/2025/NĐ-CP** quy định chi tiết và biện pháp thi hành. Nghị định 356/2025/NĐ-CP thay thế Nghị định 13/2023/NĐ-CP kể từ ngày có hiệu lực theo điều khoản của chính nghị định.

Luật 91/2025/QH15 quy định cơ chế **sự đồng ý** (Điều 9), việc thu thập dữ liệu có sự đồng ý trước trừ trường hợp pháp luật có quy định khác (Điều 11), và **các trường hợp xử lý không cần sự đồng ý** (Điều 19). Điều 19 nêu những tình huống cụ thể, trong đó có hoạt động của cơ quan nhà nước theo quy định, trường hợp cấp bách, một số trường hợp thực hiện thỏa thuận theo luật và các trường hợp khác do pháp luật quy định; đồng thời đặt yêu cầu về cơ chế giám sát trong trường hợp không cần sự đồng ý.

**Điều 19 không phải bản sao thuật ngữ “legal obligation” trong Điều 6(1)(c) GDPR.** Không nên tự ghi “GDPR 6(1)(c)” là căn cứ pháp lý cho toàn bộ hoạt động ở Việt Nam, hoặc hiểu rằng cứ nói “phải tuân thủ quy định” thì được tự do xử lý không có sự đồng ý. Legal/Privacy phải xác định **trường hợp nào của luật Việt Nam và luật chuyên ngành** áp dụng, điều kiện, giới hạn, nghĩa vụ giám sát và cách thực hiện.

**Nguồn tham chiếu:** [Công báo Luật số 91/2025/QH15](https://congbao.chinhphu.vn/van-ban/luat-so-91-2025-qh15-45578.htm), [Cổng văn bản Chính phủ – Nghị định số 356/2025/NĐ-CP](https://vanban.chinhphu.vn/?classid=1&docid=216387&pageid=27160). Khi áp dụng thật, phải kiểm tra văn bản gốc, văn bản sửa đổi và quy định chuyên ngành hiện hành.

### 2.3. So sánh để tránh nhầm

| Vấn đề | Khung EU GDPR | Khung Việt Nam cần kiểm tra |
| --- | --- | --- |
| Vị trí của “nghĩa vụ pháp lý” | Căn cứ tại Điều 6(1)(c) khi đáp ứng điều kiện | Phân tích tình huống xử lý theo Luật 91/2025, Điều 9, 11, 19 và quy định chuyên ngành; không có phép ánh xạ 1–1 |
| Nguồn nghĩa vụ | Luật EU/quốc gia thành viên áp dụng cho controller, theo Điều 6(3) | Văn bản quy phạm, thẩm quyền và quy định cụ thể có hiệu lực đối với bên thực hiện hoạt động |
| Quan hệ với đồng ý | Hoạt động xử lý đúng căn cứ 6(1)(c) không lấy đồng ý làm căn cứ của chính hoạt động đó | Phải xác định liệu thuộc trường hợp không cần đồng ý hay điều kiện khác theo luật áp dụng |
| Nghĩa vụ về phạm vi | Cần thiết, tương xứng, giới hạn mục đích và các nguyên tắc khác | Cần thiết, phù hợp mục đích, điều kiện và biện pháp bảo vệ theo luật, nghị định và quy định ngành |
| Quyền của cá nhân | Tùy căn cứ/điều khoản, có quyền và ngoại lệ khác nhau | Tùy quyền, trường hợp và ngoại lệ của luật Việt Nam cùng luật liên quan |
| Hồ sơ quyết định | Ghi cơ sở pháp lý, mục đích, tính cần thiết và bằng chứng | Ghi điều khoản/thẩm quyền, điều kiện xử lý, phạm vi, cơ chế giám sát và bằng chứng tương ứng |

**Kết luận của mục này:** Bài học dùng “xử lý để tuân thủ nghĩa vụ” như **tình huống thiết kế và kiểm soát**; cách viện dẫn cơ sở pháp lý phải do đầu mối có chuyên môn xác minh theo hệ thống luật áp dụng.

## 3. Sáu phép kiểm tra trước khi viện dẫn một nghĩa vụ

### 3.1. Nghĩa vụ có nguồn pháp lý đủ xác định không?

Cần có văn bản, điều khoản, quyết định/lệnh có thẩm quyền hoặc cơ sở pháp luật thích hợp để biết tổ chức phải thực hiện điều gì. **Quy chế nội bộ, quyết định của Product, điều khoản nhà cung cấp và nhu cầu kiểm toán nội bộ** không tự động trở thành nghĩa vụ của pháp luật.

Khi đọc nguồn, không chỉ dừng ở tên luật. Hỏi: điều nào yêu cầu hành vi nào; nghĩa vụ phát sinh khi sự kiện gì xảy ra; chủ thể nào phải thực hiện; có văn bản hướng dẫn hay ngoại lệ không; đã có hiệu lực tại thời điểm xử lý chưa?

### 3.2. Nghĩa vụ áp dụng cho chính tổ chức hoặc vai trò liên quan không?

Cùng một ngành, doanh nghiệp, cơ quan quản lý, bên kiểm soát dữ liệu và đơn vị xử lý theo ủy quyền có thể có trách nhiệm khác nhau. Không được viện dẫn nghĩa vụ của **cơ quan quản lý** làm lý do cho doanh nghiệp tự thu mọi thông tin; cũng không mặc định nhà cung cấp được dùng dữ liệu ngoài phạm vi giao việc vì khách hàng có nghĩa vụ báo cáo.

### 3.3. Hoạt động xử lý có thực sự cần để thực hiện nghĩa vụ không?

Đặt câu hỏi: **Nếu không xử lý loại dữ liệu này, có thể tuân thủ bằng cách khác hợp lý, ít xâm phạm quyền riêng tư hơn không?** Việc xử lý không nhất thiết phải là lựa chọn kỹ thuật duy nhất, nhưng phải có mối liên hệ thực tế, hợp lý và tương xứng với việc thực hiện nghĩa vụ.

Ví dụ, nếu nghĩa vụ chỉ yêu cầu tổng hợp số liệu, không nên mặc định gửi danh sách đầy đủ mọi cá nhân. Nếu phải xác định giao dịch cụ thể, có thể cần một số định danh nhất định; vẫn phải xem mức độ chi tiết mà quy định thực sự đòi hỏi.

### 3.4. Dữ liệu, đối tượng, bên nhận và thời gian có vượt nghĩa vụ không?

Phân tách những gì **phải thực hiện** khỏi những gì tổ chức **muốn làm thêm**. Một nghĩa vụ lưu chứng từ không tự cho phép xây hồ sơ quảng cáo. Một yêu cầu báo cáo cho cơ quan có thẩm quyền không tự cho phép chia sẻ dữ liệu đó cho đối tác thương mại.

Hãy giới hạn: loại dữ liệu, nhóm chủ thể, thời điểm thu, mục đích, người được truy cập, nơi gửi, hình thức gửi, thời hạn giữ và điều kiện kết thúc.

### 3.5. Có điều kiện bổ sung đối với dữ liệu hoặc hoạt động này không?

Dữ liệu sức khỏe, sinh trắc học, thông tin tài chính, dữ liệu trẻ em, thông tin về tố tụng hoặc các nhóm dữ liệu khác có thể có quy tắc bổ sung tùy luật. Chuyển dữ liệu xuyên biên giới, chia sẻ nhà cung cấp và lập hồ sơ tự động cũng cần xem xét riêng.

Không suy luận “đã có nghĩa vụ nên mọi điều kiện khác đều được miễn”. Một số hoạt động có thể cần PIA/DPIA, biện pháp bảo mật chuyên biệt, giới hạn chủ thể được xem, hoặc điều kiện trước khi cung cấp dữ liệu.

### 3.6. Có thể chứng minh kết luận và theo dõi thay đổi không?

Ghi rõ **ai xác minh**, nguồn luật phiên bản nào, các giả định, phạm vi dữ liệu được chấp thuận, bằng chứng kiểm tra, ngày bắt đầu/kết thúc và điều kiện kích hoạt rà soát lại. Nếu nghĩa vụ sửa đổi, bãi bỏ, thay đổi phạm vi hoặc không còn áp dụng, hoạt động xử lý phải được đánh giá lại.

| Phép kiểm tra | Dấu hiệu có thể tiếp tục đánh giá | Dấu hiệu phải dừng/làm rõ |
| --- | --- | --- |
| Nguồn luật | Tìm được nguồn áp dụng và mô tả rõ nghĩa vụ | Chỉ có “sếp yêu cầu” hoặc “thông lệ ngành” |
| Chủ thể nghĩa vụ | Nghĩa vụ đặt lên đơn vị/vai trò xử lý tương ứng | Dẫn nghĩa vụ của đơn vị khác |
| Tính cần thiết | Mô tả được vì sao cần trường dữ liệu và không có cách phù hợp ít dữ liệu hơn | Thu toàn bộ vì tiện tổng hợp |
| Phạm vi | Xác định người nhận, mục đích, thời điểm, thời hạn | Có kế hoạch tái dùng dữ liệu cho marketing |
| Điều kiện bổ sung | Đã phân tích các quy định liên quan và điểm mở | Bỏ qua điều kiện dữ liệu đặc thù/chia sẻ |
| Bằng chứng và rà soát | Có người phê duyệt và hồ sơ quyết định | Chỉ được xác nhận miệng, không ai chịu trách nhiệm |

**Quan trọng:** Dấu “đạt” trong bảng **không tự xác nhận tính hợp pháp**. Đó là danh sách câu hỏi để chuẩn bị đánh giá có căn cứ, không thay thế người có thẩm quyền xác định luật áp dụng.

## 4. Phân biệt “tuân thủ nghĩa vụ” với những lý do khác

| Tình huống | Điều cần phân biệt | Cách xử lý đúng |
| --- | --- | --- |
| Doanh nghiệp phải lập/chứng minh chứng từ theo luật thuế hoặc kế toán áp dụng | Có thể có nghĩa vụ pháp lý thật; phạm vi, trường và thời hạn phải xem luật cụ thể | Legal/Finance đối chiếu quy định; Engineering chỉ lưu và cung cấp trường cần |
| Bên bán cam kết trong hợp đồng gửi ưu đãi định kỳ | Cam kết hợp đồng không tự trở thành nghĩa vụ pháp lý theo Điều 6(1)(c) GDPR | Xác định cơ sở/điều kiện phù hợp cho hoạt động marketing, không gắn nhãn “legal obligation” |
| Nội quy công ty yêu cầu giữ toàn bộ log 20 năm | Nội quy tự đặt không chứng minh nghĩa vụ pháp luật | Xác định mục đích thực, tính cần thiết, thời hạn hợp lý và nghĩa vụ áp dụng |
| Cơ quan có thẩm quyền yêu cầu cung cấp dữ liệu | Có thể hợp lệ nếu văn bản, thẩm quyền, phạm vi và thủ tục được xác minh | Kiểm tra yêu cầu, chỉ cung cấp phần cần thiết, ghi bằng chứng |
| Nhà cung cấp cloud yêu cầu gửi thêm dữ liệu khách hàng để hỗ trợ | Mong muốn của nhà cung cấp không phải nghĩa vụ pháp lý của khách hàng | Rà soát hợp đồng xử lý, mục đích, trường, quyền và phương án ít dữ liệu |
| Người dùng đồng ý nhận quảng cáo | Đây là hoạt động mục đích khác, cần điều kiện áp dụng riêng | Tách khỏi việc xử lý chứng từ hoặc báo cáo bắt buộc |
| Nhóm kiểm toán cần đối chiếu giao dịch | Kiểm toán theo luật, theo hợp đồng và theo chính sách nội bộ có phạm vi khác nhau | Xác định nguồn yêu cầu, người nhận, trường cần và biện pháp |
| Phát hiện nguy cơ tức thời đến tính mạng | Có thể thuộc cơ chế bảo vệ lợi ích sống còn/cấp bách, không mặc định là nghĩa vụ pháp lý | Xác định tình huống, căn cứ/ngoại lệ, thẩm quyền và bằng chứng riêng |
| Nhân viên muốn biết lịch sử lương của toàn bộ đồng nghiệp | Không có quyền truy cập chỉ vì đội HR có nghĩa vụ báo cáo | Tách quyền xem theo vai trò, mục đích và người nhận |

**Bài học:** Có nhiều lý do hợp lệ khác nhau để xử lý dữ liệu, nhưng **không nên thay đổi nhãn cơ sở xử lý chỉ để tránh bước xin đồng ý hoặc tránh cho người dùng quyền kiểm soát**. Nhãn phải phản ánh bản chất hoạt động và nguồn pháp luật áp dụng.

## 5. Quy trình xử lý yêu cầu “cần dữ liệu để tuân thủ”

### Bước 1 — Tiếp nhận yêu cầu cùng bằng chứng gốc

Người đề xuất nêu mục đích, bên chịu nghĩa vụ, tình huống kích hoạt và nguồn yêu cầu. Ví dụ: “Cần chuẩn bị dữ liệu giao dịch của giai đoạn X để thực hiện nghĩa vụ chứng từ theo quy định Y”, thay vì “Compliance cần tất cả dữ liệu người dùng”.

**Đầu ra:** phiếu tiếp nhận có mã yêu cầu, chủ sở hữu và mô tả việc phải thực hiện.

### Bước 2 — Xác minh văn bản/thẩm quyền và phạm vi luật áp dụng

Legal/Compliance xác định điều khoản, thời điểm có hiệu lực, chủ thể phải thực hiện, nghĩa vụ cụ thể, ngoại lệ, hạn chót và trường hợp xung đột. Nếu có nhiều quốc gia, phân tích riêng từng phạm vi. Khi nguồn pháp lý chưa rõ, không tự phê duyệt thu hoặc chia sẻ dữ liệu mới.

**Đầu ra:** kết luận pháp lý có điều kiện hoặc danh sách điểm chưa xác minh.

### Bước 3 — Chuyển nghĩa vụ thành hoạt động xử lý cụ thể

Tách các thao tác như lập chứng từ, xác minh giao dịch, lưu hồ sơ, cung cấp theo yêu cầu, báo cáo tổng hợp. Không gộp các hoạt động ấy với phân tích sản phẩm hoặc tiếp thị, kể cả khi dùng cùng một database.

**Đầu ra:** mỗi hoạt động có mã, mục đích, nhóm chủ thể và người chịu trách nhiệm.

### Bước 4 — Chọn tập dữ liệu tối thiểu và cách xử lý tương xứng

Data/Engineering kiểm kê trường hiện có, nguồn, độ chính xác, khả năng nhận diện và nơi lưu; đề xuất cách giảm dữ liệu. Product xác minh nhu cầu nghiệp vụ; Legal/Privacy đối chiếu yêu cầu văn bản; Security đánh giá rủi ro truy cập và truyền.

**Đầu ra:** ma trận “yêu cầu → dữ liệu → lý do cần → phương án khác → quyết định”.

### Bước 5 — Đánh giá điều kiện và giới hạn bổ sung

Xem quyền của chủ thể, minh bạch, dữ liệu nhạy cảm, người được yêu cầu, hợp đồng nhà cung cấp, chuyển dữ liệu ra ngoài biên giới và PIA/DPIA khi phù hợp. Xác định trách nhiệm của bên kiểm soát và bên xử lý theo luật áp dụng.

**Đầu ra:** danh sách điều kiện bắt buộc, người hoàn thành và các hoạt động chưa thể triển khai.

### Bước 6 — Thiết kế và kiểm thử đường xử lý có kiểm soát

Áp dụng phân quyền, kiểm tra thẩm quyền của người yêu cầu, giới hạn trường xuất, mã hóa/kênh truyền thích hợp, kiểm tra log, retention, giới hạn xem dữ liệu và quy trình ứng phó sự cố. Test cả **trường không được phép xuất** và truy cập trái vai trò.

**Đầu ra:** hợp đồng dữ liệu, quy trình thao tác, ca kiểm thử và bằng chứng đã kiểm chứng.

### Bước 7 — Phê duyệt, thực hiện và lưu bằng chứng tối thiểu

Người có thẩm quyền xác nhận điều kiện; Operations thực hiện trong phạm vi được duyệt; kiểm tra phản hồi từ bên nhận và trạng thái xử lý. Nhật ký quyết định ghi lý do, người thực hiện, loại dữ liệu đã sử dụng và đường liên kết bằng chứng, không sao chép thêm toàn bộ dữ liệu cá nhân vào hồ sơ kiểm toán.

**Đầu ra:** quyết định, kết quả thực hiện và audit trail tối thiểu.

### Bước 8 — Rà soát nghĩa vụ, thời hạn và kết thúc xử lý

Đặt ngày review; khi hết thời hạn hoặc nghĩa vụ chấm dứt, đánh giá dữ liệu nào cần xóa/ẩn danh, dữ liệu nào tiếp tục giữ theo nghĩa vụ độc lập, và cách hạn chế sử dụng dữ liệu tồn đọng. Bắt buộc rà soát lại khi luật, hoạt động, trường dữ liệu, bên nhận hoặc thời hạn thay đổi.

~~~mermaid
flowchart TD
    A["Yêu cầu xử lý vì nghĩa vụ"] --> B["Legal/Compliance xác minh<br/>nguồn, hiệu lực, thẩm quyền"]
    B --> C{"Có nghĩa vụ áp dụng<br/>và mục đích rõ?"}
    C -->|"Chưa"| D["Làm rõ/điều chỉnh yêu cầu;<br/>không mở luồng xử lý mới"]
    C -->|"Có"| E["Data/Product chọn dữ liệu<br/>cần thiết, phương án ít dữ liệu"]
    E --> F["Privacy/Security xem xét<br/>điều kiện và rủi ro"]
    F --> G{"Đủ điều kiện<br/>để triển khai?"}
    G -->|"Chưa"| D
    G -->|"Có"| H["Engineering thiết kế<br/>giới hạn và kiểm thử"]
    H --> I["Phê duyệt, xử lý,<br/>ghi bằng chứng tối thiểu"]
    I --> J["Retention / quyền chủ thể<br/>và rà soát khi luật thay đổi"]
    J -->|"Thay đổi nghĩa vụ"| B
~~~

## 6. Mẫu hồ sơ “nghĩa vụ – hoạt động – dữ liệu”

Một **legal-obligation register** có thể là phần mở rộng của purpose register/data inventory, không cần một hệ thống riêng nếu thông tin đã được quản trị đầy đủ. Mỗi bản ghi cần đủ chi tiết để người khác biết **tại sao dữ liệu được xử lý và giới hạn ở đâu**.

| Trường | Cần ghi |
| --- | --- |
| **Obligation ID** | Mã tham chiếu ổn định; liên kết tài liệu pháp lý và các hoạt động liên quan |
| **Jurisdiction và legal source** | Quốc gia/chế độ pháp lý, văn bản và điều khoản, phiên bản, ngày hiệu lực |
| **Bên chịu nghĩa vụ** | Pháp nhân, bộ phận, vai trò kiểm soát/xử lý chịu trách nhiệm |
| **Trigger và thời hạn** | Khi nào nghĩa vụ phát sinh, hạn thực hiện, khi nào chấm dứt |
| **Mục đích và thao tác** | Thu, tạo, xác minh, lưu, cung cấp/báo cáo hay xóa dữ liệu để thực hiện nghĩa vụ nào |
| **Nhóm chủ thể** | Khách hàng, người nhận, nhân viên, người được nêu trong hồ sơ, v.v. |
| **Data minimization** | Trường thực sự cần, độ chính xác, lựa chọn thay thế, dữ liệu loại bỏ |
| **Nguồn và bên nhận** | Hệ thống, nhà cung cấp, cơ quan nhận, kênh chuyển, người được phép truy cập |
| **Cơ chế/căn cứ** | GDPR 6(1)(c) nếu áp dụng, hoặc trường hợp/điều kiện theo luật Việt Nam và quy định chuyên ngành |
| **Minh bạch và quyền** | Cách thông tin, xử lý yêu cầu, ngoại lệ được áp dụng có căn cứ |
| **Retention** | Điểm bắt đầu tính, thời hạn theo nguồn nghĩa vụ, ngoại lệ và hành động hết hạn |
| **Rủi ro và biện pháp** | Các nguy cơ với cá nhân, biện pháp kỹ thuật, yêu cầu đánh giá tác động |
| **Approval và review** | Người xác minh, quyết định, ngày đánh giá lại, thay đổi kích hoạt review |

### 6.1. Mẫu YAML minh họa

Các trường **chỉ mang tính cấu trúc và giả định**, không khẳng định một ngành hoặc tổ chức cụ thể có nghĩa vụ như dưới đây. Không nhập dữ liệu cá nhân thật hay nội dung bí mật vào mẫu hồ sơ học tập.

~~~yaml
obligation_id: "OBL-ACCOUNTING-001"
title: "Lưu chứng từ nghiệp vụ thuộc phạm vi quy định áp dụng"
jurisdiction: "<quoc_gia_va_che_do>"
legal_source:
  instrument: "<ten_van_ban>"
  provision: "<dieu_khoan_da_xac_minh>"
  effective_on: "<ngay_hieu_luc>"
  review_status: "pending_legal_verification"
obligated_entity: "<phap_nhan_hoac_vai_tro>"
trigger: "<su_kien_phat_sinh_nghia_vu>"
purpose: "Lập và lưu hồ sơ để thực hiện nghĩa vụ đã xác định"
operations:
  - "create_required_record"
  - "retain_required_record"
  - "provide_when_validly_requested"
subject_groups:
  - "Nguoi_mua"
  - "Nguoi_nhan_lien_quan_neu_co"
field_decisions:
  - field: "<truong_can_thiet>"
    necessity: "<yeu_cau_doi_chieu>"
    less_intrusive_option: "<phuong_an_da_xem_xet>"
    status: "pending"
  - field: "<truong_khong_can>"
    necessity: "not_justified_for_this_obligation"
    status: "exclude"
systems:
  - "<he_thong_luu_chung_tu>"
  - "<ban_sao_va_he_thong_phu>"
recipients:
  - name: "<co_quan_hoac_doi_tac_hop_le>"
    verified_authority_and_scope: false
privacy_conditions:
  applicable_framework: "<ket_luan_legal_privacy>"
  consent_exemption_or_lawful_basis: "pending_verification"
  notice: "<kenh_va_noi_dung_can_xac_minh>"
  request_handling: "<quy_trinh_quyen_chu_the>"
retention:
  start_event: "<moc_tinh>"
  period: "pending_legal_verification"
  restricted_use_after_primary_purpose: true
  deletion_after_expiry: "<quy_trinh_da_duoc_duyet>"
security_controls:
  - "least_privilege"
  - "approved_recipient_and_channel"
  - "field_allowlist"
  - "minimal_audit_record"
evidence:
  legal_review: "<link_noi_bo>"
  data_flow: "<link_noi_bo>"
  technical_tests: "<link_noi_bo>"
approvals:
  legal_privacy: "pending"
  process_owner: "pending"
review_triggers:
  - "law_amended_or_repealed"
  - "new_processing_purpose"
  - "new_data_field_or_recipient"
  - "retention_change"
~~~

### 6.2. Quy tắc ghi bằng chứng

Không chỉ ghi “tuân thủ Luật XYZ”. Cần ghi **điều khoản, nghĩa vụ, dữ liệu và mối liên hệ cần thiết**. Những mục chưa xác minh được thể hiện bằng trạng thái pending, tên đầu mối và hạn xử lý, thay vì một khẳng định pháp lý không có người chịu trách nhiệm.

Giữ đường dẫn đến bản gốc/hồ sơ nội bộ được phân quyền. Nếu hồ sơ pháp lý liên quan bí mật điều tra, tài liệu khách hàng hoặc số định danh nhạy cảm, cần giới hạn khả năng đọc ngay từ danh mục; inventory thường chỉ cần metadata và vị trí có kiểm soát.

## 7. Tình huống A: hóa đơn và việc dùng dữ liệu cho tiếp thị

**Giả định:** Một sàn thương mại điện tử bán hàng và phải lập/lưu chứng từ theo những quy định thuế, kế toán thực tế áp dụng cho doanh nghiệp. Người mua cung cấp thông tin giao dịch. Nhóm Product đồng thời muốn dùng toàn bộ dữ liệu chứng từ để tạo hồ sơ ưu đãi cá nhân hóa.

### 7.1. Tách các hoạt động xử lý

| Mã mục đích | Hoạt động | Điều phải xác minh | Không được tự suy ra |
| --- | --- | --- | --- |
| **P-ORDER** | Nhận và thực hiện đơn hàng | Điều kiện xử lý giao dịch, dữ liệu cần cho việc cung cấp dịch vụ | Không có nghĩa được chia sẻ với mọi đối tác |
| **P-INVOICE** | Lập, lưu và cung cấp chứng từ khi luật yêu cầu | Văn bản áp dụng, trường bắt buộc, chủ thể nghĩa vụ, thời hạn | Không có nghĩa được giữ mọi trường trên đơn hàng |
| **P-SUPPORT** | Tra cứu chứng từ để giải quyết yêu cầu hợp lệ | Nhân viên nào cần xem, nội dung nào cần xử lý | Không tự cho mọi nhân viên tải toàn bộ hồ sơ |
| **P-ANALYTICS** | Đếm số đơn, doanh thu, phân nhóm tổng hợp | Có cần dữ liệu cá nhân hay có thể tổng hợp | Không tự dùng từng bản ghi định danh |
| **P-MARKETING** | Gợi ý, quảng cáo cá nhân hóa | Mục đích và điều kiện xử lý riêng, nguồn, thời gian, quyền | Không tự hợp thức hóa bằng P-INVOICE |

**Điểm ra quyết định:** Legal/Finance tra cứu yêu cầu chứng từ chính xác. Nếu văn bản yêu cầu một loại thông tin, chỉ sử dụng thông tin phù hợp để thực hiện nghĩa vụ đó. Không vì trường địa chỉ giao hàng có trong đơn mà mặc định phải chép mọi chi tiết địa chỉ vào kho hóa đơn.

### 7.2. Bản đồ luồng dữ liệu

~~~mermaid
flowchart LR
    U["Khách đặt hàng"] --> O["Hệ thống đơn hàng"]
    O --> I["Dịch vụ lập chứng từ<br/>trường được phép"]
    I --> R[("Kho chứng từ<br/>retention theo luật")]
    I --> X["Kênh cung cấp hợp lệ<br/>nếu có yêu cầu"]
    O --> A["Kho số liệu tổng hợp"]
    O -.-> M["Marketing: mục đích<br/>cần review riêng"]
    R --> D["Xử lý hết hạn<br/>và ngoại lệ có căn cứ"]
~~~

Nhánh nét đứt nhắc rằng **Marketing chưa được phép sử dụng chỉ vì có dữ liệu đơn hàng**. Nếu dự án muốn triển khai, phải mô tả hoạt động mới, xác minh điều kiện áp dụng và đánh giá rủi ro riêng.

### 7.3. Trường dữ liệu theo nghĩa vụ, không theo thuận tiện

Một mẫu thảo luận về trường cần/không cần:

| Nhóm trường | Có thể liên quan đến nghĩa vụ chứng từ? | Cần xác minh gì? |
| --- | --- | --- |
| Mã giao dịch/chứng từ, ngày, giá trị, đối tượng giao dịch | Có thể | Đối chiếu quy định áp dụng, định dạng, độ chính xác |
| Thông tin nhận diện bên mua/bán | Có thể trong một số trường hợp | Loại đối tượng và loại chứng từ; trường cụ thể nào bắt buộc |
| Địa chỉ giao hàng chi tiết | Không mặc định | Có thực sự thuộc thành phần bắt buộc của chứng từ không? |
| Sở thích, lịch sử nhấp chuột, điểm quảng cáo | Không phục vụ trực tiếp nghĩa vụ chứng từ mẫu | Loại khỏi luồng P-INVOICE, không “thu dự phòng” |
| IP, thiết bị, hành vi truy cập | Không mặc định | Nếu cần cho an ninh/chống gian lận, đánh giá mục đích và điều kiện khác |

**Không tự đặt thời hạn “5 năm” hay “10 năm”** nếu chưa xác định đúng loại chứng từ, pháp nhân, quy định thời điểm đó và cách tính. Hồ sơ phải ghi văn bản, mốc bắt đầu, thời hạn đã xác minh, phương án xử lý khi hết hạn và những ngoại lệ còn áp dụng.

### 7.4. Nếu người mua yêu cầu xóa tài khoản

Tổ chức không nên trả lời một trong hai cực đoan: **“Mọi dữ liệu đều phải giữ vì luật”** hoặc **“Đã xóa tài khoản thì mọi chứng từ lập tức biến mất”**.

Hãy tách: dữ liệu chỉ phục vụ trải nghiệm tài khoản nếu đủ điều kiện xóa thì xử lý theo quy trình; chứng từ còn thuộc nghĩa vụ giữ hợp lệ thì xem xét tiếp tục lưu **đúng phạm vi và mục đích bắt buộc**, hạn chế truy cập và giải thích phù hợp; dữ liệu tiếp thị liên quan phải xét cơ chế quyền và điều kiện xử lý riêng. Khi hết nghĩa vụ, đánh giá việc xóa/ẩn danh và các bản sao liên quan.

## 8. Tình huống B: yêu cầu cung cấp dữ liệu của cơ quan có thẩm quyền

Nhóm chăm sóc khách hàng nhận một email tự xưng là “cơ quan chức năng”, yêu cầu xuất toàn bộ tên, email, địa chỉ và lịch sử mua hàng của một nhóm tài khoản. Người gửi yêu cầu phản hồi khẩn trong ngày và cung cấp một địa chỉ nhận thư cá nhân.

**Không coi một email có tên cơ quan là bằng chứng đủ.** Quy trình hợp lý là chuyển đến bộ phận có trách nhiệm và kiểm tra:

1. **Danh tính và thẩm quyền:** Cơ quan/người ký có thật và có quyền yêu cầu loại dữ liệu này trong vụ việc hoặc hoạt động nào?
2. **Cơ sở và hình thức:** Yêu cầu dựa trên văn bản hoặc điều khoản nào; hình thức và cách thức gửi có hợp lệ theo quy định không?
3. **Đối tượng, giai đoạn và phạm vi:** Yêu cầu nêu những cá nhân/giao dịch nào, mốc thời gian nào, trường dữ liệu nào? Có thể thu hẹp để đáp ứng nghĩa vụ mà không chuyển dữ liệu thừa không?
4. **Cách thực hiện:** Đường truyền, mã hóa, xác minh bên nhận, người phê duyệt, thời hạn và cách xác nhận đã nhận dữ liệu.
5. **Thông tin cho cá nhân:** Có nghĩa vụ thông báo, quyền hoặc giới hạn thông báo theo quy định và bối cảnh cụ thể không?
6. **Lưu bằng chứng:** Ghi mã yêu cầu, kết quả xác minh, người duyệt, bản kê loại dữ liệu đã gửi, thời điểm và kênh, với mức tối thiểu cần thiết.

Nếu có xung đột về tính hợp lệ, phạm vi hoặc tình huống đặc biệt, **tạm dừng việc chia sẻ ngoài quy trình và chuyển Legal/Compliance/đầu mối được phân quyền**, chứ không tự gửi dữ liệu theo áp lực thời gian. Trong trường hợp có lệnh hợp lệ yêu cầu phản hồi khẩn, phải kích hoạt quy trình khẩn được phê duyệt, không trì hoãn tùy tiện.

### Ma trận trách nhiệm minh họa

| Bước | Đầu mối | Bằng chứng |
| --- | --- | --- |
| Tiếp nhận yêu cầu | Support/Legal intake | Mã vụ việc, văn bản/kênh gốc |
| Xác minh thẩm quyền và cơ sở | Legal/Compliance | Nguồn luật, phạm vi, hình thức |
| Tìm dữ liệu liên quan | Engineering/Data | Danh mục dataset, kết quả truy vấn được kiểm soát |
| Giới hạn xuất và kiểm tra nội dung | Legal + Data owner + Security | Field allowlist, người nhận, phạm vi |
| Chuyển qua kênh an toàn | Security/Operations được phân quyền | Biên bản thực hiện và xác nhận |
| Ghi hồ sơ và retention | Legal/Privacy + chủ hồ sơ | Ngày review, giới hạn truy cập, xử lý hết hạn |

**Nhầm lẫn cần tránh:** Cơ quan nhà nước hoạt động theo quyền hạn của họ không đồng nghĩa mọi doanh nghiệp trở thành cơ quan nhà nước; nghĩa vụ xử lý của doanh nghiệp, nếu có, cần được xác định riêng từ quy định và yêu cầu hợp lệ.

## 9. Tình huống C: nhân sự và báo cáo theo luật

Một công ty xử lý dữ liệu nhân viên để thực hiện các nghĩa vụ báo cáo, chứng từ, quản lý lao động hoặc các nghĩa vụ khác theo luật thực tế áp dụng. Cùng lúc, quản lý muốn dùng dữ liệu đó để lập bảng xếp hạng năng suất công khai nội bộ.

| Hoạt động | Tính chất phải xem xét | Giới hạn Privacy by Design |
| --- | --- | --- |
| Chuẩn bị và lưu thông tin cần cho khai báo/báo cáo bắt buộc | Cần xác định điều khoản, dữ liệu và đối tượng phải báo cáo | Chỉ trường được yêu cầu, quyền truy cập và thời hạn có căn cứ |
| Lưu chứng từ liên quan theo nghĩa vụ | Cần xem loại hồ sơ và thời hạn tương ứng | Kiểm soát bản sao, truy cập theo nhiệm vụ, hết hạn |
| Báo cáo tổng hợp cho lãnh đạo | Có thể là mục đích nội bộ khác | Ưu tiên tổng hợp, phân quyền và tránh tái nhận dạng |
| Lập hồ sơ giám sát, chấm điểm nhân viên | Không tự thuộc nghĩa vụ báo cáo | Mục đích riêng, điều kiện, tính tương xứng, minh bạch và rủi ro |
| Đưa thông tin lên dashboard toàn công ty | Không mặc định cần để tuân thủ | Thu hẹp đối tượng đọc hoặc dùng dữ liệu tổng hợp nếu phù hợp |

Dữ liệu nhân viên thường có quan hệ quyền lực không cân bằng; sự “đồng ý” hoặc một điều khoản trong quy chế lao động không tự giải quyết toàn bộ vấn đề. Hãy xem luật lao động, bảo vệ dữ liệu, quy định chuyên ngành và nghĩa vụ thực tế thay vì gắn một căn cứ chung cho mọi luồng HR.

## 10. Thực thi giới hạn trong phần mềm

### 10.1. Một nghĩa vụ, một phạm vi xử lý có thể kiểm chứng

Cấu trúc dữ liệu nên liên kết:

**obligation_id → purpose_id → dataset_ids → approved_fields → approved_recipients → retention_policy → controls/tests**.

Liên kết không nhất thiết nằm trong cùng một database. Data inventory giữ metadata về tập dữ liệu; purpose/obligation register ghi mục đích và nguồn pháp lý; chính sách phân quyền triển khai quyền thật; nhật ký kiểm toán ghi hoạt động đã thực hiện. Việc gắn nhãn nghĩa vụ **không tự thực thi kiểm soát**.

### 10.2. Giới hạn trường khi xuất dữ liệu

Một ví dụ giả mã minh họa tư duy allowlist:

~~~pseudo
function prepareLegallyRequiredExport(request):
    case = verifyLegalRequestAndAuthority(request)
    if not case.valid:
        return denyAndEscalate()

    obligation = loadApprovedObligation(case.obligationId)
    if obligation.missing or obligation.reviewExpired:
        return denyAndEscalate()

    scope = intersect(
        case.allowedSubjectsAndDates,
        obligation.allowedSubjectsAndDates
    )
    fields = intersect(
        case.requestedFields,
        obligation.approvedFields
    )
    if scope.empty or fields.empty:
        return denyAndEscalate()

    data = queryAuthorizedDatasets(scope, fields)
    data = applyAdditionalLegalChecksAndThirdPartyProtections(data)
    transferThroughApprovedChannel(data, case.verifiedRecipient)
    auditMinimalMetadata(case.id, obligation.id, scope, fields)
    return completed
~~~

Đây chỉ là **giả mã định hướng thiết kế**. Kiểm tra thẩm quyền, cách diễn giải văn bản, cơ chế xác thực, giải quyết lỗi, quản lý khóa, yêu cầu bảo mật và các ngoại lệ phải được triển khai theo quy trình thực đã được phê duyệt. Không dùng một chuỗi trạng thái “legal=true” từ client làm bằng chứng được phép xuất dữ liệu.

### 10.3. Ngăn sử dụng cho mục đích thứ cấp

Nếu kho chứng từ phục vụ mục đích bắt buộc, job marketing không nên có quyền mặc định đọc dữ liệu ở đó. Thiết kế có thể sử dụng tách luồng dữ liệu, bảng tổng hợp, quyền truy cập theo vai trò/thuộc tính và kiểm tra chính sách ở API/warehouse. Tránh sao chép nguyên bản ghi từ kho chứng từ sang nơi phân tích vì thuận tiện; mỗi mục đích mới cần được rà soát trước.

### 10.4. Tối thiểu hóa log và dữ liệu test

Khi truy cập/xuất dữ liệu, audit trail nên ghi điều đủ để điều tra **ai, lúc nào, theo yêu cầu nào, phạm vi nào, kết quả ra sao**, mà không tự động tạo thêm bản sao đầy đủ của dữ liệu đã xuất. Không ghi token, mật khẩu hoặc dữ liệu nhạy cảm vào log dùng chung. Môi trường dev/test ưu tiên dữ liệu giả lập hoặc đã được xử lý theo biện pháp phù hợp.

### 10.5. Giám sát nghĩa vụ thay đổi

Gắn đầu mối theo dõi văn bản pháp lý; thay đổi luật hoặc phạm vi nghĩa vụ phải tạo ticket cập nhật field allowlist, retention, thông báo, luồng nhà cung cấp, tài liệu và kiểm thử. Một trường từng cần theo nghĩa vụ cũ không mặc định cần mãi mãi.

## 11. Minh bạch và quyền của chủ thể dữ liệu

**Không yêu cầu sự đồng ý** trong một trường hợp được luật cho phép **không có nghĩa cá nhân mất mọi quyền** hoặc tổ chức được xử lý âm thầm không giới hạn.

### 11.1. Cần thông tin về điều gì?

Tùy chế độ pháp lý, thông báo có thể cần xác định đơn vị xử lý, loại dữ liệu, mục đích, cơ sở/điều kiện, bên nhận, thời gian lưu, quyền và cách liên hệ. Khi có hạn chế thông báo hợp pháp (ví dụ trong một số hoạt động tố tụng), đầu mối pháp lý phải xác minh **điều kiện và phạm vi hạn chế**, không tự áp dụng cho mọi trường hợp.

Một câu thông báo mẫu để minh họa cấu trúc, chưa phải văn bản sử dụng trực tiếp:

> “Chúng tôi xử lý một số thông tin trên chứng từ giao dịch trong phạm vi cần thiết để thực hiện những nghĩa vụ lưu trữ và cung cấp chứng từ theo quy định áp dụng. Thông tin chỉ được truy cập hoặc cung cấp cho các bên có thẩm quyền trong phạm vi phù hợp và được giữ theo thời hạn phải tuân thủ. Các hoạt động xử lý cho mục đích khác được mô tả riêng.”

Trong sản phẩm thật, câu này phải được bổ sung bằng **nghĩa vụ cụ thể, loại dữ liệu, bên nhận, thời hạn và các nội dung bắt buộc**, không dùng như một câu bao trùm để tránh minh bạch.

### 11.2. Nếu cá nhân rút lại đồng ý thì sao?

Không xử lý mọi yêu cầu theo lệnh “xóa toàn bộ”. Cần phân biệt:

- **Hoạt động dựa trên đồng ý:** đánh giá yêu cầu rút đồng ý và hệ quả theo quy định áp dụng.
- **Hoạt động dựa trên nghĩa vụ pháp lý đủ điều kiện:** đánh giá liệu nghĩa vụ thực sự yêu cầu tiếp tục xử lý, phạm vi và thời hạn nào; không khẳng định phải xóa hoặc phải giữ toàn bộ dữ liệu.
- **Hoạt động có mục đích riêng như quảng cáo:** phải đánh giá/cập nhật trạng thái xử lý theo căn cứ và quyền tương ứng; không dựa vào nghĩa vụ giữ chứng từ để tiếp tục quảng cáo.

Trong GDPR, quyền xóa có các điều kiện và ngoại lệ; ví dụ Điều 17(3)(b) liên quan xử lý cần thiết để thực hiện nghĩa vụ pháp lý, nhưng **không phải miễn trừ chung** đối với mọi dữ liệu trong tài khoản. Quyền tiếp cận, sửa thông tin và các quyền khác vẫn phải được đánh giá theo điều khoản áp dụng. Ở Việt Nam, việc xử lý không cần đồng ý theo Điều 19 và việc thực hiện/ngoại lệ quyền của chủ thể phải được đánh giá theo Luật 91/2025/QH15 và văn bản liên quan, không sao chép máy móc quy tắc GDPR.

### 11.3. Giữ dữ liệu bắt buộc nhưng giới hạn truy cập

Đôi khi vẫn phải giữ một phần chứng từ sau khi người dùng đóng tài khoản. Khi đó, nên tách dữ liệu phục vụ nghĩa vụ khỏi hồ sơ phục vụ trải nghiệm/tiếp thị; tắt quyền sử dụng ngoài phạm vi; xác định ngày hết hạn; kiểm soát bản sao; và giải thích quyết định với người yêu cầu theo cách phù hợp.

### 11.4. Phản hồi có căn cứ và có thể kiểm tra

Thay vì “Không thể xóa vì luật”, một hồ sơ xử lý yêu cầu cần ghi:

1. Phần dữ liệu nào được giữ và vì mục đích gì.
2. Căn cứ/điều kiện và thời hạn cần xác minh; ai chịu trách nhiệm đánh giá.
3. Những phần có thể được chỉnh sửa, xóa hoặc hạn chế theo quyền áp dụng.
4. Biện pháp giới hạn truy cập và sử dụng trong thời gian tiếp tục giữ.
5. Cách thông tin quyết định và kênh tiếp nhận thắc mắc theo quy trình.

## 12. Retention, legal hold và kết thúc nghĩa vụ

Một sai lầm phổ biến là coi “bắt buộc lưu một số chứng từ” thành “giữ mọi dữ liệu liên quan vô thời hạn”. **Retention phải được gắn với nghĩa vụ, loại hồ sơ và mốc tính cụ thể**.

| Câu hỏi | Điều cần ghi trong thiết kế |
| --- | --- |
| Vì sao phải giữ? | Nguồn nghĩa vụ, điều khoản, loại hồ sơ thuộc phạm vi |
| Giữ những gì? | Trường và bản ghi cần thiết, loại bỏ trường thừa |
| Bắt đầu tính từ đâu? | Sự kiện được văn bản/điều kiện áp dụng xác định |
| Đến khi nào? | Thời hạn đã xác minh, các ngoại lệ và tình huống kéo dài hợp lệ |
| Ai được xem? | Vai trò cần thiết, phê duyệt xuất, log truy cập tối thiểu |
| Dữ liệu còn ở đâu? | Kho chính, index, cache, export, backup, nhà cung cấp |
| Hết hạn xử lý thế nào? | Xóa, hủy hoặc biện pháp phù hợp; kiểm thử và bằng chứng |
| Khi có tranh chấp/lệnh giữ dữ liệu? | Cơ chế legal hold được xác minh, phạm vi, phê duyệt và điểm kết thúc |

**Legal hold** là cách gọi vận hành cho việc tạm dừng xóa một phạm vi dữ liệu khi có căn cứ hợp lệ cần bảo toàn chứng cứ hoặc phục vụ hoạt động pháp lý. Không mặc định mọi tranh chấp hay cuộc kiểm toán đều cho phép giữ tất cả dữ liệu vô thời hạn. Legal/Compliance phải ghi căn cứ, người phê duyệt, tập dữ liệu, thời điểm bắt đầu, kỳ rà soát và điều kiện gỡ hold.

### Ví dụ hai mục đích cùng dùng email

Hệ thống có email phục vụ **gửi bản tin** và email xuất hiện trong **chứng từ giao dịch**. Khi người dùng yêu cầu dừng bản tin, nhóm có thể phải dừng xử lý cho mục đích marketing theo điều kiện áp dụng; nhưng phần email trong hồ sơ chứng từ có thể cần được giữ đúng nghĩa vụ đã xác minh. Không sao chép dữ liệu của kho chứng từ để tiếp tục chiến dịch quảng cáo, và không xóa mù toàn bộ hồ sơ nếu gây vi phạm nghĩa vụ lưu giữ hợp lệ.

### Bản sao lưu và khôi phục

Nếu không thể xóa chọn lọc ngay ở backup, cần có chính sách bảo vệ, vòng quay, hạn chế truy cập và phương án tránh **tái kích hoạt dữ liệu đã được xóa hợp lệ** sau khi khôi phục. Không tự khẳng định “backup sẽ hết hạn sau 30 ngày” nếu lịch thực tế chưa được kiểm tra. Những bản sao ở nhà cung cấp phải nằm trong phạm vi rà soát.

## 13. Chia sẻ dữ liệu để thực hiện nghĩa vụ: kiểm soát từng bên nhận

Nghĩa vụ báo cáo có thể dẫn đến việc cung cấp dữ liệu cho cơ quan có thẩm quyền, nhưng **không đồng nghĩa mọi nhà cung cấp hoặc đối tác đều được nhận toàn bộ dữ liệu**. Khi có bên nhận, phải xác định:

- **Ai nhận:** pháp nhân/cơ quan, đầu mối và quyền nhận đã xác minh.
- **Vì sao nhận:** nghĩa vụ hoặc hoạt động xử lý cụ thể; không gộp với mục đích phụ.
- **Nhận những gì:** trường, đối tượng, thời gian và định dạng cần thiết.
- **Nhận bằng cách nào:** kênh, xác thực, phân quyền, mã hóa và kiểm tra lỗi phù hợp.
- **Dùng và giữ bao lâu:** phạm vi sử dụng, điều kiện quản trị nhà cung cấp, nghĩa vụ riêng của bên nhận.
- **Ai chấp thuận:** đầu mối có thẩm quyền và bằng chứng.

Một bên xử lý kỹ thuật theo hợp đồng có thể trợ giúp tổ chức hoàn thành nghĩa vụ, nhưng không vì thế có quyền tự sử dụng dữ liệu để huấn luyện mô hình hoặc tiếp thị. Nếu có chuyển dữ liệu ra nước ngoài hoặc xử lý bởi bên thứ ba, cần xem yêu cầu bổ sung của khung áp dụng. Phải phân biệt **cung cấp cho cơ quan có thẩm quyền** với **dịch vụ do nhà thầu xử lý thay mặt**.

## 14. Rủi ro với cá nhân và đánh giá tác động

Ngay cả khi nghĩa vụ xử lý được xác minh, vẫn có rủi ro đối với con người:

| Rủi ro | Tác động với chủ thể | Biện pháp cần cân nhắc |
| --- | --- | --- |
| Thu dữ liệu vượt điều khoản | Tăng lượng thông tin bị lộ, xử lý ngoài kỳ vọng | Ma trận điều khoản–trường, allowlist API/export |
| Giữ quá lâu hoặc không biết thời hạn | Dữ liệu tiếp tục tồn tại dù nghĩa vụ đã kết thúc | Retention register, job hết hạn, owner rà soát |
| Tiết lộ sai bên nhận | Mất riêng tư, khó khắc phục sau khi đã chuyển | Xác minh thẩm quyền, kênh an toàn, kiểm tra hai người khi cần |
| Gộp dữ liệu bắt buộc với marketing | Tái sử dụng ngoài mục đích, suy luận hành vi | Tách quyền/mục đích, kiểm soát luồng, audit truy cập |
| Dữ liệu không chính xác trong hồ sơ bắt buộc | Cá nhân chịu hệ quả từ báo cáo sai | Kiểm soát chất lượng và cơ chế chỉnh sửa/bổ sung phù hợp |
| Không minh bạch về dữ liệu giữ lại | Người dùng tưởng đã xóa nhưng vẫn còn hồ sơ | Thông báo và phản hồi quyền theo luật áp dụng |
| Thu/đưa dữ liệu nhạy cảm quá mức | Rủi ro cao về danh dự, sức khỏe, tài chính hoặc cơ hội | Đánh giá điều kiện bổ sung, giảm dữ liệu và giới hạn quyền |
| Quá tin vào một văn bản đã cũ | Lưu hoặc chia sẻ theo quy định không còn hiệu lực | Người phụ trách theo dõi luật, lịch review và change management |

**Đánh giá tác động quyền riêng tư (PIA/DPIA)** khi thích hợp phải xem xét tính cần thiết, tương xứng, nhóm người bị ảnh hưởng, rủi ro và biện pháp. Một kết luận rằng “có nghĩa vụ pháp lý” **không tự kết luận rủi ro thấp**. Khi dữ liệu nhạy cảm, số lượng lớn, giám sát hoặc chia sẻ phức tạp, cần xem tiêu chí đánh giá chuyên sâu theo chế độ áp dụng.

## 15. Phối hợp Product, Legal/Privacy, Security và Engineering

| Vai trò | Trách nhiệm chính | Bằng chứng bàn giao |
| --- | --- | --- |
| **Legal/Privacy/Compliance** | Xác minh nguồn nghĩa vụ, chế độ áp dụng, điều kiện, ngoại lệ, quyền chủ thể và trường hợp phải đánh giá tác động | Legal memo/decision log, điều khoản, việc cần thực hiện |
| **Product/Business/Finance/HR** | Mô tả kết quả nghiệp vụ, thời điểm phát sinh, đầu mối và dữ liệu đã có | Quy trình nghiệp vụ, danh sách nghĩa vụ và nhu cầu thực |
| **Engineering/Data** | Xác minh trường, nguồn, schema, luồng, nơi lưu, hệ thống phụ và khả năng xử lý hết hạn | Data inventory, data map, phương án triển khai và test |
| **Security** | Kiểm soát quyền, kênh chuyển, audit tối thiểu, quản lý nhà cung cấp và ứng phó sự cố | Security review, phân quyền, giám sát và bằng chứng |
| **Operations/SRE** | Vận hành truyền dữ liệu, lưu chứng từ, backup, xóa và khôi phục | Runbook, log vận hành tối thiểu, trạng thái job |
| **Support/QA** | Tiếp nhận yêu cầu, kiểm thử trường xuất và quyền chủ thể, bảo vệ dữ liệu người khác | Ca kiểm thử, biên bản xử lý và điểm mở |

**Quy tắc bất đồng:** Nếu nhóm nghiệp vụ muốn thu toàn bộ vì “phòng kiểm toán”, Legal chưa xác minh nguồn yêu cầu, còn Security nói có thể mã hóa an toàn, nhóm không nên xem mã hóa như lý do đủ. Hãy giới hạn yêu cầu, làm rõ điều khoản, thử phương án ít dữ liệu hơn và chỉ mở hoạt động sau khi đủ điều kiện theo quy trình được phê duyệt.

## 16. Kiểm thử chấp nhận và bằng chứng cần giữ

| Ca kiểm thử | Kết quả mong đợi |
| --- | --- |
| Yêu cầu báo cáo hợp lệ với đúng phạm vi | Chỉ bản ghi, trường và giai đoạn đã được phê duyệt đi ra |
| Yêu cầu thêm trường không thuộc nghĩa vụ | Từ chối hoặc chuyển review; không tự mở rộng export |
| Tài khoản nghiệp vụ không có quyền thực hiện export | Không được đọc hoặc tải dữ liệu ngoài nhiệm vụ |
| Thay người nhận bằng địa chỉ lạ | Chặn truyền hoặc yêu cầu xác minh bên nhận theo quy trình |
| Nghĩa vụ hết hạn và không có ngoại lệ | Job xử lý hết hạn; kiểm tra nơi lưu liên quan |
| Có legal hold được xác minh | Tạm dừng xóa đúng phạm vi; các bản ghi khác không bị giữ vô hạn |
| Người dùng yêu cầu xóa tài khoản | Tách dữ liệu cần giữ theo nghĩa vụ và dữ liệu có thể xử lý khác theo điều kiện |
| Thay đổi luật hoặc yêu cầu cơ quan | Tạo review, cập nhật hồ sơ, schema, retention và ca kiểm thử trước khi mở luồng mới |
| SDK hoặc log vô tình thu thêm dữ liệu | Phát hiện drift và xử lý trước phát hành/đưa ra biện pháp khắc phục |

Test nên dùng **dữ liệu giả lập**, hồ sơ văn bản mẫu và mock endpoint. Nếu quy trình thực phải truy cập dữ liệu nhạy cảm, kết quả kiểm thử chỉ nên lưu metadata/bằng chứng tối thiểu và được phân quyền. Kiểm thử hoạt động không thay thế kiểm tra tính hợp pháp của nguồn nghĩa vụ.

## 17. Các sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách sửa |
| --- | --- | --- |
| “Công ty có hợp đồng nên đó là legal obligation” | Nghĩa vụ hợp đồng không tự là nghĩa vụ luật theo GDPR 6(1)(c) | Xem rõ nguồn luật và cơ chế áp dụng, không đánh đồng |
| “Luật buộc báo cáo nên có thể giữ toàn bộ dữ liệu” | Nghĩa vụ có giới hạn về hồ sơ, trường và thời gian | Chỉ giữ phần cần, theo thời hạn và ngoại lệ có căn cứ |
| “Không cần đồng ý thì không phải minh bạch” | Trách nhiệm khác vẫn có thể áp dụng | Xem nghĩa vụ thông báo và ngoại lệ cụ thể |
| “Dữ liệu nhạy cảm cũng được phép nếu đã có 6(1)(c)” | Một số loại dữ liệu cần điều kiện riêng | Kiểm tra Điều 9/10 GDPR hoặc quy định tương ứng |
| “Dữ liệu đã lưu hợp lệ thì được dùng cho quảng cáo” | Mục đích quảng cáo khác nghĩa vụ gốc | Tách hoạt động/căn cứ, kiểm tra điều kiện trước khi tái sử dụng |
| “GDPR và luật Việt Nam có cùng các căn cứ” | Cấu trúc và điều kiện pháp luật khác nhau | Ánh xạ theo từng chế độ, văn bản và thời điểm |
| “Cơ quan gửi email yêu cầu là đủ” | Có thể bị mạo danh hoặc yêu cầu vượt thẩm quyền | Xác minh danh tính, phạm vi, hình thức và kênh |
| “Chỉ giữ theo legal hold, không cần ngày rà soát” | Dễ lưu quá hạn, thiếu chủ sở hữu | Ghi căn cứ, phạm vi, người duyệt, kỳ kiểm tra và điều kiện kết thúc |
| “Xóa tài khoản phải xóa ngay mọi chứng từ” | Có thể xung đột nghĩa vụ lưu được xác minh | Tách dữ liệu theo mục đích, điều kiện và retention |
| “Chính sách nội bộ luôn yêu cầu giữ 10 năm” | Chính sách không thay thế nghĩa vụ và đánh giá cần thiết | Đối chiếu luật, mục đích và giải thích thời hạn rõ ràng |
| “Có chứng chỉ bảo mật nên được gửi toàn bộ dữ liệu” | Biện pháp kỹ thuật không quyết định tính hợp pháp của chia sẻ | Kiểm tra người nhận, trường, mục đích, điều kiện và quyền |

## 18. Bài tập tình huống

### Bài tập A — Chứng từ giao dịch và tài khoản đã đóng

Một khách hàng đóng tài khoản mua sắm và yêu cầu xóa dữ liệu. Công ty có hồ sơ đơn hàng, chứng từ, sự kiện phân tích, danh sách email tiếp thị, tệp CSV nhân viên tải về và bản sao lưu. Bộ phận kế toán cho rằng phải giữ chứng từ theo quy định áp dụng nhưng chưa cung cấp điều khoản và thời hạn.

**Yêu cầu:**

1. Chia dữ liệu thành các nhóm mục đích khác nhau và gắn đầu mối xử lý.
2. Viết năm câu hỏi để Legal/Finance xác minh nghĩa vụ lưu chứng từ.
3. Xác định nơi cần kiểm tra khi xử lý phần dữ liệu có thể xóa.
4. Viết phản hồi mẫu cho khách hàng, tránh hứa xóa tất cả hoặc giữ tất cả khi chưa xác minh.
5. Đề xuất hai kiểm soát kỹ thuật để ngăn dùng kho chứng từ cho marketing.

**Định hướng:** Tách nghĩa vụ chứng từ khỏi hoạt động giao dịch, analytics và tiếp thị; ghi nguồn luật, loại chứng từ, thời hạn/ngoại lệ; tiếp nhận quyền theo phạm vi áp dụng; giới hạn quyền kho chứng từ; kiểm tra vendor, file xuất và backup.

### Bài tập B — Yêu cầu cung cấp dữ liệu khẩn

Một email có logo cơ quan quản lý yêu cầu gửi file danh sách toàn bộ khách hàng và lịch sử giao dịch qua một địa chỉ cá nhân trong một giờ. Người gửi nói nếu chậm sẽ bị xử phạt.

**Yêu cầu:** Thiết kế quy trình xác minh thẩm quyền và tính hợp lệ, danh sách câu hỏi về phạm vi dữ liệu, cách chuyển khi đủ căn cứ, dấu vết cần lưu và phương án xử lý nếu yêu cầu thực sự khẩn nhưng chưa xác minh được kênh.

**Định hướng:** Xác minh qua đầu mối đáng tin và quy trình có thẩm quyền, không gửi thẳng file; đối chiếu văn bản, đối tượng, mốc thời gian và trường; dùng kênh được phê duyệt, bảo vệ người nhận, lưu dấu vết tối thiểu.

### Bài tập C — Báo cáo nhân sự và dashboard công khai

Nhóm HR phải thực hiện một số báo cáo theo luật. Trưởng bộ phận đề xuất dùng dữ liệu báo cáo để tạo bảng xếp hạng thu nhập, năng suất và tình trạng nghỉ phép cá nhân cho tất cả quản lý phòng ban xem.

**Yêu cầu:** Phân biệt mục đích báo cáo bắt buộc và mục đích đánh giá nhân viên; nêu trường nào cần xem riêng; thiết kế giải pháp báo cáo tổng hợp; đề xuất review pháp lý và Security; ghi nhận nguy cơ đối với người lao động.

**Định hướng:** Nghĩa vụ HR không tự mở quyền xem dữ liệu cho người không có nhiệm vụ. Xác định nguồn và phạm vi nghĩa vụ; hạn chế truy cập, tổng hợp khi đủ mục đích, đánh giá rủi ro đối với nhân viên.

### Bài tập D — Dữ liệu dùng trong sự cố an ninh

Một nhà cung cấp báo cáo có khả năng lộ một số dữ liệu khách hàng. Nhóm vận hành muốn xuất toàn bộ database để “nộp cho cơ quan nếu cần”, dù chưa biết nghĩa vụ thông báo hoặc yêu cầu cụ thể.

**Yêu cầu:** Tách việc điều tra kỹ thuật, đánh giá nghĩa vụ báo cáo và việc cung cấp cho cơ quan; thiết kế phương án giữ chứng cứ có kiểm soát; ghi điểm cần Legal/Privacy xác minh; nêu các trường hợp cần phát sinh đánh giá tác động và thông báo theo quy định.

**Định hướng:** Giữ chứng cứ liên quan trong phạm vi cần và bảo vệ an toàn; xác minh nghĩa vụ/tính khẩn cấp trước khi mở rộng chia sẻ; đừng tạo bản sao toàn bộ database không kiểm soát chỉ vì một khả năng sẽ phải báo cáo.

## 19. Checklist trước khi dùng “nghĩa vụ pháp lý” làm lý do xử lý

- [ ] Đã xác định quốc gia/chế độ pháp lý, pháp nhân và vai trò chịu nghĩa vụ.
- [ ] Có văn bản/điều khoản/nguồn thẩm quyền cụ thể, còn hiệu lực tại thời điểm xử lý.
- [ ] Mục đích và thao tác xử lý phục vụ đúng nghĩa vụ đã xác định.
- [ ] Đã chứng minh tính cần thiết/tương xứng của từng trường, nhóm chủ thể và mức chi tiết.
- [ ] Đã cân nhắc cách hoàn thành nghĩa vụ với ít dữ liệu hoặc ít người nhận hơn.
- [ ] Không gộp tiếp thị, analytics, đào tạo mô hình hoặc mục đích thứ cấp vào nghĩa vụ gốc.
- [ ] Nếu dùng GDPR 6(1)(c), đã xác minh nghĩa vụ áp dụng cho controller và các điều kiện liên quan.
- [ ] Nếu dùng khung Việt Nam, đã kiểm tra Luật 91/2025/QH15, Nghị định 356/2025/NĐ-CP và quy định chuyên ngành thực tế; không áp dụng nhãn GDPR thay thế.
- [ ] Đã xem điều kiện bổ sung với dữ liệu nhạy cảm, nhóm dễ bị tổn thương, bên nhận và chuyển dữ liệu.
- [ ] Thông báo, quyền của chủ thể, ngoại lệ và cách giải thích được xác minh phù hợp.
- [ ] Đã xác định thời hạn lưu, legal hold nếu có, điều kiện gỡ hold và quy trình hết hạn/xóa.
- [ ] Có kiểm soát quyền, giới hạn xuất, xác minh bên nhận và nhật ký tối thiểu.
- [ ] Có người review pháp lý, owner kỹ thuật, ca kiểm thử và bằng chứng quyết định.
- [ ] Có trigger đánh giá lại khi luật, nghĩa vụ, trường, hệ thống, bên nhận hoặc mục đích thay đổi.

**Tiêu chí hoàn thành:** Người không tham gia dự án có thể lần theo một hoạt động xử lý từ **nguồn nghĩa vụ → người phải thực hiện → dữ liệu cần → mục đích và người nhận → biện pháp → retention → quyền chủ thể → bằng chứng kiểm thử**. Không có mắt xích quan trọng nào bị thay bằng câu “vì luật yêu cầu” mà không kèm nguồn hoặc chủ sở hữu.

## 20. Tự kiểm tra kiến thức

1. Nghĩa vụ từ hợp đồng với nhà cung cấp có tự đủ làm căn cứ GDPR 6(1)(c) không? Vì sao?
2. Một lệnh/yêu cầu cung cấp dữ liệu cần được xác minh những yếu tố nào trước khi thực hiện?
3. “Cần thiết để tuân thủ nghĩa vụ” có đồng nghĩa cứ thu tất cả dữ liệu rồi lọc sau không?
4. Vì sao phải phân biệt lưu hóa đơn với sử dụng dữ liệu hóa đơn cho quảng cáo?
5. GDPR 6(1)(c) có thể được ánh xạ trực tiếp thành mọi trường hợp không cần đồng ý ở Việt Nam không?
6. Khi người dùng yêu cầu xóa, làm sao tránh vừa vi phạm nghĩa vụ lưu chứng từ vừa giữ quá nhiều dữ liệu?
7. Nghĩa vụ bảo mật dữ liệu có tự cho phép log toàn bộ payload ở mọi hệ thống không?
8. Khi thay đổi thời hạn lưu hoặc luật được sửa đổi, những đối tượng tài liệu và kiểm soát nào cần cập nhật?
9. Tại sao các hoạt động sử dụng dữ liệu nhạy cảm có thể cần điều kiện bổ sung dù đã có căn cứ xử lý chung?
10. Ai chịu trách nhiệm xác minh luật và ai chịu trách nhiệm chứng minh luồng dữ liệu kỹ thuật?

**Đáp án định hướng:** (1) Không tự động; hợp đồng khác nghĩa vụ luật. (2) Thẩm quyền, nguồn luật, hình thức, đối tượng/phạm vi, kênh và người duyệt. (3) Không; chỉ xử lý dữ liệu cần thiết và tương xứng. (4) Hai mục đích, điều kiện và quyền khác nhau. (5) Không; phải đánh giá riêng khung Việt Nam và luật chuyên ngành. (6) Tách dữ liệu theo mục đích, thời hạn, ngoại lệ và hệ thống. (7) Không; log cũng cần mục đích, kiểm soát và retention. (8) Register, inventory, quyền truy cập, data map, policy, test, notice nếu liên quan. (9) Quy tắc riêng về loại dữ liệu/điều kiện xử lý. (10) Legal/Privacy/Compliance xác minh nguồn và điều kiện, Engineering/Data/Security kiểm chứng hành vi và kiểm soát, Product/đơn vị nghiệp vụ xác nhận nhu cầu.

## 21. Tài liệu tham khảo và cách sử dụng

Những nguồn sau cung cấp khung tham chiếu có thể kiểm tra. Khi áp dụng vào một tổ chức, **đọc bản gốc và kiểm tra hiệu lực/văn bản sửa đổi tại thời điểm triển khai**, đặc biệt quy định chuyên ngành và thủ tục áp dụng:

1. **EU GDPR — Regulation (EU) 2016/679**, đặc biệt Điều 5, Điều 6(1)(c), Điều 6(3), Điều 9, Điều 10, Điều 13–17 và các phần liên quan: [EUR-Lex, văn bản GDPR](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/).
2. **European Data Protection Board (EDPB)** — hướng dẫn cho doanh nghiệp về xử lý dữ liệu hợp pháp, trong đó có xử lý để thực hiện nghĩa vụ pháp lý: [Process personal data lawfully](https://www.edpb.europa.eu/sme/be-compliant/process-personal-data-lawfully_en).
3. **Việt Nam — Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15**, hiệu lực 01/01/2026; tham khảo Điều 9, 11, 14, 19 và những quy định liên quan: [Công báo Chính phủ](https://congbao.chinhphu.vn/van-ban/luat-so-91-2025-qh15-45578.htm).
4. **Việt Nam — Nghị định số 356/2025/NĐ-CP**, hiệu lực 01/01/2026, hướng dẫn thi hành Luật Bảo vệ dữ liệu cá nhân: [Cơ sở dữ liệu văn bản Chính phủ](https://vanban.chinhphu.vn/?classid=1&docid=216387&pageid=27160).

Các nguồn trên phục vụ học thuật và tra cứu. Nếu một văn bản chuyên ngành áp đặt nghĩa vụ khai báo, báo cáo, chứng từ hoặc giữ hồ sơ, phải tham chiếu **đúng văn bản chuyên ngành đó**, không lấy danh sách tham khảo này thay thế.

## 22. Ghi nhớ và áp dụng

**“Xử lý để tuân thủ nghĩa vụ” chỉ là một kết luận có ý nghĩa khi bạn chứng minh được nghĩa vụ nào đang áp dụng và tại sao hoạt động xử lý cụ thể là cần thiết để thực hiện nghĩa vụ ấy.** Không nên dùng cụm từ “pháp luật yêu cầu” làm một nhãn chung nhằm thu thêm dữ liệu, chia sẻ quá rộng, giữ vô thời hạn hoặc bỏ qua quyền của cá nhân.

Trong dự án kế tiếp, hãy chọn **một yêu cầu phải tuân thủ** và tạo một hàng hồ sơ gồm: **nguồn pháp lý → chủ thể nghĩa vụ → mục đích → trường tối thiểu → nhóm chủ thể → hệ thống và bên nhận → điều kiện/ngoại lệ → retention → quyền → kiểm soát và bằng chứng**. Ghi rõ điểm chưa xác minh, chuyển đúng đầu mối và thử một tình huống “yêu cầu vượt phạm vi” để bảo đảm hệ thống có thể từ chối. Đó là cách nối **căn cứ xử lý**, *Privacy by Design* và hoạt động tuân thủ thành một quy trình có thể thực hiện và kiểm chứng.
