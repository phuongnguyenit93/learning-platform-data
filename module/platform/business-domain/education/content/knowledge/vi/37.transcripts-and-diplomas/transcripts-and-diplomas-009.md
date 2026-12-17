# Đính chính văn bằng khi thông tin cá nhân thay đổi

> **Trọng tâm bài học:** Phân loại đúng sai sót lúc cấp và thay đổi nhân thân về sau, rồi gắn kết quả xử lý với cùng người và đúng lần cấp văn bằng. **Nguyên tắc cốt lõi:** Chỉ phát hành đầu ra được căn cứ và thẩm quyền cho phép, giữ được thông tin đã cấp và không dùng thay đổi tên để sửa ngầm kết quả học vụ.

## Mục tiêu học tập

- Phân biệt cập nhật nhân thân hiện hành, sửa sai dữ liệu cấp và xử lý đầu ra văn bằng theo căn cứ của từng trường hợp.
- Thiết kế quan hệ truy vết giữa người, hồ sơ chương trình, quyết định tốt nghiệp, lần cấp và chứng thư liên quan.
- Kiểm chứng đúng phiên bản chính sách và nội dung trước/sau trước khi trình phê duyệt hoặc phát hành.
- Xử lý yêu cầu trùng, chứng cứ mâu thuẫn và cập nhật thất bại mà không xóa lịch sử hoặc tạo đầu ra lặp.
- Xác định điều kiện đóng hồ sơ và phạm vi chia sẻ kết quả, tách khỏi quyền xem chứng cứ nhân thân.

## 1. Bài toán nghiệp vụ và phạm vi

Văn bằng ghi nhận một kết quả đào tạo đã được cơ sở đào tạo công nhận cho một người xác định. Trong khi đó, thông tin nhận dạng của người ấy có thể thay đổi hoặc được cơ quan có thẩm quyền xác định lại sau thời điểm cấp. Vì vậy, “cập nhật hồ sơ cá nhân” và “đính chính văn bằng” không phải cùng một giao dịch.

Bài học tập trung vào việc phân tích một yêu cầu: người đã được cấp văn bằng đề nghị xử lý thông tin cá nhân trên văn bằng khi có thay đổi, sai sót hoặc mâu thuẫn với giấy tờ hiện tại. Mục tiêu là liên kết đúng người với đúng văn bằng, áp dụng đúng căn cứ xử lý, giữ nguyên chứng cứ của việc cấp trước đây và tạo ra kết quả có thể kiểm chứng.

**Không mặc định rằng mọi thay đổi thông tin cá nhân đều làm phát sinh quyền sửa, cấp lại hoặc thay thế văn bằng.** Cách xử lý phải được xác định theo cơ sở đào tạo, loại văn bằng, cơ quan có thẩm quyền và phiên bản chính sách áp dụng.

### Quy ước cho ví dụ

Toàn bộ tên trường, mã hồ sơ, mốc thời gian và chính sách trong bài là **dữ liệu giả định để học phân tích nghiệp vụ**, không phải quy định pháp luật hay hướng dẫn thủ tục của một trường có thật.

Ví dụ dùng cơ sở đào tạo **Trường A**, chương trình **CT-CNTT-K2020-v2**, và hai chính sách nội bộ giả định:

| Mã chính sách | Phạm vi giả định |
|---|---|
| VB-A-2024.1 | Chính sách quản lý việc cấp văn bằng tại thời điểm văn bằng trong ví dụ được cấp |
| DC-A-2026.2 | Chính sách tiếp nhận, phân loại và xử lý yêu cầu thay đổi/đính chính tại thời điểm hồ sơ trong ví dụ được tiếp nhận |

Việc dùng hai phiên bản không có nghĩa chính sách mới tự động thay thế mọi căn cứ cũ. Hồ sơ phải chỉ rõ phiên bản nào điều chỉnh nội dung cấp ban đầu, phiên bản nào điều chỉnh thẩm quyền và thủ tục xử lý hiện tại, cùng quy tắc chuyển tiếp nếu có.

## 2. Phân biệt bốn nghiệp vụ dễ bị nhập làm một

| Nghiệp vụ | Câu hỏi cần trả lời | Kết quả có thể có, tùy chính sách |
|---|---|---|
| Cập nhật thông tin cá nhân hiện hành | Từ thời điểm có hiệu lực, nhà trường nên dùng thông tin nhận dạng nào để liên hệ hoặc xử lý dịch vụ? | Một phiên bản hồ sơ cá nhân mới |
| Sửa sai dữ liệu nguồn | Dữ liệu nào đã bị ghi sai trong hồ sơ gốc, sổ cấp hoặc hệ thống? | Bản sửa có căn cứ, giữ lịch sử trước/sau |
| Đính chính thông tin liên quan văn bằng | Có căn cứ và thẩm quyền để xác nhận thông tin nào trên văn bằng cần được xử lý không? | Quyết định hoặc chứng thư đính chính, ghi chú sổ cấp, cập nhật kết quả tra cứu theo chính sách |
| Cấp lại, thay thế hoặc cấp bản sao | Người yêu cầu có thuộc đúng trường hợp được cung cấp loại đầu ra này không? | Một hiện vật/tài liệu mới được liên kết với hồ sơ cấp trước đó |

Không dùng tên nút “Sửa thông tin” để che cả bốn nghiệp vụ. Một yêu cầu có thể dẫn tới cập nhật hồ sơ hiện hành nhưng không dẫn tới sửa văn bằng. Ngược lại, có trường hợp phải sửa sai sổ cấp trong khi không có thay đổi pháp lý nào về nhân thân.

Cũng phải tách **đính chính nhân thân** khỏi **thay đổi kết quả đào tạo**. Yêu cầu sửa họ tên không phải cơ chế để thay đổi ngành đào tạo, xếp loại tốt nghiệp, số tín chỉ, điểm trung bình hoặc quyết định công nhận tốt nghiệp. Nếu phát hiện sai sót học thuật, phải chuyển sang quy trình có thẩm quyền tương ứng và liên kết hai hồ sơ, không lén sửa cùng giao dịch.

## 3. Xác định đúng loại tình huống trước khi thiết kế luồng

### 3.1. Sai từ thời điểm cấp

Ví dụ: hồ sơ có căn cứ được xác nhận tại thời điểm cấp ghi “Nguyễn An Bình”, nhưng bản in ghi “Nguyễn Anh Bình”.

Cần đối chiếu ít nhất:

- Thông tin đã được phê duyệt trong hồ sơ cấp.
- Nội dung ghi trong sổ cấp hoặc bản ghi cấp có giá trị theo chính sách.
- Nội dung thực sự trên hiện vật văn bằng hoặc tệp đã ký.
- Tài liệu dùng làm căn cứ xác định nhân thân tại thời điểm cấp.

Nếu sổ cấp đúng nhưng bản in sai, điểm cần xử lý khác với trường hợp cả hồ sơ cấp và sổ cấp cùng sai. Không suy luận nguyên nhân chỉ từ một ảnh chụp văn bằng.

### 3.2. Thông tin thay đổi sau khi cấp

Ví dụ: văn bằng được cấp đúng với hồ sơ hợp lệ khi ấy; sau đó người học được đổi tên theo một quyết định có thẩm quyền.

Cần phân biệt:

- Ngày văn bằng được cấp.
- Ngày quyết định thay đổi được ban hành.
- Ngày thay đổi có hiệu lực.
- Ngày nhà trường được đề nghị cập nhật.
- Phạm vi mà quyết định thực sự làm thay đổi.

Không kết luận văn bằng cũ “đã in sai” nếu thông tin lúc cấp là đúng. Loại yêu cầu và đầu ra phải phản ánh bản chất thay đổi về sau.

### 3.3. Chỉ khác cách trình bày hoặc giấy tờ định danh

Đổi số giấy tờ, đổi địa chỉ, khác thứ tự tên, khác dấu tiếng Việt, khoảng trắng hoặc phiên âm không phải lúc nào cũng là một thay đổi thuộc phạm vi văn bằng. Cần kiểm tra trường dữ liệu đó có thực sự được ghi trên văn bằng và chính sách có xử lý hay không.

Chuẩn hóa khoảng trắng để tìm hồ sơ chỉ là hỗ trợ tìm kiếm; không phải quyền tự ý đổi tên pháp lý. Giá trị gốc, giá trị chuẩn hóa phục vụ tra cứu và giá trị được phê duyệt để thể hiện trên văn bằng phải tách biệt.

### 3.4. Chưa đủ căn cứ xác định cùng một người

Một yêu cầu có họ tên mới trùng người khác, ngày sinh khác hoặc giấy tờ không nối được với hồ sơ người học cũ phải được chuyển sang xác minh, không tự động hợp nhất.

Bằng chứng cùng một người quan trọng hơn độ giống của chuỗi họ tên. Không tạo người tốt nghiệp mới chỉ vì tên thay đổi; cũng không gộp hai người vì tên giống nhau.

## 4. Các đối tượng nghiệp vụ và dữ liệu phải giữ riêng

| Đối tượng | Ý nghĩa trong bài toán | Điểm cần bảo vệ |
|---|---|---|
| Người | Thực thể xuyên suốt quá trình học và sau tốt nghiệp | Mã người ổn định, không lấy tên hoặc số giấy tờ làm khóa duy nhất |
| Hồ sơ người học | Quan hệ của người với cơ sở, chương trình, khóa tuyển sinh | Một người có thể có nhiều hồ sơ học |
| Phiên bản nhân thân | Giá trị nhân thân có căn cứ, nguồn và thời gian hiệu lực | Không ghi đè mất thông tin trước đây |
| Quyết định công nhận tốt nghiệp | Quyết định học thuật cho hồ sơ người học xác định | Không thay đổi chỉ vì cập nhật tên |
| Bản ghi cấp văn bằng | Lần cấp cụ thể, số hiệu/số vào sổ, đơn vị cấp, ngày cấp | Không đồng nhất với hồ sơ cá nhân hiện hành |
| Hiện vật văn bằng | Bản giấy hoặc tệp điện tử đã phát hành | Giữ nội dung đã phát hành và quan hệ với đầu ra sửa đổi |
| Hồ sơ yêu cầu | Một đề nghị có phạm vi, căn cứ, người nộp và trạng thái | Không đồng nhất với trạng thái văn bằng |
| Quyết định xử lý | Kết luận đã được người có thẩm quyền phê duyệt | Lưu lý do, chính sách, phạm vi và hiệu lực |
| Đầu ra xử lý | Chứng thư, thông báo, bản ghi đính chính hoặc hiện vật mới được cho phép | Có định danh và liên kết nguồn, không chỉ là tệp tải về |

Một bản ghi dữ liệu minh họa:

```text
person_id: P-00842
student_record_id: SV-K2020-0842
program_version: CT-CNTT-K2020-v2
graduation_decision_id: TN-A-2024-031
diploma_issue_id: VB-A-2024-00842
issued_identity_snapshot_id: ID-P00842-2024
current_identity_version_id: ID-P00842-2026
correction_request_id: DC-A-2026-0017
```

Ảnh chụp dữ liệu nhân thân tại lúc cấp và phiên bản nhân thân hiện hành có thể khác nhau mà vẫn cùng trỏ về một người. Đó không phải lỗi dữ liệu tự thân.

### Liên hệ với bảng điểm và dữ liệu đào tạo

Phải bảo toàn các liên kết học thuật khi xử lý nhân thân:

- **Học phần** là đơn vị trong chương trình; **lớp học phần** là lần tổ chức giảng dạy một học phần.
- **Kỳ học** là khoảng thời gian tổ chức đào tạo; không phải mã lớp.
- **Lần đăng ký** ghi nhận một người học đăng ký một lớp học phần trong một bối cảnh cụ thể.
- **Lần thi** ghi nhận một lần đánh giá, gắn với đúng người học và căn cứ dự thi; không thay thế lần đăng ký.

Một lần đổi tên không được nhân bản các lần đăng ký, làm mất lịch sử học lại hoặc gộp các lần thi. Bảng điểm đã phát hành cũng là đầu ra riêng. Nếu cần xử lý tên trên bảng điểm, phải xác định phạm vi và quy tắc riêng thay vì mặc định sửa tất cả tài liệu cùng lúc.

Chương trình áp dụng cho khóa CT-CNTT-K2020-v2 và các quyết định công nhận tín chỉ đã dùng để xét tốt nghiệp vẫn là căn cứ học thuật của hồ sơ. Đính chính tên không được tự động chạy lại xét tốt nghiệp theo chương trình mới, đổi tín chỉ được công nhận, thay kết quả phúc khảo hoặc chọn lại điểm giữa các lần học. Nếu có vấn đề ở các căn cứ này, mở hồ sơ xử lý học thuật riêng.

## 5. Khảo sát chính sách theo cơ sở đào tạo và thời gian

Trước khi chốt yêu cầu, cần có một bảng chính sách đủ rõ để cán bộ xử lý hai hồ sơ giống nhau theo cùng nguyên tắc. Không chấp nhận câu “theo quy định hiện hành” nếu hệ thống không lưu được quy định nào đã được dùng.

### 5.1. Các câu hỏi phải làm rõ

1. Cơ sở nào chịu trách nhiệm xử lý? Nếu cơ sở cấp đã sáp nhập hoặc đổi tên, đơn vị nào đang có thẩm quyền kế thừa?
2. Chính sách bao phủ loại văn bằng, bậc đào tạo và thời kỳ cấp nào?
3. Sai sót ban đầu và thay đổi nhân thân về sau có được xử lý như nhau không?
4. Người nộp có thể là chủ văn bằng, người đại diện hay người được ủy quyền? Cần xác minh phạm vi đại diện nào?
5. Trường thông tin nào được phép xử lý? Các trường nào chỉ cập nhật hồ sơ hiện hành?
6. Ai kết luận cùng một người, ai duyệt nội dung và ai có quyền phát hành đầu ra?
7. Đầu ra được phép là gì? Có làm thay đổi tình trạng sử dụng của hiện vật cũ không?
8. Có phải xuất trình, thu hồi hoặc lưu giữ hiện vật cũ trong từng trường hợp không? Không mặc định phải thu hồi cho mọi yêu cầu.
9. Có phí, thời hạn bổ sung, thời gian xử lý và cơ chế xem xét lại không? Mốc nào bắt đầu hoặc tạm dừng cách tính?
10. Trường hợp thay đổi chính sách trong khi hồ sơ đang xử lý áp dụng quy tắc chuyển tiếp nào?
11. Tài liệu nhân thân được giữ trong bao lâu, ai được xem và kết quả nào được phép công khai?
12. Đầu ra cần được phản ánh ở sổ cấp, cổng xác minh, kho văn bằng số và bản sao về sau như thế nào?

Các câu hỏi này là yêu cầu khảo sát, không phải khẳng định về thủ tục của bất kỳ cơ sở thực tế nào.

### 5.2. Một gói chính sách có thể truy vết

```text
policy_id: DC-A
version: 2026.2
institution_id: TRUONG-A
scope: loại văn bằng và thời kỳ thuộc phạm vi chính sách giả định
effective_from: ngày hiệu lực của phiên bản
processing_authority: đơn vị và vai trò được xử lý
allowed_outcome_types: danh sách đầu ra được phép
transition_rule: nguyên tắc xử lý hồ sơ đang dở
approved_reference: tham chiếu bản chính sách được phê duyệt
```

Hồ sơ lưu chính phiên bản được dùng để kết luận, không chỉ một đường dẫn có thể bị thay nội dung. Nếu thay đổi phiên bản trong quá trình xử lý, lưu lý do, người duyệt, mốc chuyển và phần đánh giá phải làm lại. Khi chưa xác định được thẩm quyền hoặc phiên bản áp dụng, hồ sơ là “chờ làm rõ căn cứ”, không tự động phê duyệt.

## 6. Quy trình từ tiếp nhận đến kết thúc

### 6.1. Tiếp nhận và xác định phạm vi

Hồ sơ ban đầu nên ghi:

- Văn bằng nào được đề nghị xử lý, cơ sở cấp và các định danh có thể đối chiếu.
- Trường thông tin hiện thể hiện, giá trị đề nghị và lý do.
- Thông tin liên hệ để trao đổi về hồ sơ.
- Tư cách người nộp; nếu đại diện, phạm vi được thực hiện.
- Tài liệu làm căn cứ thay đổi và tài liệu nối thông tin cũ với thông tin mới.
- Đầu ra người nộp mong muốn, tách khỏi đầu ra cơ sở thực sự có thể cung cấp.

Chỉ thu thập tài liệu cần cho phân loại và xác minh. Không yêu cầu người nộp cung cấp lại toàn bộ lịch sử điểm hoặc hồ sơ thi chỉ để sửa tên.

### 6.2. Xác minh định danh và nguồn

Đối chiếu người, hồ sơ học, quyết định tốt nghiệp và bản ghi cấp. Kiểm tra chứng cứ bằng kênh mà cơ sở được phép dùng; ghi kết quả kiểm tra, người kiểm tra và thời điểm. Ảnh tải lên không tự động trở thành bằng chứng đã được xác thực.

Với mỗi trường thông tin đề nghị xử lý, nên có một dòng đối chiếu:

| Thành phần | Ví dụ giá trị |
|---|---|
| Trường yêu cầu | Họ và tên |
| Giá trị trên hiện vật đã cấp | Nguyễn An Bình |
| Giá trị trong bản ghi cấp | Nguyễn An Bình |
| Giá trị có căn cứ tại thời điểm cấp | Nguyễn An Bình |
| Giá trị đề nghị hiện tại | Nguyễn Minh Bình |
| Căn cứ nối cũ - mới | Tài liệu E-02, đã kiểm tra theo phương thức được cơ sở cho phép |
| Nhận định sơ bộ | Thay đổi sau cấp, không phải lỗi in ban đầu |

Cán bộ không được đổi nhận định thành “lỗi in” chỉ để đi qua một luồng xử lý thuận tiện hơn.

### 6.3. Phân loại và đề xuất

Cán bộ đề xuất:

- Loại sự kiện: sai ban đầu, thay đổi về sau, chỉ cập nhật hồ sơ hoặc chưa đủ căn cứ.
- Phạm vi tác động: bản ghi nhân thân, sổ cấp, hiện vật, cổng xác minh hay tài liệu khác.
- Phiên bản chính sách và điều khoản/căn cứ nội bộ liên quan.
- Đầu ra hợp lệ theo chính sách.
- Các tác động phụ cần xử lý và các dữ liệu chắc chắn không thay đổi.

Không tự chọn đầu ra chỉ theo tùy chọn người nộp đã bấm. Nếu người nộp đề nghị cấp lại nhưng chính sách chỉ cho phép một chứng thư xác nhận, phải giải thích và ghi nhận việc xử lý yêu cầu theo kết quả được phép.

### 6.4. Phê duyệt

Người phê duyệt phải nhìn được nội dung trước/sau, kết quả xác minh, căn cứ và danh sách đầu ra. Đối với tình huống cần kiểm soát tách nhiệm vụ, người sửa dữ liệu không đồng thời tự duyệt và tự phát hành.

Sau phê duyệt, thay đổi tên đề nghị, bằng chứng trọng yếu hoặc phạm vi đầu ra phải được đưa lại vào luồng xem xét. Không cho sửa nội dung đã duyệt rồi dùng chữ ký cũ.

### 6.5. Ghi nhận và phát hành

Ghi quyết định xử lý và liên kết tới bản ghi cấp ban đầu trước khi công bố kết quả. Đầu ra chỉ được phát hành khi đạt các điều kiện của loại đầu ra đó, chẳng hạn đã ký và đã đăng ký số theo chính sách.

Đối với tệp điện tử đã ký, không sửa trực tiếp nội dung tệp cũ rồi coi đó là cùng một tài liệu đã ký. Phải giữ phiên bản đã phát hành và tạo đầu ra mới theo cơ chế được cơ sở cho phép.

Nếu xử lý giấy, ghi nhận việc xuất trình, giao nhận hoặc thu hồi hiện vật **chỉ khi trường hợp và chính sách yêu cầu**. Hồ sơ không được báo “đã thu hồi” chỉ vì cán bộ tạo nhãn giao nhận.

### 6.6. Đồng bộ, trả kết quả và đóng hồ sơ

Theo phạm vi được duyệt, cập nhật các nơi nhận dữ liệu như sổ cấp, kho lưu, cổng tra cứu hoặc dịch vụ bản sao. Mỗi nơi nhận có trạng thái riêng.

“Đã phê duyệt”, “đã phát hành”, “đã đồng bộ” và “đã giao cho người nhận” là bốn sự kiện khác nhau. Chỉ đóng hồ sơ theo tiêu chí kết thúc đã định nghĩa. Nếu cổng tra cứu chưa phản ánh kết quả, không nói toàn bộ hệ thống đã cập nhật.

Thông báo phải nêu rõ người nộp được sử dụng đầu ra nào, quan hệ với văn bằng cũ và phần yêu cầu nào không được chấp thuận. Không tự gửi giấy tờ nhân thân cho nhà tuyển dụng hoặc đơn vị từng xác minh văn bằng nếu chưa có căn cứ và quyền chia sẻ tương ứng.

## 7. Trạng thái và quy tắc chuyển trạng thái

Một luồng xử lý tham khảo cho Trường A:

```mermaid
flowchart TD
    A["Tiếp nhận yêu cầu và tư cách người nộp"] --> B["Đối chiếu người và đúng lần cấp"]
    B --> C{"Căn cứ và chính sách đã đủ?"}
    C -->|Chưa đủ| D["Chờ bổ sung hoặc làm rõ căn cứ"]
    D -->|Có chứng cứ hợp lệ| B
    C -->|Đã đủ| E["Phân loại sự kiện và lập phạm vi đầu ra"]
    E --> F["Trình đúng phiên bản nội dung"]
    F --> G{"Được người có thẩm quyền phê duyệt?"}
    G -->|Không| H["Lưu kết luận không chấp thuận và lý do"]
    G -->|Có| I{"Nội dung và căn cứ còn khớp bản duyệt?"}
    I -->|Đã đổi| F
    I -->|Còn đúng| J["Ghi nhận và phát hành đầu ra được phép"]
    J --> K["Đối soát từng nơi nhận và trả kết quả"]
    K --> L{"Đủ điều kiện kết thúc?"}
    L -->|Chưa đủ| M["Giữ bước hoàn tất và xử lý phần còn lỗi"]
    M --> K
    L -->|Đã đủ| N["Đóng hồ sơ, giữ lịch sử và liên kết"]
```

Việc rút yêu cầu, hết hạn bổ sung, mở lại hoặc xem xét lại cần có quy tắc riêng về trạng thái xuất phát, thẩm quyền và hậu quả. Không tự động xóa hồ sơ khi người nộp rút yêu cầu.

### Các điều kiện quan trọng

| Chuyển trạng thái | Điều kiện tối thiểu trong thiết kế tham khảo |
|---|---|
| Sang chờ phê duyệt | Đã xác định cùng người, đúng văn bằng, đúng căn cứ và phạm vi đầu ra |
| Sang được phê duyệt | Người có thẩm quyền duyệt đúng phiên bản nội dung |
| Sang đã phát hành | Đầu ra đã được tạo, ký/đăng ký và lưu theo điều kiện của loại đầu ra |
| Sang đã đóng | Hoàn tất nghĩa vụ giao kết quả và cập nhật bắt buộc, hoặc đạt điều kiện kết thúc được chính sách cho phép |
| Sang không chấp thuận | Có lý do cụ thể, phạm vi không chấp thuận và thông tin về bước tiếp theo được phép |

Tình trạng của hiện vật văn bằng phải được quản lý riêng, theo chính sách, không suy ra trực tiếp từ trạng thái hồ sơ. Một yêu cầu bị từ chối không làm văn bằng mất giá trị; một yêu cầu được duyệt cũng không tự động đồng nghĩa văn bằng cũ đã bị thu hồi.

## 8. Bảng quyết định minh họa

Bảng sau chỉ thể hiện thiết kế học tập theo DC-A-2026.2 giả định. Cơ sở thực tế phải xác nhận lại từng nhánh.

| Tình huống | Căn cứ cùng một người | Kết luận về sai/thay đổi | Hướng xử lý tham khảo |
|---|---|---|---|
| Bản in khác hồ sơ cấp đã được kiểm chứng | Đủ | Sai hiện vật ban đầu | Đề xuất xử lý sai hiện vật theo loại đầu ra được cho phép |
| Sổ cấp và bản in cùng sai so với hồ sơ nguồn hợp lệ lúc cấp | Đủ | Sai dữ liệu cấp ban đầu | Xác minh nguồn, phê duyệt sửa bản ghi có lịch sử và xử lý đầu ra liên quan |
| Tên trên văn bằng đúng lúc cấp, tên đổi về sau có căn cứ | Đủ | Thay đổi sau cấp | Cập nhật nhân thân hiện hành và xét loại chứng thư/đính chính mà chính sách cho phép |
| Chỉ đổi số giấy tờ không in trên văn bằng | Đủ | Chưa thấy sai trường thể hiện | Xem xét cập nhật hồ sơ; không mặc định tạo văn bằng mới |
| Tên mới giống hồ sơ người khác, liên kết cũ - mới chưa rõ | Chưa đủ | Chưa thể kết luận | Chờ xác minh, không gộp người hoặc phát hành |
| Yêu cầu sửa tên đồng thời sửa xếp loại tốt nghiệp | Đủ cho phần nhân thân | Hai phạm vi khác nhau | Tách hồ sơ/nhánh xử lý học thuật, không sửa xếp loại bằng quyết định nhân thân |
| Không tìm thấy bản ghi cấp tại cơ sở được nêu | Chưa kết luận | Chưa xác định đúng đối tượng | Kiểm tra khả năng lưu trữ hoặc chuyển giao hồ sơ bằng kênh được phép; không vội kết luận giả mạo |

Nhánh “không chấp thuận” phải chỉ rõ lý do là ngoài phạm vi, thiếu căn cứ hay không thuộc trường hợp được xử lý. Không đánh đồng hồ sơ chưa đủ chứng cứ với hành vi gian dối.

## 9. Những bất biến cần đưa vào yêu cầu nghiệp vụ

### 9.1. Bảo toàn lịch sử

1. Bản ghi đã cấp phải giữ được nội dung gốc và nguồn gốc cấp.
2. Mỗi kết quả xử lý liên kết tới đúng lần cấp, không chỉ tới mã người.
3. Mỗi giá trị được sửa có giá trị trước, sau, căn cứ, người thực hiện, người duyệt và mốc hiệu lực.
4. Một đầu ra đã phát hành không bị thay nội dung âm thầm; nếu có xử lý tiếp, tạo quan hệ phiên bản hoặc hồ sơ kế tiếp theo chính sách.
5. Việc cập nhật danh tính hiện hành không làm mất khả năng tra cứu lịch sử bằng tên đã dùng khi học, trong phạm vi quyền truy cập cho phép.

### 9.2. Không tác động ngầm tới học vụ

Việc đính chính nhân thân không thay đổi:

- Chương trình áp dụng cho khóa và quyết định công nhận tốt nghiệp.
- Các học phần, lớp học phần, kỳ học, lần đăng ký và lần thi đã ghi nhận.
- Kết quả học lại, phúc khảo và công nhận tín chỉ.
- Nghĩa vụ học phí hay trạng thái thanh toán, trừ khi có một nghiệp vụ tài chính riêng được cho phép.

Một quy trình nhân thân không được dùng để vượt điều kiện tiên quyết, bỏ kết quả trùng lịch hoặc thay quyền sở hữu một suất học. Các quy tắc tranh suất cuối và danh sách chờ thuộc nghiệp vụ đăng ký; khi đổi tên, chủ thể của các giao dịch ấy vẫn phải là cùng mã người/hồ sơ học. Không giải quyết lại đăng ký chỉ vì nhãn tên thay đổi.

### 9.3. Chống xử lý trùng và xung đột

- Người nộp bấm gửi lại không tạo hai quyết định cho cùng một yêu cầu.
- Hai cán bộ không cùng phát hành hai đầu ra khác nhau từ một bản nội dung đã duyệt.
- Hai hồ sơ đang mở trên cùng văn bằng và cùng trường thông tin phải được phát hiện để điều phối.
- Một yêu cầu mới phải nhìn thấy các đính chính trước đó; không được lấy lại giá trị gốc rồi ghi đè kết quả đã có hiệu lực.
- Khi đối tượng hoặc chính sách đã thay đổi từ lúc bắt đầu xét, phải đánh giá lại phần bị ảnh hưởng trước khi duyệt.

Không khóa vĩnh viễn mọi hồ sơ của một người vì có một yêu cầu đang xử lý. Phạm vi kiểm soát xung đột nên theo bản ghi cấp và trường thông tin chịu tác động, đồng thời cho phép xử lý ngoại lệ có thẩm quyền.

### 9.4. Quyền riêng tư và tra cứu

Người kiểm tra văn bằng thường cần biết văn bằng có thể được xác minh và cần dùng tài liệu liên quan nào, không cần xem toàn bộ giấy tờ đổi tên.

- Giới hạn người được xem bằng chứng nhân thân.
- Tách dữ liệu công khai trên cổng xác minh khỏi hồ sơ nội bộ.
- Không đưa ngày sinh đầy đủ, số giấy tờ hoặc lý do nhạy cảm vào thông báo công khai nếu không cần và không được phép.
- Ghi nhật ký xem và tải tài liệu theo chính sách của cơ sở.
- Không lưu bản sao giấy tờ vô thời hạn chỉ vì hồ sơ đã hoàn tất.

Dữ liệu tên cũ có thể cần cho đối chiếu nội bộ, nhưng việc công khai tên cũ phải có căn cứ riêng. Không dùng nhu cầu kiểm toán để mặc định công khai mọi lịch sử nhân thân.

## 10. Sản phẩm mẫu: đổi tên sau khi văn bằng đã cấp

### 10.1. Dữ kiện đề bài

Trường A đã cấp văn bằng VB-A-2024-00842 cho người P-00842, hồ sơ SV-K2020-0842, theo quyết định TN-A-2024-031. Tại thời điểm cấp, họ tên trong hồ sơ cấp, sổ cấp và văn bằng đều là **Nguyễn An Bình**.

Người này học chương trình **CT-CNTT-K2020-v2**. Một học phần 3 tín chỉ đã được công nhận theo quyết định riêng của Trường A. Một học phần khác có hai lần đăng ký và hai lần thi được lưu bằng các mã độc lập. Các dữ kiện học thuật đều đã được dùng trong quyết định tốt nghiệp và không có yêu cầu thay đổi.

Năm 2026, người nộp yêu cầu đổi tên thể hiện thành **Nguyễn Minh Bình**, kèm một quyết định có thẩm quyền. Trong bộ dữ liệu giả định, quyết định đã được xác minh là có hiệu lực sau ngày cấp văn bằng và nối rõ tên cũ, tên mới của cùng một người.

Đối với riêng bài tập này, DC-A-2026.2 quy định giả định:

1. Trường hợp đổi tên hợp lệ sau cấp được cập nhật nhân thân hiện hành.
2. Trường phát hành một chứng thư liên kết tên mới với văn bằng đã cấp; không in lại văn bằng gốc cho nhánh này.
3. Chứng thư nêu định danh văn bằng và căn cứ quyết định xử lý, không công khai toàn bộ chứng cứ nhân thân.
4. Bản gốc không bị coi là lỗi in và không bị tự động chuyển sang tình trạng thu hồi.
5. Sau khi chứng thư được phát hành, bản ghi cấp và cổng xác minh phải được cập nhật quan hệ với chứng thư trước khi hồ sơ được đóng.
6. Người nộp đề nghị cả “đổi tên trên văn bằng” và “gửi kết quả cho nhà tuyển dụng”, nhưng chưa cung cấp thông tin đủ để xác định người nhận và phạm vi chia sẻ.

### 10.2. Yêu cầu người học tự giải

- Phân loại sự kiện và xác định đầu ra nào được phép.
- Chỉ ra các bản ghi cần thay đổi, các bản ghi chỉ cần liên kết và các bản ghi không thay đổi.
- Viết điều kiện để cán bộ được trình phê duyệt.
- Xác định trạng thái khi chứng thư đã ký nhưng cổng xác minh chưa cập nhật.
- Xử lý thế nào với yêu cầu gửi kết quả cho nhà tuyển dụng?
- Đề xuất hai kiểm tra để bảo đảm các lần đăng ký, lần thi và tín chỉ công nhận không bị nhân bản.

### 10.3. Tự đối chiếu

<details>
<summary>Xem phân tích tình huống Trường A</summary>

Đây là **thay đổi sau cấp**, không phải sai tên lúc cấp. Không gọi kết quả là “sửa lỗi in” và không hứa cấp lại văn bằng theo mong muốn ban đầu.

Cần tạo phiên bản nhân thân hiện hành, giữ ảnh chụp thông tin lúc cấp, ghi quyết định xử lý và phát hành chứng thư được phép. Bản ghi cấp liên kết tới chứng thư; hiện vật văn bằng cũ được giữ nguyên cùng trạng thái theo chính sách của tình huống.

Chương trình CT-CNTT-K2020-v2, quyết định tốt nghiệp, quyết định công nhận 3 tín chỉ, hai lần đăng ký và hai lần thi không thay đổi. Kiểm tra có thể gồm:

- Tập định danh các lần đăng ký/lần thi trước và sau xử lý phải giữ nguyên, vẫn gắn SV-K2020-0842.
- Quyết định công nhận tín chỉ và tổng tín chỉ đã dùng cho tốt nghiệp không thay đổi; chỉ cách hiển thị nhân thân trong phạm vi được duyệt được xử lý.

Điều kiện trình duyệt gồm đúng người, đúng văn bằng, chứng cứ đã xác minh, phân loại đúng nhánh, chính sách DC-A-2026.2 và nội dung chứng thư cụ thể.

Khi chứng thư đã phát hành nhưng cổng xác minh chưa cập nhật, hồ sơ còn ở bước hoàn tất; không đóng theo dữ kiện bài tập. Lỗi đồng bộ được xử lý lại từ quyết định đã có, không duyệt và ký một chứng thư mới chỉ để thử lại.

Yêu cầu gửi cho nhà tuyển dụng được tách khỏi việc trả kết quả cho chủ văn bằng. Cần làm rõ người nhận và phạm vi chia sẻ, kiểm tra căn cứ cho phép trước khi gửi. Việc hoàn thành đính chính không tự cho phép chuyển cả bộ giấy tờ nhân thân cho bên thứ ba.

</details>

### 10.4. Bộ đầu ra hoàn chỉnh và lý do thiết kế

Để kiểm chứng đầu-cuối, xét nhánh mà cán bộ đã xác định đủ căn cứ theo dữ kiện ở mục 10.1 và người có thẩm quyền đã phê duyệt đúng nội dung. Giả định bổ sung cho sản phẩm mẫu: chứng thư minh họa CT-A-0017 đã thực tế được phát hành, đã trả cho chủ văn bằng và các cập nhật bắt buộc đã được xác nhận. Các mã phiên bản bổ sung dưới đây phục vụ mô tả kết quả kỳ vọng, không phải số văn bản đã được cấp ngoài thực tế.

| Thành phần bộ KQ-0017-v1 | Kết quả phải đối chiếu được |
|---|---|
| Phạm vi | P-00842; SV-K2020-0842; VB-A-2024-00842; TN-A-2024-031; hồ sơ yêu cầu DC-A-2026-0017 |
| Căn cứ cấp và xử lý | VB-A-2024.1 cho lần cấp gốc; DC-A-2026.2 cho xử lý hiện tại; quyết định đổi tên đã được xác minh và bản nội dung đã phê duyệt |
| Kết luận sự kiện | Thay đổi hợp lệ sau cấp của cùng người, không phải sai tên tại thời điểm cấp |
| Nhân thân | Giữ ID-P00842-2024 với tên Nguyễn An Bình; phiên bản hiện hành ID-P00842-2026 mang tên Nguyễn Minh Bình và liên kết căn cứ |
| Nội dung chứng thư | CT-A-0017 xác nhận quan hệ tên mới với đúng VB-A-2024-00842 và căn cứ quyết định xử lý; không kèm toàn bộ giấy tờ nhân thân |
| Bản ghi cấp, sổ cấp | Giữ nội dung đã cấp, bổ sung quan hệ tới CT-A-0017 theo phạm vi được duyệt; không ghi như thể tên mới đã dùng khi cấp gốc |
| Hiện vật và học thuật | Không in lại hoặc tự thu hồi hiện vật gốc; giữ CT-CNTT-K2020-v2, quyết định tốt nghiệp, công nhận 3 tín chỉ và tập hai lần đăng ký/hai lần thi |
| Hoàn tất | Kho lưu và bản ghi liên quan giữ đúng đầu ra; cổng xác minh đã phản ánh quan hệ được phép; có bằng chứng trả kết quả cho chủ văn bằng |
| Chia sẻ ngoài hồ sơ | Đề nghị gửi nhà tuyển dụng vẫn chưa được thực hiện vì chưa rõ người nhận, nội dung và căn cứ cho phép; không coi đó là quyền tự gửi chứng cứ |
| Trạng thái | Phần xử lý văn bằng đủ điều kiện đóng trong nhánh giả định; yêu cầu chia sẻ riêng còn theo dõi, không tự báo đã gửi bên thứ ba |

**Ba quyết định thiết kế cần bảo vệ:**

1. **Định danh theo người và lần cấp, không theo tên hiện hành.** Một người có thể có nhiều văn bằng; liên kết VB-A-2024-00842 ngăn yêu cầu này lan sang lần cấp khác hoặc sang người trùng tên.
2. **Giữ ảnh lúc cấp và nhân thân hiện hành thành hai phiên bản.** Hai tên đều có căn cứ ở hai thời điểm khác nhau; ghi đè ảnh cũ sẽ biến một thay đổi hợp lệ thành sai lệch lịch sử.
3. **Tách phát hành, đồng bộ và chia sẻ.** Chứng thư đã có giá trị theo điều kiện phát hành không có nghĩa cổng đã cập nhật hoặc nhà tuyển dụng đã có quyền nhận toàn bộ giấy tờ; mỗi nghĩa vụ có bằng chứng hoàn tất riêng.

**Nhánh ngoại lệ.** Nếu CT-A-0017 đã phát hành nhưng cổng xác minh chưa cập nhật, bỏ điều kiện hoàn tất trong bảng: hồ sơ còn bước hoàn tất, chỉ thử lại cập nhật trên cùng CT-A-0017, không ký một chứng thư thứ hai. Nếu chứng cứ trọng yếu hoặc tên đề nghị đổi trước phát hành, phải trình lại phiên bản nội dung bị ảnh hưởng, không dùng dấu duyệt cũ. Nếu chứng cứ chưa nối được tên cũ với tên mới, dừng ở xác minh, không tạo phiên bản nhân thân đã được chấp nhận chỉ để hoàn tất luồng.

## 11. Ngoại lệ và cách mô tả yêu cầu

| Ngoại lệ | Cách xử lý nghiệp vụ cần xác định |
|---|---|
| Người nộp không giữ bản gốc | Kiểm tra đầu ra đề nghị có yêu cầu xuất trình bản gốc không; không đồng nhất với hồ sơ mất văn bằng |
| Có nhiều văn bằng của cùng người | Chỉ xử lý các lần cấp thuộc phạm vi yêu cầu và thẩm quyền; không sửa hàng loạt mặc định |
| Cơ sở đã sáp nhập | Xác minh đơn vị kế thừa thẩm quyền và nơi giữ sổ cấp, không chỉ dựa trên tên trường hiện tại |
| Bằng chứng có hai mốc hiệu lực mâu thuẫn | Chờ làm rõ, không lấy tài liệu nộp sau làm căn cứ ưu tiên một cách máy móc |
| Người nộp rút yêu cầu sau phê duyệt | Kiểm tra đầu ra đã phát hành hay chưa và quyền hủy/dừng; không xóa quyết định đã phát hành |
| Phát hiện sai sau khi chứng thư đã giao | Mở hồ sơ xử lý kế tiếp, bảo toàn đầu ra cũ và thông báo theo phạm vi được phép |
| Chỉ một nơi nhận dữ liệu cập nhật thất bại | Theo dõi từng nơi nhận, thử lại an toàn; không tạo thêm một lần cấp |
| Tên mới không hiển thị đúng dấu trên mẫu | Dừng phát hành bản lỗi, xử lý mẫu/kiểm tra bản xem trước; không tự rút gọn hoặc bỏ dấu tên |
| Hồ sơ của người đại diện | Xác minh phạm vi nộp, bổ sung, nhận kết quả và chia sẻ; các quyền này không nhất thiết giống nhau |

## 12. Tiêu chí chấp nhận có thể kiểm chứng

### AC1 — Không ghi đè lịch sử cấp

**Cho trước** văn bằng đã được cấp với tên đúng lúc cấp và một thay đổi tên về sau đã được duyệt.  
**Khi** kết quả xử lý được ghi nhận.  
**Thì** hệ thống vẫn truy xuất được nội dung đã cấp, căn cứ xử lý, tên hiện hành và quan hệ giữa các tài liệu; không sửa âm thầm tệp đã ký.

### AC2 — Chưa rõ cùng một người

**Cho trước** tên đề nghị trùng với một người khác và chứng cứ chưa nối được tới người tốt nghiệp.  
**Khi** cán bộ thử trình duyệt.  
**Thì** hồ sơ bị chặn ở bước xác minh, nêu phần thiếu; không gộp người và không kết luận gian dối chỉ vì thiếu chứng cứ.

### AC3 — Phạm vi học thuật được bảo toàn

**Cho trước** hồ sơ có học lại, phúc khảo và tín chỉ được công nhận theo chương trình của khóa.  
**Khi** hoàn tất xử lý nhân thân.  
**Thì** các định danh và kết quả học thuật không thay đổi; mọi đề nghị đổi điểm hoặc xếp loại được điều phối theo hồ sơ khác.

### AC4 — Không phát hành trùng

**Cho trước** một quyết định đã được duyệt và một đầu ra đã phát hành.  
**Khi** cán bộ hoặc hệ thống gửi lại thao tác hoàn tất.  
**Thì** kết quả trước được nhận diện và tái sử dụng, không tạo số chứng thư hay hiện vật mới ngoài chính sách.

### AC5 — Không báo hoàn tất quá sớm

**Cho trước** chính sách yêu cầu cổng xác minh phải cập nhật trước khi đóng.  
**Khi** phát hành thành công nhưng cập nhật cổng thất bại.  
**Thì** hồ sơ còn bước chờ hoàn tất, có lỗi và trách nhiệm xử lý rõ ràng; văn bằng không bị gán sai là thu hồi vì lỗi kỹ thuật.

### AC6 — Chính sách thay đổi giữa chừng

**Cho trước** hồ sơ đang xét theo một phiên bản chính sách và có phiên bản mới hiệu lực.  
**Khi** cán bộ tiếp tục xử lý.  
**Thì** hệ thống áp dụng quy tắc chuyển tiếp đã được xác định, ghi rõ phiên bản cuối cùng và mọi đánh giá lại cần thiết; không tự đổi căn cứ mà không lưu dấu.

### AC7 — Đầu ra không lộ chứng cứ nhạy cảm

**Cho trước** một người được phép xác minh văn bằng qua cổng tra cứu.  
**Khi** văn bằng có chứng thư liên quan nhân thân.  
**Thì** người đó chỉ thấy thông tin được phép công bố và hướng dẫn kiểm chứng cần thiết, không tải được hồ sơ giấy tờ nội bộ.

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Gọi mọi đổi tên là lỗi in | Nhầm thông tin đúng tại lúc cấp với thay đổi về sau; chọn sai căn cứ và đầu ra | So bản in, sổ cấp, nguồn lúc cấp và ngày hiệu lực; phân loại trước khi chọn luồng |
| Đổi tên trên tệp đã ký rồi giữ cùng định danh | Che nội dung đã phát hành và làm mất khả năng xác thực bản cũ | Giữ nguyên tệp cũ; tạo đầu ra liên quan hoặc hồ sơ xử lý tiếp theo đúng chính sách |
| Tìm thấy tên giống rồi gộp người | Chuỗi tên không xác định được cùng chủ thể; có thể gắn bằng của người khác | Đối chiếu mã người, hồ sơ học, lần cấp và chứng cứ nối cũ - mới; thiếu căn cứ thì chờ xác minh |
| Sửa toàn bộ văn bằng và bảng điểm của người nộp | Một yêu cầu không bao phủ mọi lần cấp hay mọi loại tài liệu | Ghi danh sách đối tượng và trường thông tin được duyệt; phần ngoài phạm vi có nhánh xử lý riêng |
| Đổi nhân thân làm chạy lại tốt nghiệp hoặc nhân bản điểm | Lẫn dữ liệu hiển thị với căn cứ học thuật | Giữ nguyên chương trình, quyết định tốt nghiệp, lần đăng ký/lần thi và công nhận tín chỉ; kiểm tập định danh trước/sau |
| Dùng dấu duyệt cũ cho nội dung chứng thư đã sửa | Người có thẩm quyền chưa duyệt chính phiên bản chuẩn bị phát hành | Khóa phiên bản nội dung và căn cứ; phát hiện thay đổi thì dừng phát hành và trình lại phần bị ảnh hưởng |
| Cổng cập nhật lỗi nên tạo một chứng thư mới | Lẫn lỗi hoàn tất với thất bại phát hành, gây số chứng thư trùng | Đối soát CT đã phát hành; thử lại đúng tác vụ và giữ trạng thái phần còn lỗi, không phát hành lại tùy tiện |
| Tự gửi giấy tờ đổi tên cho nhà tuyển dụng | Nhầm yêu cầu trả kết quả cho chủ bằng với quyền chia sẻ cho bên thứ ba | Xác định đúng người nhận, loại đầu ra và căn cứ cho phép; chỉ chia sẻ phần được duyệt và giữ giấy tờ nội bộ được phân quyền |

## Bài thực hành

Bốn bài dưới đây là bốn hồ sơ độc lập, dùng chính sách giả định nêu trong từng đề; không cộng dồn dữ kiện giữa các bài.

### Bài 1. Sai từ lúc cấp hay thay đổi về sau?

Trường X có bản ghi cấp VB-X-01 và nguồn nhân thân hợp lệ lúc cấp đều ghi **Lê Anh Nam**, nhưng bản giấy đã phát hành ghi **Lê Ánh Nam**. Cán bộ đã đối chiếu đúng người và bản giấy; không có quyết định đổi tên sau cấp. DC-X-v1 cho phép nhánh sai hiện vật đi qua quyết định xử lý và ghi chú liên kết sổ cấp; loại hiện vật mới, nếu có, phải được quyết định riêng. Người nộp yêu cầu “đổi tên và cấp một bằng mới”.

Yêu cầu: phân loại, nêu nguồn phải giữ, đầu ra hiện đã có căn cứ để đề xuất và điều chưa được hứa; ghi ít nhất hai thông tin học thuật không được tự đổi.

### Bài 2. Hai hồ sơ trùng tên, chứng cứ chưa nối được

Người nộp khai tên hiện tại Trần Minh An, đề nghị xử lý VB-Y-02 từng mang tên Trần An. Kho dữ liệu có P-Y02, chủ VB-Y-02, và P-Y03, một người khác cũng mang tên Trần Minh An. Giấy tờ hiện tại chưa được xác minh là nối tới P-Y02. DC-Y-v2 yêu cầu chứng cứ cùng người trước khi trình duyệt. Chưa có dấu hiệu nào khác cho phép kết luận gian dối.

Yêu cầu: xác định bước xử lý, hai hành vi phải chặn và thông tin cần được người có trách nhiệm xác minh; viết một thông báo ngắn không kết tội người nộp hoặc lộ hồ sơ P-Y03.

### Bài 3. Nội dung thay đổi sau duyệt, trước phát hành

Hồ sơ Z-03 đã xác định đúng người và VB-Z-03. DC-Z-v3 chỉ cho phát hành đúng nội dung và căn cứ đã duyệt. Bản chứng thư D1 dùng tên **Phạm Mai Linh** từ chứng cứ E1 được phê duyệt. Trước phát hành, người nộp đề nghị tên **Phạm Mai Lan** và tải lên E2; E2 chưa được xác minh, chưa có kết luận thay E1. D1 chưa được phát hành.

Yêu cầu: nêu điều kiện phát hành còn thiếu, hành động với D1/E1/E2 và các dấu vết cần giữ. Không giả định E2 có giá trị chỉ vì được nộp sau.

### Bài 4. Thiết kế hoàn tất không trùng và đúng quyền chia sẻ

Hồ sơ K-04 có chứng thư CT-K04 đã phát hành hợp lệ cho VB-K04. DC-K-v1 yêu cầu sổ cấp, kho chứng thư, cổng xác minh và việc trả kết quả cho chủ bằng đều có xác nhận trước đóng. Sổ cấp và kho đã thành công; cổng đang lỗi; việc trả kết quả cho chủ bằng chưa có bằng chứng. Cán bộ nhận lại hai thông báo giống hệt về lần phát hành CT-K04. Chủ bằng còn đề nghị gửi nhà tuyển dụng nhưng chưa có thông tin người nhận và phạm vi được phép.

Yêu cầu: lập bảng bốn nghĩa vụ với trạng thái và hành động; viết ít nhất ba tiêu chí Given–When–Then phủ gửi lặp, đóng hồ sơ và chia sẻ bên thứ ba. Chỉ rõ thứ gì được thử lại và thứ gì không được tạo thêm.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** Đây là sai hiện vật tại lúc cấp theo chứng cứ đã cho, không phải thay đổi nhân thân về sau. Giữ bản giấy đã phát hành, nguồn lúc cấp và bản ghi đúng, cùng bằng chứng đối chiếu. Đề xuất quyết định xử lý nhánh sai hiện vật và ghi chú liên kết theo DC-X-v1; chưa hứa loại hiện vật mới nếu chưa có quyết định cho phép. Không đổi quyết định công nhận tốt nghiệp, chương trình áp dụng, điểm hoặc tín chỉ, vì chưa có yêu cầu/căn cứ học thuật nào.
2. **Bài 2:** Giữ hồ sơ chờ xác minh cùng người, không trình phê duyệt và không gộp P-Y02 với P-Y03. Cần kiểm chứng liên kết tên Trần An với giấy tờ hiện tại của chủ VB-Y-02, đúng hồ sơ học và lần cấp; người có trách nhiệm xử lý chứng cứ phải được phân quyền. Thông báo mẫu: “Hồ sơ chưa đủ căn cứ nối thông tin hiện tại với lần cấp VB-Y-02. Vui lòng bổ sung hoặc làm rõ chứng cứ theo hướng dẫn của đơn vị xử lý.” Không nêu tên hoặc giấy tờ của người còn lại.
3. **Bài 3:** Không phát hành D1 với tên mới tự sửa và không dùng dấu duyệt E1 như đã duyệt E2. Giữ D1/E1 cùng dấu duyệt lịch sử; ghi đề nghị thay đổi và E2 là nguồn chờ xác minh. Đánh giá tác động theo DC-Z-v3, xác minh E2 rồi trình lại đúng nội dung nếu thay đổi được chấp nhận; nếu không, có kết luận xử lý yêu cầu thay đổi trước khi tiếp tục theo chính sách. Lưu người nộp, thời điểm nhận, bản nội dung trước/sau, kết luận và chủ thể phê duyệt.
4. **Bài 4:** Sổ cấp: đã xác nhận, giữ liên kết tới CT-K04; kho: đã xác nhận, bảo toàn đúng tệp đã phát hành; cổng: chưa hoàn tất, thử lại cập nhật cùng CT-K04; trả chủ bằng: chưa xác nhận, tổ chức giao/trả theo quyền và ghi bằng chứng. Hồ sơ chưa được đóng. **Given** hai tin cùng CT-K04 đã phát hành, **When** xử lý lại, **Then** không tạo số chứng thư mới mà đối soát tác vụ còn thiếu. **Given** cổng còn lỗi hoặc chưa có bằng chứng trả, **When** yêu cầu đóng, **Then** giữ bước hoàn tất và chỉ rõ trách nhiệm. **Given** đề nghị gửi nhà tuyển dụng chưa đủ người nhận/phạm vi/căn cứ, **When** chuẩn bị chia sẻ, **Then** giữ yêu cầu riêng chờ làm rõ, không gửi bộ chứng cứ nhân thân. Thử lại đồng bộ hay giao kết quả không phải phát hành một CT thứ hai.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tên hiện hành khác tên trên văn bằng không tự chứng minh văn bằng đã cấp sai?
2. Vì sao cần lưu cả mã người và mã lần cấp trong một yêu cầu đính chính?
3. Chính sách tại thời điểm cấp và chính sách xử lý hiện tại trả lời hai nhóm câu hỏi nào?
4. “Đã phê duyệt”, “đã phát hành” và “đã đóng” có thể thay bằng một cờ hoàn tất không? Vì sao?
5. Việc đổi tên có cho phép chọn lại điểm học lại, phúc khảo hoặc tín chỉ công nhận không?
6. Vì sao giữ chứng cứ phục vụ truy vết không đồng nghĩa có quyền công khai tên cũ và giấy tờ nhân thân?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Tên có thể đúng theo nguồn có căn cứ tại thời điểm cấp rồi mới thay đổi về sau. Phải so thời điểm và phạm vi hiệu lực, không suy lỗi từ dữ liệu hiện tại.
2. Mã người nối lịch sử của cùng chủ thể; mã lần cấp khoanh đúng văn bằng cần xử lý. Chỉ dùng tên hoặc chỉ dùng mã người có thể nhầm người trùng tên hoặc lan thay đổi sang bằng khác.
3. Chính sách lúc cấp giúp đối chiếu căn cứ, nội dung và loại lần cấp gốc; chính sách xử lý hiện tại xác định thẩm quyền, thủ tục và đầu ra được phép, cùng quy tắc chuyển tiếp. Không tự dùng bản mới để viết lại lịch sử.
4. Không. Duyệt là chấp thuận nội dung, phát hành tạo đầu ra theo điều kiện của loại đó, còn đóng phụ thuộc các nghĩa vụ hoàn tất. Gộp một cờ che được lỗi đồng bộ hoặc báo đã cấp dù chưa có tài liệu.
5. Không trong phạm vi một xử lý nhân thân. Kết quả học vụ và chương trình đã có căn cứ riêng; phát hiện sai phải mở luồng học thuật có thẩm quyền, giữ liên kết chứ không sửa cùng giao dịch.
6. Quyền xem nội bộ phục vụ mục đích cụ thể khác quyền chia sẻ bên ngoài. Lưu đủ chứng cứ không làm mọi người được tải giấy tờ; mỗi đầu ra phải theo phạm vi và căn cứ chia sẻ đã xác định.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Yêu cầu nêu đúng người, hồ sơ chương trình, lần cấp và trường thông tin thuộc phạm vi.
- [ ] Chứng cứ nối thông tin cũ - mới được xác minh, không chỉ dựa vào tên giống hoặc bản tải lên.
- [ ] Đã phân loại sai lúc cấp, thay đổi sau cấp, chỉ cập nhật hiện hành hay chưa đủ căn cứ.
- [ ] Lưu đúng chính sách cấp gốc, xử lý hiện tại và chuyển tiếp; không lấy một đường dẫn thay cho phiên bản.
- [ ] Đầu ra đề xuất được chính sách và thẩm quyền cho phép, không suy từ tùy chọn người nộp.
- [ ] Nội dung đã duyệt khớp nội dung chuẩn bị phát hành; thay đổi trọng yếu phải được xem xét lại.
- [ ] Bản ghi và hiện vật gốc còn truy xuất được; quan hệ với đầu ra mới và giá trị trước/sau được bảo toàn.
- [ ] Chương trình, quyết định tốt nghiệp, lần đăng ký/lần thi và tín chỉ công nhận không bị đổi hoặc nhân bản ngầm.
- [ ] Phát hành lặp được nhận diện theo đúng yêu cầu/đầu ra, không sinh số hoặc hiện vật ngoài chính sách.
- [ ] Mỗi nơi nhận và việc trả kết quả có trạng thái/bằng chứng riêng trước khi đóng theo quy tắc áp dụng.
- [ ] Chia sẻ với nhà tuyển dụng được xét riêng về người nhận, nội dung và căn cứ; không mặc định gửi giấy tờ nội bộ.
- [ ] Hồ sơ chờ xác minh, không chấp thuận hoặc rút yêu cầu vẫn có lý do, trách nhiệm và lịch sử được phép lưu.

## 13. Bộ đầu ra phân tích nên có

Một đặc tả đủ dùng cho chủ đề này nên có:

1. Danh sách loại yêu cầu, phạm vi và thuật ngữ thống nhất.
2. Ma trận chính sách theo cơ sở, loại văn bằng, thời kỳ cấp và phiên bản xử lý.
3. Bảng quyết định cho sai lúc cấp, đổi về sau, cập nhật hồ sơ và chưa đủ căn cứ.
4. Mô hình liên kết người, hồ sơ học, quyết định tốt nghiệp, lần cấp và đầu ra xử lý.
5. Luồng trạng thái hồ sơ, tách khỏi tình trạng hiện vật văn bằng.
6. Danh mục chứng cứ tối thiểu, quyền truy cập và nguyên tắc lưu giữ.
7. Ma trận tác động tới bảng điểm, sổ cấp, cổng xác minh và các tài liệu đã phát hành.
8. Tiêu chí chấp nhận cho bảo toàn lịch sử, không trùng đầu ra, không thay đổi học vụ và không lộ dữ liệu.

Điểm cốt lõi không phải đổi một chuỗi tên trong cơ sở dữ liệu. Đó là quản lý một kết luận có căn cứ về **cùng một người, đúng một lần cấp, đúng phạm vi được phép và đúng chính sách của cơ sở**, trong khi giữ nguyên lịch sử đào tạo và khả năng kiểm chứng văn bằng.

## Tài liệu tham khảo

Các tình huống Trường A, X, Y, Z và K là giả định học tập. Khi xử lý thực tế phải đối chiếu văn bản sửa đổi, thay thế, phạm vi áp dụng, chuyển tiếp và quy định của cơ sở cho đúng loại văn bằng và thời điểm; không dùng chính sách giả định như hướng dẫn thủ tục pháp lý.

1. **Bộ Giáo dục và Đào tạo, Thông tư 10/2026/TT-BGDĐT, Quy chế văn bằng, chứng chỉ của hệ thống giáo dục quốc dân.** Tra phạm vi quản lý văn bằng, sổ cấp và các trường hợp xử lý thông tin để xác định đúng thẩm quyền, hồ sơ và loại đầu ra; không suy mọi thay đổi nhân thân đều cho cấp lại. [Trang văn bản trên Cổng Chính phủ](https://vanban.chinhphu.vn/?docid=217140&pageid=27160).
2. **Quốc hội, Bộ luật Dân sự số 91/2015/QH13.** Tra quy định về họ tên, thay đổi họ tên và quan hệ nhân thân để phân biệt căn cứ thay đổi tên với quyền xử lý một văn bằng cụ thể; phải đọc cùng quy định chuyên ngành áp dụng, không lấy việc đổi tên làm quyết định thay kết quả đào tạo. [Trang văn bản trên Cổng Chính phủ](https://vanban.chinhphu.vn/?docid=183188&pageid=27160).
3. **W3C, PROV-Overview: An Overview of the PROV Family of Documents.** Tra mô hình nguồn gốc dữ liệu, hoạt động xử lý, chủ thể chịu trách nhiệm và quan hệ phiên bản để thiết kế dấu vết giữa ảnh nhân thân lúc cấp, dữ liệu hiện hành và chứng thư; đây là nguồn tham khảo mô hình, không thay quy chế văn bằng. [Tài liệu W3C](https://www.w3.org/TR/prov-overview/).
