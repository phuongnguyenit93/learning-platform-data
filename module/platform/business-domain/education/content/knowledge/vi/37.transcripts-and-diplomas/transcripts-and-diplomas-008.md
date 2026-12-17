# Cấp bản sao hoặc xác nhận từ sổ gốc

> **Trọng tâm bài học:** Chọn đúng loại tài liệu, nguồn có thẩm quyền và người được nhận trước khi cấp bản sao hoặc xác nhận từ sổ gốc. **Nguyên tắc cốt lõi:** Mỗi tài liệu phải bám vào nội dung và phiên bản đã được duyệt, còn thay đổi nguồn hoặc lỗi giao nhận phải được xử lý riêng mà không xóa lịch sử lần cấp.

## Mục tiêu học tập

- Phân biệt bản sao từ sổ gốc, chứng thực từ bản chính, xác nhận kết quả học tập và cấp lại văn bằng.
- Xác định nguồn, phạm vi thẩm quyền và phiên bản chính sách cho từng đầu ra của cùng một yêu cầu.
- Kiểm chứng riêng quyền nộp, quyền nhận và mức dữ liệu được phép chia sẻ.
- Thiết kế điểm chặn khi nguồn đổi trước phát hành, khi tra cứu chưa đủ hoặc khi căn cứ đại diện không phù hợp.
- Lập bộ kết quả và tiêu chí đối soát cho phát hành, giao nhận, thao tác lặp và xử lý sai sót sau giao.

## 1. Mục tiêu và ranh giới nghiệp vụ

Trong chương **Bảng điểm và văn bằng** của BUSINESS_DOMAIN_EDUCATION, bài này phân tích cách cơ sở đào tạo tiếp nhận, kiểm tra, phê duyệt và giao **bản sao hoặc xác nhận dựa trên sổ gốc**. Trọng tâm không phải thiết kế biểu mẫu chung mà là chứng minh được ba điều:

1. Cơ sở đào tạo có thẩm quyền xử lý yêu cầu này.
2. Nội dung cấp ra có căn cứ từ đúng hồ sơ gốc, đúng người và đúng phiên bản đã được phê duyệt.
3. Mỗi lần cấp có thể truy vết, kể cả khi dữ liệu nguồn được đính chính hoặc kết quả đã giao cần thu hồi.

Việc một người mất bằng, cần hồ sơ xin việc hoặc muốn chứng minh đã tốt nghiệp không tự động quyết định loại tài liệu được cấp. Hệ thống phải phân loại nhu cầu trước, sau đó đối chiếu loại dịch vụ và chính sách của cơ sở đào tạo.

Bài học dùng **Trường Minh Sơn**, **khóa K2022**, chương trình **CT-K2022-v1** và chính sách nội bộ giả định **MS-SG-2026.1** làm ví dụ. Tất cả tên, mã, mốc thời gian xử lý và quy tắc minh họa đều là dữ liệu học tập, không phải quy định pháp luật hoặc hướng dẫn áp dụng chung. Khi triển khai thực tế, cần xác định văn bản điều chỉnh, cơ quan có thẩm quyền, phạm vi áp dụng và phiên bản chính sách của chính cơ sở đó.

## 2. Phân biệt các sản phẩm dễ bị gọi chung là “bản sao”

| Sản phẩm/yêu cầu | Căn cứ nghiệp vụ | Không được suy diễn thành |
|---|---|---|
| Bản sao được cấp từ sổ gốc | Mục ghi hợp lệ trong sổ gốc do đơn vị có thẩm quyền quản lý; loại bản sao phải được chính sách cho phép | Bản chụp bất kỳ có đóng dấu; một bằng gốc mới |
| Xác nhận thông tin từ sổ gốc | Các thông tin cụ thể cơ sở được phép xác nhận từ mục ghi gốc | Quyết định công nhận tốt nghiệp mới; bảo đảm mọi bên nhận đều chấp nhận tài liệu |
| Sao/chứng thực từ bản chính do người yêu cầu xuất trình | Một quy trình khác, có đối tượng kiểm tra và thẩm quyền riêng | Cấp bản sao từ sổ gốc chỉ vì có ảnh chụp bằng |
| Cấp lại hoặc thay thế văn bằng | Một nghiệp vụ riêng nếu được quy định cho phép, với căn cứ và kiểm soát riêng | Tự động thực hiện khi người học báo mất bằng |
| Cấp bảng điểm hoặc xác nhận kết quả học tập | Nguồn kết quả học tập chính thức và quy tắc lập bảng điểm của cơ sở | Xác nhận từ sổ văn bằng nếu sổ đó không chứa chi tiết điểm |
| Đính chính dữ liệu trong sổ | Quy trình sửa sai có quyết định/căn cứ và lịch sử thay đổi | Sửa thông tin ngay trên bản sao để “khớp giấy tờ hiện tại” |

**Nguyên tắc phân tích:** tên gọi trên giao diện phải phản ánh đúng sản phẩm. Không tạo một nút “Cấp lại bằng” rồi dùng cùng quy trình cho mọi trường hợp.

Ví dụ, sổ cấp bằng chỉ ghi người được cấp, ngành, số hiệu văn bằng, số vào sổ và quyết định liên quan. Nếu người yêu cầu muốn xác nhận điểm của từng học phần, nhân viên không được coi sổ này là nguồn đủ để cấp bảng điểm. Yêu cầu phải được chuyển sang dịch vụ phù hợp, kèm giải thích phạm vi dữ liệu cần kiểm tra.

## 3. Xác định sổ nào là nguồn có thẩm quyền

### 3.1. Hồ sơ gốc không đồng nghĩa với một bảng dữ liệu đang có

Cần phân biệt:

- **Sổ gốc có thẩm quyền:** sổ thuộc phạm vi quản lý được xác định, có quy tắc ghi nhận, phê duyệt, lưu trữ và sử dụng.
- **Bản số hóa:** hình ảnh hoặc dữ liệu nhập lại từ sổ. Việc số hóa không tự làm cho mọi trường nhập trở thành nguồn chính thức.
- **Dữ liệu tra cứu:** chỉ mục để tìm số vào sổ, tên cũ hoặc niên khóa; có thể giúp tìm hồ sơ nhưng chưa đủ để kết luận nội dung cấp ra.
- **Ảnh văn bằng do người học gửi:** bằng chứng hỗ trợ tìm kiếm; không thay thế việc đối chiếu hồ sơ do đơn vị có trách nhiệm quản lý.
- **Dữ liệu vận hành đào tạo:** hồ sơ sinh viên, đăng ký học phần, điểm thi, học phí và xét tốt nghiệp. Đây không tự động là sổ gốc dùng cho mọi loại xác nhận.

Một hệ thống số cần chỉ rõ bản ghi điện tử có vai trò gì. Nếu dữ liệu đang được nhập lại và chưa đối chiếu, trạng thái “đã số hóa” không được sử dụng như trạng thái “đã xác minh với sổ gốc”.

### 3.2. Phạm vi quản lý sổ

Trước khi xử lý, cần trả lời:

- Sổ thuộc cơ sở, đơn vị tiền thân, cơ sở liên kết hay đơn vị khác?
- Cơ sở hiện tại có căn cứ tiếp nhận và quản lý sổ đó không?
- Sổ bao phủ loại văn bằng, hệ đào tạo và giai đoạn nào?
- Phần nào đã bàn giao; phần nào đang lưu giấy, lưu điện tử hoặc chưa tìm thấy?
- Ai có quyền xác nhận nội dung, ai có quyền ký và ai được tra cứu?

Nếu sổ của một đơn vị tiền thân được bàn giao, hồ sơ quản lý phải lưu căn cứ bàn giao. Không kết luận “không có dữ liệu” chỉ vì mã sinh viên không tồn tại trong phần mềm hiện tại.

## 4. Chủ thể, trách nhiệm và giới hạn quyền

| Chủ thể | Trách nhiệm chính | Giới hạn cần thể hiện trong hệ thống |
|---|---|---|
| Người có thông tin trong sổ | Gửi yêu cầu và cung cấp dữ kiện nhận diện cần thiết | Không tự sửa dữ liệu nguồn hoặc chọn nội dung trái với sổ |
| Người đại diện/người được ủy quyền | Nộp hoặc nhận kết quả trong phạm vi căn cứ đại diện được chấp nhận | Quyền nộp chưa chắc bao gồm quyền nhận; phải kiểm tra từng phạm vi |
| Bộ phận tiếp nhận | Phân loại dịch vụ, kiểm tra thành phần hồ sơ, thông báo bổ sung | Không tự phê duyệt nội dung học vụ chưa được xác minh |
| Đơn vị quản lý sổ | Tra cứu, đối chiếu, xác nhận mục ghi và tình trạng nguồn | Không sửa sổ bằng thao tác cấp bản sao |
| Đơn vị quản lý kết quả học tập | Làm rõ điểm, lần học, lần thi, phúc khảo hoặc công nhận tín chỉ khi có liên quan | Không dùng bảng điểm chưa chốt để thay cho nội dung sổ |
| Người phê duyệt/người ký | Quyết định cấp trong phạm vi được phân công, ủy quyền còn hiệu lực | Không ký ngoài cơ sở, loại tài liệu hoặc thời hạn được giao |
| Bộ phận giao nhận | Giao đúng người, đúng số lượng và kênh được duyệt | Không đổi người nhận chỉ dựa trên cuộc gọi không được xác minh |
| Bộ phận kiểm tra/giám sát | Kiểm tra dấu vết, sự cố và việc sử dụng quyền | Chỉ truy cập thông tin cần cho nhiệm vụ |

Trường hợp cơ cấu nhỏ cho phép một người đảm nhiệm nhiều vai trò, chính sách phải nêu rõ kiểm soát bù đắp. Hệ thống không nên mặc định mọi nơi đều có cùng mô hình “bốn mắt”, nhưng cũng không để người tiếp nhận tự đổi nguồn, tự ký và xóa dấu vết.

Doanh nghiệp tuyển dụng hoặc tổ chức bên ngoài không mặc nhiên có quyền yêu cầu tra cứu toàn bộ hồ sơ của người học. Yêu cầu từ bên thứ ba cần đi qua quy trình xác minh thẩm quyền và căn cứ chia sẻ phù hợp.

## 5. Hồ sơ đầu vào và cách tra cứu an toàn

### 5.1. Dữ kiện cần phân nhóm

| Nhóm | Ví dụ dữ kiện | Mục đích |
|---|---|---|
| Loại dịch vụ | Bản sao từ sổ; xác nhận một số thông tin; số lượng | Chọn đúng quy trình và mẫu được phép |
| Nhận diện người có thông tin | Họ tên khi học, thông tin nhận diện theo chính sách, mã sinh viên nếu có | Phân biệt người cùng tên, xử lý thay đổi thông tin |
| Dấu vết đào tạo | Khóa, ngành, thời gian tốt nghiệp dự kiến, số hiệu bằng/số vào sổ nếu biết | Thu hẹp phạm vi tìm kiếm, không biến thành điều kiện bắt buộc vô lý |
| Căn cứ đại diện | Người đại diện, phạm vi, hiệu lực, tài liệu chứng minh theo chính sách | Kiểm tra ai được nộp và ai được nhận |
| Nội dung xác nhận | Trường thông tin cần xác nhận, ngôn ngữ được hỗ trợ | Tránh cấp thừa dữ liệu hoặc xác nhận ngoài nguồn |
| Giao nhận | Người nhận, kênh, địa chỉ liên lạc cần thiết | Bảo đảm kết quả tới đúng đối tượng |
| Nghĩa vụ tài chính của dịch vụ | Khoản thu, miễn/giảm nếu chính sách có quy định | Tách phí dịch vụ khỏi nghĩa vụ học phí |

Chỉ thu thập thông tin cần thiết cho từng trường hợp. “Càng nhiều giấy tờ càng chắc” không phải quy tắc kiểm soát tốt. Cần có lý do cho mỗi dữ kiện bắt buộc, cách bảo vệ và thời hạn lưu.

### 5.2. Tìm kiếm khác với kết luận khớp

Quy trình tra cứu có thể trả về:

- Một mục ghi có đủ căn cứ đối chiếu.
- Nhiều ứng viên cần phân biệt.
- Một mục ghi có sai khác cần làm rõ.
- Chưa tìm thấy sau phạm vi tra cứu hiện tại.
- Nguồn lưu trữ chưa truy cập được hoặc thiếu phần hồ sơ.

“Không tìm thấy bằng phần mềm” khác với “đã kết luận không có mục ghi trong sổ thuộc phạm vi có thẩm quyền”. Khi cần tra sổ giấy hoặc kho bàn giao, hồ sơ phải lưu phạm vi đã tìm, kết quả và bước tiếp theo.

Không hiển thị danh sách người cùng tên cho người nộp tự chọn kèm toàn bộ dữ liệu cá nhân. Người có quyền thực hiện đối chiếu nội bộ; phản hồi ra ngoài chỉ nêu thông tin cần thiết.

## 6. Luồng xử lý từ tiếp nhận đến giao kết quả

```mermaid
flowchart TD
    A["Tiếp nhận nhu cầu và phạm vi yêu cầu"] --> B["Phân loại từng sản phẩm và nguồn có thẩm quyền"]
    B --> C["Kiểm tra quyền nộp, hồ sơ và phạm vi quản lý"]
    C --> D{"Đủ căn cứ tiếp tục?"}
    D -->|Chưa đủ| E["Yêu cầu bổ sung hoặc tra cứu nguồn lưu trữ"]
    E -->|Có chứng cứ mới| C
    D -->|Đã đủ| F["Đối chiếu nguồn và chốt nội dung dự thảo"]
    F --> G["Phê duyệt đúng tài liệu và phiên bản nguồn"]
    G --> H{"Nguồn và quyền ký còn phù hợp?"}
    H -->|Đã đổi| F
    H -->|Còn đúng| I["Phát hành, lưu định danh lần cấp"]
    I --> J["Kiểm tra riêng người nhận và kênh giao"]
    J --> K{"Có căn cứ giao hợp lệ và bằng chứng nhận?"}
    K -->|Chưa có| L["Giữ kết quả phát hành, xử lý giao nhận"]
    L --> J
    K -->|Đã có| M["Đối soát số bản và hoàn tất yêu cầu"]
    M --> N["Giữ lịch sử, tiếp nhận sự cố hoặc yêu cầu mới"]
```

Các nhánh chờ không tự trở thành từ chối. Khi có căn cứ từ chối hoặc rút hợp lệ, xử lý theo vòng đời yêu cầu ở mục 7, đồng thời giữ riêng tài liệu đã phát hành nếu có.

### Bước 1: Phân loại nhu cầu

Xác định người nộp cần bản sao, xác nhận, bảng điểm, đính chính hay cấp lại theo quy trình khác. Nếu không thuộc phạm vi dịch vụ, giải thích rõ thay vì tiếp nhận dưới một tên sai.

Kết quả bước này là một hồ sơ yêu cầu có mã riêng, loại dịch vụ và phiên bản chính sách được lựa chọn theo quy tắc áp dụng.

### Bước 2: Kiểm tra hồ sơ và quyền yêu cầu

Đối chiếu thành phần hồ sơ theo loại người nộp, loại kết quả và kênh nhận. Nếu cần bổ sung, ghi rõ:

- Thiếu hoặc mâu thuẫn ở mục nào.
- Cần làm rõ điều gì.
- Ai chịu trách nhiệm xử lý tiếp.
- Mốc xử lý nào tạm dừng, nếu chính sách cho phép tạm dừng.

Không dùng một trạng thái “chờ” cho cả thiếu giấy tờ, đang tra kho, chờ phê duyệt và chưa giao được.

### Bước 3: Tra cứu và xác minh nguồn

Liên kết yêu cầu với mục ghi gốc bằng định danh ổn định, không chỉ sao chép họ tên. Kiểm tra tình trạng nguồn: đã đối chiếu, đang có sai khác, có đính chính, có quyết định hủy/thu hồi liên quan hoặc chưa đủ căn cứ.

Nếu cần đối chiếu với đơn vị học vụ, mở việc xác minh có phạm vi cụ thể. Nhân viên cấp bản sao không được tự “sửa cho đúng” trong hồ sơ kết quả.

### Bước 4: Lập nội dung dự thảo

Dự thảo chỉ lấy các trường được phép từ phiên bản nguồn đủ điều kiện. Cần kiểm tra:

- Mẫu có đúng cơ sở và loại sản phẩm không?
- Họ tên và thông tin đào tạo lấy từ đâu?
- Số hiệu văn bằng, số vào sổ và số của lần cấp có bị lẫn không?
- Có ghi nhầm ngày cấp văn bằng gốc thành ngày cấp bản sao không?
- Nội dung xác nhận có vượt quá điều sổ ghi nhận không?
- Có chèn thêm thông tin cá nhân không cần thiết không?

Một yêu cầu xác nhận thông tin tốt nghiệp không tự cho phép thêm điểm từng môn, nợ học phí hoặc lịch sử kỷ luật.

### Bước 5: Phê duyệt, phát hành và ghi nhận lần cấp

Trước khi phát hành, kiểm tra lại quyền người ký và phiên bản nguồn. Nếu nguồn thay đổi từ lúc lập dự thảo, phải đánh giá lại, không ký dự thảo cũ theo quán tính.

Mỗi tài liệu được phát hành cần có định danh lần cấp, người ký, thời điểm phát hành, mẫu sử dụng và liên kết tới ảnh chụp dữ liệu nguồn đã duyệt. Cách đánh số theo từng bản hay theo bộ tài liệu phải được cơ sở quy định rõ để đối soát số lượng.

### Bước 6: Giao và đóng hồ sơ

Chỉ đánh dấu “đã giao” khi có bằng chứng phù hợp với kênh nhận, chẳng hạn xác nhận nhận trực tiếp hoặc sự kiện giao điện tử thành công theo quy trình.

**Đã phát hành**, **đã gửi** và **đã nhận** là ba sự kiện khác nhau. Nếu thư bị trả lại, tài liệu không quay về trạng thái “chưa từng phát hành”; hồ sơ chuyển sang xử lý giao nhận thất bại.

## 7. Mô hình trạng thái cần tách ba vòng đời

### 7.1. Trạng thái hồ sơ yêu cầu

| Trạng thái | Ý nghĩa | Hướng xử lý điển hình |
|---|---|---|
| Đã tiếp nhận | Có yêu cầu hợp lệ về mặt tiếp nhận, chưa kết luận đủ điều kiện cấp | Kiểm tra hồ sơ |
| Cần bổ sung | Thiếu thông tin hoặc quyền đại diện chưa rõ | Nhận bổ sung, kiểm tra lại |
| Đang xác minh nguồn | Đang tìm và đối chiếu mục ghi | Xác minh đủ hoặc chuyển xử lý sai khác |
| Cần làm rõ nguồn | Có mâu thuẫn chưa giải quyết được | Chờ đơn vị có thẩm quyền kết luận |
| Chờ phê duyệt | Hồ sơ và nội dung đã đủ để xem xét | Duyệt hoặc trả lại kèm lý do |
| Được duyệt | Đã cho phép phát hành nội dung xác định | Phát hành nếu các điều kiện vẫn còn đúng |
| Đang giao kết quả | Đã có tài liệu và đang xử lý giao nhận | Giao thành công hoặc xử lý thất bại |
| Hoàn tất | Đã giao theo yêu cầu và đối soát đầy đủ | Lưu hồ sơ, tiếp nhận yêu cầu mới nếu có |
| Từ chối/Đã rút | Kết thúc theo căn cứ từ chối hoặc yêu cầu rút được chấp nhận | Lưu lý do; không xóa các sự kiện đã xảy ra |

Nếu rút yêu cầu sau khi đã phát hành, phải xử lý tài liệu đã phát hành theo quy định, không chỉ đổi trạng thái hồ sơ thành “đã rút”.

### 7.2. Trạng thái tài liệu đã phát hành

Tài liệu có vòng đời riêng: **đang hiệu lực theo hồ sơ quản lý**, **bị thu hồi/hủy theo quyết định có thẩm quyền**, hoặc **được thay thế bằng tài liệu khác** nếu chính sách hỗ trợ. Việc có bản phát hành sau không mặc nhiên làm bản trước mất hiệu lực.

### 7.3. Trạng thái dữ liệu nguồn

Nguồn có thể là **đã xác minh**, **đang xử lý sai khác**, **đã có đính chính**, hoặc có tình trạng khác theo mô hình của cơ sở. Không dùng trạng thái hoàn tất của yêu cầu để chứng minh rằng nguồn luôn đúng trong tương lai.

Tách ba vòng đời giúp trả lời được: yêu cầu đã hoàn tất, nhưng tài liệu nào bị thu hồi và phiên bản nguồn nào đã thay đổi?

## 8. Quy tắc dữ liệu và các bất biến nghiệp vụ

Một mô hình tối thiểu có thể gồm:

| Đối tượng | Thuộc tính/liên kết quan trọng |
|---|---|
| Sổ gốc | Đơn vị quản lý, loại sổ, phạm vi niên khóa, căn cứ quản lý/bàn giao |
| Mục ghi trong sổ | Định danh mục ghi, người có thông tin, số vào sổ, dữ kiện gốc, tình trạng |
| Phiên bản/đính chính nguồn | Nội dung trước và sau, căn cứ, người phê duyệt, thời điểm có hiệu lực |
| Hồ sơ yêu cầu | Loại dịch vụ, người nộp, căn cứ đại diện, kênh nhận, chính sách áp dụng |
| Kết quả đối chiếu | Nguồn đã xem, trường đã kiểm tra, sai khác và kết luận |
| Dự thảo được duyệt | Mẫu, dữ liệu chụp tại thời điểm duyệt, phiên bản nguồn |
| Lần cấp/tài liệu | Mã phát hành, số lượng, người ký, ngày cấp, trạng thái, liên kết nguồn |
| Giao nhận | Người nhận đã xác minh, kênh, thời điểm, bằng chứng, sự cố |
| Nhật ký nghiệp vụ | Ai thực hiện hành động nào, khi nào, trên đối tượng nào và vì căn cứ gì |

Các bất biến nên kiểm chứng:

1. Mọi tài liệu phát hành phải truy ra được nguồn và phiên bản dữ liệu được dùng.
2. Một số vào sổ không bị dùng thay cho mã yêu cầu hoặc số của lần cấp.
3. Gửi lại cùng một thao tác do lỗi mạng không tạo thêm lần cấp ngoài ý muốn.
4. Cấp nhiều lần là hoạt động có thể hợp lệ; không chặn mọi yêu cầu mới chỉ vì đã cấp trước đó.
5. Dữ liệu dự thảo không được thay thế âm thầm dữ liệu của tài liệu đã phát hành.
6. Phí dịch vụ và học phí là hai nghĩa vụ khác nhau; không lấy một điều kiện chặn của nghiệp vụ xét tốt nghiệp để áp cho cấp từ sổ nếu chính sách không quy định.
7. Đính chính nguồn phải có căn cứ; không ghi đè rồi mất lịch sử.
8. Kết quả đã giao không bị xóa để làm số lượng báo cáo “đẹp hơn”.
9. Nhân viên chỉ được truy cập và xuất dữ liệu trong phạm vi nhiệm vụ.
10. Việc tra cứu công khai chỉ trả đúng mức thông tin được phép, không biến mã xác thực thành cửa tải toàn bộ hồ sơ.

Chống thao tác lặp khác với chống yêu cầu trùng: hai lần bấm gửi do lỗi mạng có thể là một yêu cầu; hai yêu cầu ở hai thời điểm khác nhau có thể là hai nhu cầu thật. Cần khóa đối soát và quy tắc nghiệp vụ, không chỉ so họ tên.

## 9. Liên hệ với kết quả học tập mà không làm sai phạm vi

### 9.1. Không trộn các khái niệm đào tạo

Khi xác nhận có liên quan đến điểm hoặc kết quả học tập, phải phân biệt:

- **Học phần:** đơn vị kiến thức trong chương trình, ví dụ HP-DB01.
- **Lớp học phần:** lần tổ chức giảng dạy cụ thể, ví dụ DB01-HK1-2024-02.
- **Kỳ học:** khoảng thời gian đào tạo được định danh.
- **Lần đăng ký:** quan hệ một người học đăng ký một lớp học phần ở một lần cụ thể.
- **Lần thi:** một sự kiện đánh giá gắn với quy định và lần học tương ứng; không đồng nhất với lần đăng ký.

Ví dụ, sinh viên học lại HP-DB01 ở kỳ sau tạo thêm lần đăng ký. Một kỳ thi lại có thể thuộc lần đăng ký cũ nếu chính sách cho phép. Hai sự kiện này không được gộp thành một “điểm mới nhất” rồi ghi ra xác nhận.

### 9.2. Vai trò của chương trình theo khóa và phiên bản chính sách

Chương trình CT-K2022-v1 và chính sách học vụ của khóa K2022 quyết định cách ghi nhận học lại, dùng điểm sau phúc khảo hoặc công nhận tín chỉ trong kết quả chính thức. Những quyết định này thuộc nghiệp vụ học vụ, không được nhân viên cấp từ sổ tính lại tùy ý.

Điều kiện tiên quyết, trùng lịch, tranh suất cuối và danh sách chờ được kiểm soát ở giai đoạn đăng ký học phần. Một bản sao từ sổ không tạo hoặc hợp thức hóa lần đăng ký chưa từng được chấp nhận. Nếu phát hiện dữ liệu nguồn có vấn đề từ các giai đoạn đó, mở quy trình xác minh nguồn với đơn vị có thẩm quyền.

Tương tự, bản sao văn bằng không được tự động thay đổi vì có một kết quả thi vừa nhập. Cần xác định kết quả đó đã được chốt theo đúng chính sách, có làm thay đổi quyết định liên quan hay không và có dẫn tới đính chính nguồn hay không.

### 9.3. Ba trường hợp cần tách

- **Có kết quả phúc khảo chưa chốt:** không tự dùng điểm dự kiến. Xác nhận theo nguồn được phép hoặc chờ xử lý nếu nội dung yêu cầu chịu ảnh hưởng và chính sách yêu cầu.
- **Có tín chỉ được công nhận:** ghi đúng thông tin mà nguồn chính thức và mẫu cho phép; không bịa điểm số cho tín chỉ chỉ có kết quả đạt/công nhận.
- **Nguồn có mâu thuẫn giữa sổ và hệ thống điểm:** không chọn nguồn thuận tiện hơn. Xác định nguồn có thẩm quyền cho sản phẩm đó và xử lý sai khác bằng quy trình được quy định.

## 10. Bảng quyết định cho các ngoại lệ thường gặp

| Tình huống | Cách phân tích | Kết quả xử lý phù hợp |
|---|---|---|
| Người nộp không nhớ số vào sổ | Có đủ dữ kiện khác để tìm và đối chiếu không? | Tra cứu theo quy trình, không mặc định từ chối |
| Có hai người trùng họ tên và ngành | Có dấu vết đủ để phân biệt không? | Chờ đối chiếu; không cho người nộp xem dữ liệu người khác |
| Họ tên trên giấy tờ hiện tại khác mục ghi | Thay đổi hợp lệ hay sai sót ban đầu? Căn cứ nào cho phép phản ánh? | Xác minh; chuyển đính chính hoặc áp dụng quy tắc ghi nhận đã được duyệt |
| Sổ chưa số hóa | Ai giữ sổ giấy, thời gian tra cứu được quy định ra sao? | Mở việc tra cứu; chưa kết luận không tồn tại |
| Người được ủy quyền được nộp nhưng không được nhận | Phạm vi đại diện có bao gồm nhận kết quả không? | Tiếp nhận trong phạm vi cho phép; xác định người nhận hợp lệ |
| Đã có bản sao trước đó | Yêu cầu mới có hợp lệ và có dấu hiệu gửi lặp không? | Cấp lần mới hoặc xử lý lặp theo căn cứ, không mặc định chặn |
| Nguồn đổi sau khi duyệt nhưng trước khi ký | Dự thảo còn đúng với nguồn có hiệu lực không? | Dừng phát hành và đối chiếu lại |
| Phát hiện lỗi sau khi giao | Lỗi ở bản phát hành hay ở nguồn? Ai có thẩm quyền xử lý? | Mở hồ sơ sự cố, quyết định thu hồi/thay thế/đính chính phù hợp |
| Chỉ có bảng điểm tạm | Có đủ căn cứ cho loại xác nhận đang yêu cầu không? | Không dùng bảng tạm làm nguồn chính thức nếu chưa được cho phép |
| Bên nhận muốn thêm nội dung không có trong sổ | Cơ sở có nguồn và thẩm quyền khác để xác nhận không? | Chuyển dịch vụ phù hợp hoặc giải thích không thể xác nhận phần đó |

Mỗi kết luận từ chối cần có lý do và người chịu trách nhiệm. Không dùng thông báo “không hợp lệ” cho mọi trường hợp vì người nộp không biết phải bổ sung gì hoặc khiếu nại ở đâu.

## 11. Sản phẩm mẫu: yêu cầu bản sao và yêu cầu xác nhận điểm

### 11.1. Dữ kiện

Theo chính sách giả định MS-SG-2026.1 của Trường Minh Sơn:

- Dịch vụ BS-SG cấp bản sao thông tin văn bằng từ mục ghi đã được đối chiếu.
- Dịch vụ XN-HT xác nhận kết quả học tập từ hồ sơ kết quả đã chốt; không dùng sổ văn bằng để suy ra điểm.
- Người đại diện phải có phạm vi phù hợp cho việc nộp và nhận.
- Mọi dự thảo phải được kiểm tra lại nếu phiên bản nguồn thay đổi trước lúc phát hành.

Người học An, mã SV-K22-014, thuộc khóa K2022, chương trình CT-K2022-v1. Mục ghi SG-VB-2026/014 lưu thông tin văn bằng của An; bản số hóa đã được đối chiếu với sổ do trường quản lý. Không có đính chính đang chờ xử lý.

An nộp yêu cầu R-301: một bản sao từ sổ và một xác nhận điểm học phần HP-DB01. Dữ liệu học tập có:

| Đối tượng | Dữ kiện |
|---|---|
| Lần đăng ký DK-01 | HP-DB01, lớp DB01-HK1-2023-01, kỳ HK1-2023 |
| Lần thi T-01 | Thuộc DK-01, kết quả không đạt đã chốt |
| Lần đăng ký DK-02 | Học lại HP-DB01, lớp DB01-HK1-2024-02, kỳ HK1-2024 |
| Lần thi T-02 | Thuộc DK-02, điểm công bố ban đầu 6,0 |
| Hồ sơ phúc khảo PK-02 | Gắn với T-02; kết quả sau phúc khảo 6,5 đã được phê duyệt và chốt |
| Quy tắc học vụ của ví dụ | Chính sách HV-K22-v3 cho CT-K2022-v1 dùng kết quả lần học lại đã chốt cho điểm tổng kết học phần |

Mục ghi SG-VB-2026/014 không chứa chi tiết các lần học hoặc điểm HP-DB01. Anh của An nộp hồ sơ; căn cứ đại diện được chấp nhận trong ví dụ chỉ cho phép **nộp**, không cho phép **nhận**.

### 11.2. Câu hỏi tự phân tích

1. Có thể gộp cả hai đầu ra thành “hai bản sao từ sổ” không?
2. Ai có thể nhận kết quả theo dữ kiện hiện có?
3. Điểm 6,5 có được lấy trực tiếp từ sổ văn bằng không?
4. Nếu nguồn đổi sau phê duyệt, nhân viên có được tiếp tục ký bản cũ vì đã thu phí không?
5. Hệ thống cần lưu liên kết nào để giải thích nguồn của từng đầu ra?

### 11.3. Tự đối chiếu

<details>
<summary>Xem phân tích năm câu hỏi của tình huống R-301</summary>

- Cần phân loại thành hai nhu cầu dịch vụ. BS-SG dựa vào SG-VB-2026/014; XN-HT phải kiểm tra hồ sơ học tập và chính sách áp dụng.
- Anh của An được nộp trong phạm vi đã xác minh nhưng chưa được nhận. Cần An nhận hoặc bổ sung căn cứ nhận hợp lệ theo quy trình, không tự mở rộng phạm vi.
- Điểm 6,5 là kết quả học tập đã chốt theo dữ kiện ví dụ, không phải nội dung có trong sổ văn bằng. Nếu mẫu XN-HT cho phép, nguồn của điểm phải liên kết tới DK-02, T-02, PK-02 và kết quả chính thức theo HV-K22-v3.
- DK-01/T-01 vẫn là lịch sử học tập. Không xóa lần không đạt chỉ vì xác nhận hiện tại dùng điểm sau học lại.
- Thu phí không thay thế điều kiện đúng nguồn. Khi nguồn thay đổi, dự thảo chịu ảnh hưởng phải được đối chiếu lại trước phát hành.
- Mỗi đầu ra cần truy ra được loại dịch vụ, mẫu, nguồn, phiên bản chính sách, nội dung được duyệt, người ký và lần cấp. Hồ sơ giao nhận phải thể hiện đúng người được nhận.

</details>

Tình huống cho thấy cùng một người, cùng một yêu cầu tiếp nhận và cùng một học phần vẫn có thể dẫn tới các nguồn và quy tắc khác nhau. Ranh giới nguồn quan trọng hơn sự thuận tiện của việc in chung.

### 11.4. Phiếu bàn giao và nhánh hoàn tất đầu-cuối

Phiếu KS-R301-01 dưới đây là sản phẩm phân tích cho đúng yêu cầu của An, không phải văn bằng hay mẫu xác nhận pháp lý. Để mô tả trọn luồng, bổ sung giả định rằng nguồn sổ đã đối chiếu có mã phiên bản SG-v1, nguồn học tập đã chốt là HT-v1 và mẫu của từng dịch vụ đã được người có thẩm quyền chấp thuận. Các mã phiên bản chỉ phục vụ truy vết trong bài; không tự bổ sung số hiệu văn bằng hoặc dữ kiện nhân thân chưa có trong đề.

| Thành phần kiểm soát | Đầu ra bản sao BS-301 | Đầu ra xác nhận XN-301 |
|---|---|---|
| Đối tượng và yêu cầu | R-301; SV-K22-014; K2022; CT-K2022-v1 | Cùng R-301 và cùng hồ sơ chương trình, nhưng là sản phẩm riêng |
| Loại dịch vụ và chính sách | BS-SG; MS-SG-2026.1 | XN-HT; MS-SG-2026.1; HV-K22-v3 cho nội dung học tập |
| Nguồn được phép | SG-VB-2026/014, bản đã đối chiếu SG-v1 | Hồ sơ kết quả HT-v1, liên kết DK-02, T-02, PK-02 và kết quả chính thức |
| Nội dung được đưa ra | Đúng các trường văn bằng có trong mục ghi, nằm trong mẫu BS-SG được duyệt; không thêm điểm HP-DB01 | HP-DB01: điểm tổng kết 6,5 theo kết quả phúc khảo đã chốt; không suy từ sổ văn bằng |
| Lịch sử không được sửa | Mục ghi SG-VB-2026/014 không đổi chỉ vì phát sinh bản sao | DK-01/T-01 không đạt vẫn giữ trong hồ sơ; việc xác nhận hiện hành không xóa lịch sử |
| Người nộp và người nhận | Anh của An được nộp theo căn cứ đã cho; chưa được nhận | Kiểm tra quyền nhận cho sản phẩm này, không tự dùng quyền nộp thay quyền nhận |
| Điều kiện trước phát hành | Đúng nguồn SG-v1, mẫu và quyền ký; đối chiếu lại nếu nguồn đổi | Đúng nội dung HT-v1, phạm vi xác nhận và quyền ký; đối chiếu lại phần chịu ảnh hưởng nếu nguồn đổi |
| Dấu vết của lần cấp | Mã BS-301, bản nội dung được duyệt, nguồn SG-v1, người ký và thời điểm thực tế | Mã XN-301, bản nội dung được duyệt, nguồn HT-v1, người ký và thời điểm thực tế |
| Bằng chứng kết thúc | Đúng số bản yêu cầu và giao cho người đủ quyền theo kênh được duyệt | Giao đúng đầu ra XN-301; lưu bằng chứng riêng để không coi một lần giao là đã giao cả hai |

**Nhánh hoàn tất minh họa.** Giả định An trực tiếp nhận, danh tính và quyền nhận được kiểm tra hợp lệ, các nguồn không đổi, từng nội dung được phê duyệt và ký đúng thẩm quyền. Khi đó ghi hai đầu ra đã phát hành BS-301/XN-301, sau đó mới ghi sự kiện giao từng đầu ra cho An. Chỉ hoàn tất R-301 khi hai đầu ra được đối soát đủ; không ghi thời điểm nhận bằng thời điểm tạo dự thảo hoặc coi người anh đã nhận thay.

**Ba lựa chọn thiết kế cần bảo vệ:**

1. **Một yêu cầu nhưng tách đầu ra và nguồn.** R-301 vẫn là một hồ sơ tiếp nhận, song hai sản phẩm có căn cứ khác nhau; cách này ngăn lấy sổ văn bằng để xác nhận điểm hoặc đếm nhầm một yêu cầu thành hai người.
2. **Chốt nội dung và phiên bản cho từng lần cấp.** SG-v1 và HT-v1 giải thích vì sao BS-301 không chứa điểm, còn XN-301 ghi 6,5; dữ liệu mới không được âm thầm viết vào bản đã duyệt hay đã giao.
3. **Tách quyền nhận và bằng chứng giao khỏi quyền nộp.** Phạm vi đại diện hiện có chỉ cho người anh nộp; kiểm soát này tránh giao nhầm kết quả hoặc báo hoàn tất khi một trong hai đầu ra chưa tới đúng người.

**Ngoại lệ có kiểm soát.** Nếu HT-v2 xuất hiện trước phát hành, dừng dùng dự thảo XN-301 đang dựa vào HT-v1 để đối chiếu và phê duyệt lại phần chịu ảnh hưởng; chỉ tiếp tục BS-301 riêng nếu nguồn SG-v1 và các điều kiện của nó còn đúng, đồng thời chính sách cho phép giao tách. Nếu đã phát hành nhưng An chưa nhận được, giữ trạng thái phát hành và mở việc giao lại đúng người, không phát hành thêm chỉ vì gửi thất bại. Nếu phát hiện điểm hoặc dữ kiện nguồn sai sau giao, giữ tài liệu và nguồn đã dùng, chuyển hồ sơ xử lý đúng thẩm quyền, không tự sửa tệp đã giao.

## 12. Tiêu chí chấp nhận có thể kiểm chứng

### AC1: Cấp đúng từ nguồn đã xác minh

**Cho biết** yêu cầu BS-SG đủ hồ sơ, người yêu cầu hợp lệ, mục ghi thuộc phạm vi quản lý và đã xác minh.  
**Khi** người có thẩm quyền phê duyệt và phát hành.  
**Thì** nội dung đúng với phiên bản nguồn đã duyệt, có định danh lần cấp và không thay đổi mục ghi gốc.

### AC2: Không phát hành dự thảo đã lỗi thời

**Cho biết** dự thảo dựa trên nguồn phiên bản v1.  
**Khi** nguồn được đính chính hợp lệ thành v2 trước khi phát hành.  
**Thì** hệ thống ngăn phát hành dự thảo v1 và yêu cầu đối chiếu/phê duyệt lại phần chịu ảnh hưởng theo chính sách.

### AC3: Quyền nộp không tự trở thành quyền nhận

**Cho biết** người đại diện chỉ được nộp hồ sơ.  
**Khi** người đó yêu cầu nhận kết quả.  
**Thì** hệ thống không ghi nhận giao thành công nếu chưa có căn cứ nhận phù hợp.

### AC4: Không xác nhận nội dung ngoài nguồn

**Cho biết** sổ văn bằng không chứa điểm từng học phần.  
**Khi** yêu cầu có nội dung xác nhận điểm.  
**Thì** phần đó được phân loại sang quy trình xác nhận kết quả học tập hoặc phản hồi giới hạn, không tự điền từ dữ liệu chưa được xác minh.

### AC5: Thao tác lặp không tạo thêm lần cấp

**Cho biết** một lệnh phát hành đã hoàn tất nhưng phản hồi mạng bị gián đoạn.  
**Khi** cùng thao tác được gửi lại với cùng khóa đối soát.  
**Thì** trả lại kết quả lần phát hành đã ghi nhận, không tự tạo tài liệu hoặc thu phí lần hai.

### AC6: Tài liệu đã giao có lỗi vẫn giữ lịch sử

**Cho biết** tài liệu đã giao và sau đó phát hiện sai số vào sổ trên bản in.  
**Khi** đơn vị có thẩm quyền xử lý sự cố.  
**Thì** tài liệu cũ, bằng chứng giao và quyết định xử lý được giữ lại; tài liệu thay thế liên kết về tài liệu cũ theo quy trình, không ghi đè hồ sơ.

### AC7: Chưa tìm thấy không bị biến thành kết luận sai

**Cho biết** chỉ mục điện tử không có kết quả nhưng phạm vi sổ giấy chưa được tra cứu.  
**Khi** nhân viên kết thúc bước tìm kiếm điện tử.  
**Thì** hồ sơ ghi “cần tra cứu nguồn lưu trữ” hoặc trạng thái tương đương, không tự kết luận người học chưa từng được cấp văn bằng.

## 13. Kiểm soát phát hành điện tử và bảo vệ thông tin

Mã QR hoặc đường dẫn tra cứu chỉ là phương tiện hỗ trợ. Nó không tự chứng minh thẩm quyền ký, nguồn đúng hoặc tài liệu còn được công nhận theo hồ sơ quản lý.

Nếu có tra cứu trực tuyến, cần xác định rõ:

- Tra cứu trả “đã phát hành/đã thu hồi” hay hiển thị cả nội dung?
- Ai được xem dữ liệu chi tiết và cách xác minh quyền truy cập?
- Thông tin nào được che bớt để tránh lộ danh tính?
- Cách ngăn việc đoán mã và tải hàng loạt?
- Khi tài liệu bị thu hồi, hệ thống trả kết quả gì và lưu sự kiện thay đổi thế nào?
- Nếu dịch vụ tra cứu tạm ngừng, bên nhận có kênh kiểm chứng nào khác?

Không đưa toàn bộ giấy tờ nhận diện, hồ sơ ủy quyền hoặc bảng điểm vào QR công khai. Bản sao tải xuống và trang tra cứu cũng cần có mức bảo vệ phù hợp; một liên kết dài khó đoán không thay thế toàn bộ kiểm soát truy cập.

Đối với giao điện tử, cần phân biệt lỗi địa chỉ, lỗi gửi, người nhận chưa truy cập và việc giao đã hoàn tất theo chính sách. Không ghi “đã nhận” chỉ vì hệ thống đã tạo tệp.

## 14. Chỉ số vận hành và dấu vết phục vụ đối soát

Các chỉ số hữu ích gồm:

- Số hồ sơ theo loại dịch vụ và kênh nhận.
- Tỷ lệ cần bổ sung và lý do thường gặp.
- Thời gian ở từng khâu: kiểm tra hồ sơ, tra cứu nguồn, phê duyệt, giao nhận.
- Số hồ sơ phải tra kho/sổ giấy hoặc xử lý nguồn mâu thuẫn.
- Số tài liệu thực tế phát hành, đã giao, giao thất bại, bị thu hồi hoặc thay thế.
- Tỷ lệ phát hành lại do lỗi dữ liệu nguồn và do lỗi lập tài liệu.
- Khoản thu/hoàn theo dịch vụ nếu có, đối soát với hồ sơ tương ứng.

Không so sánh thời gian giải quyết nếu chưa thống nhất điểm bắt đầu, thời gian tạm dừng và điều kiện tính. Một hồ sơ có hai loại đầu ra không nhất thiết tương đương hai hồ sơ tiếp nhận; báo cáo phải phân biệt **yêu cầu**, **đầu ra**, **lần cấp** và **số bản**.

Nhật ký cần đủ để tái dựng diễn biến nhưng không nên ghi tràn lan thông tin cá nhân vào log kỹ thuật. Ưu tiên mã đối tượng, loại hành động, căn cứ, người thực hiện và liên kết tới hồ sơ được bảo vệ.

## 15. Câu hỏi cần chốt với cơ sở đào tạo trước khi đặc tả

1. Những loại sổ và dịch vụ nào thực sự thuộc thẩm quyền của đơn vị?
2. Bản sao và xác nhận khác nhau ở nội dung, mẫu, người ký và giá trị sử dụng thế nào?
3. Sổ điện tử, bản số hóa và sổ giấy được xác định vai trò ra sao?
4. Chính sách nào áp dụng theo loại văn bằng, khóa học, ngày tiếp nhận hoặc trường hợp chuyển tiếp?
5. Căn cứ đại diện được kiểm tra riêng cho nộp và nhận thế nào?
6. Khi thông tin nhận diện thay đổi, khi nào được phản ánh trên kết quả và khi nào phải đính chính trước?
7. Điều kiện thu phí, miễn giảm, hoàn phí và thời hạn xử lý là gì?
8. Nếu có học lại, phúc khảo hoặc công nhận tín chỉ, nguồn nào đã chốt kết quả và ai chịu trách nhiệm xác nhận?
9. Quy trình xử lý khi nguồn thay đổi giữa phê duyệt và phát hành là gì?
10. Ai được quyết định thu hồi, thay thế và thông báo cho người đã nhận?
11. Mức thông tin nào được tra cứu công khai, mức nào cần xác thực?
12. Hồ sơ, bản chụp nguồn và dấu vết giao nhận phải được lưu theo chính sách nào?

Không để các câu hỏi này trở thành giả định ngầm của phần mềm. Mỗi câu trả lời nên gắn với cơ sở, phạm vi áp dụng, phiên bản chính sách, người xác nhận và thời điểm hiệu lực.

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Gọi mọi yêu cầu mất bằng là cấp lại bản chính | Nhầm nhu cầu sử dụng với loại sản phẩm và thẩm quyền; có thể tạo văn bằng không được phép | Phân loại bản sao từ sổ, chứng thực, xác nhận hoặc cấp lại theo căn cứ; dùng đúng tên dịch vụ và mẫu |
| Lấy bảng dữ liệu mới nhập làm sổ gốc đã xác minh | Dữ liệu số hóa có thể thiếu hoặc sai, tài liệu cấp không truy ra mục ghi có thẩm quyền | Gắn từng đầu ra với sổ, mục ghi, bằng chứng đối chiếu và phiên bản đủ điều kiện; phần chưa xác minh phải xử lý trước |
| Cho người được nộp hồ sơ nhận luôn mọi kết quả | Phạm vi đại diện bị mở rộng; lộ tài liệu cho người chưa đủ quyền | Kiểm tra riêng quyền nộp và nhận theo từng sản phẩm/kênh, yêu cầu căn cứ nhận hợp lệ trước ghi giao |
| Dùng số vào sổ làm số lần cấp hoặc lấy ngày cấp gốc làm ngày bản sao | Mất phân biệt giữa nguồn và sản phẩm phát sinh; báo cáo và truy vết sai | Lưu các định danh/ngày thành trường riêng và chú giải rõ trên mẫu, đối soát mỗi lần cấp với đúng nguồn |
| Giữ dấu duyệt cũ sau khi nguồn thay đổi | Bản ký chứa nội dung không còn thuộc phiên bản đã kiểm tra | So nguồn và quyền ký ngay trước phát hành; chặn dự thảo chịu tác động, lập/phê duyệt lại đúng phiên bản |
| Không tìm thấy ở chỉ mục là từ chối vì chưa từng có bằng | Kho sổ giấy hoặc hồ sơ bàn giao chưa được tra hết; kết luận vượt chứng cứ | Ghi phạm vi đã tìm và phần cần tra kho, giao người xử lý; chỉ kết luận sau quy trình xác minh có căn cứ |
| Gửi lại do lỗi mạng bằng cách phát hành tài liệu mới | Tạo trùng lần cấp và có thể thu phí lặp; không phân biệt gửi với nhận | Đối soát khóa thao tác và mã tài liệu đã phát hành; gửi lại trên cùng đầu ra, chỉ tạo lần mới khi là nhu cầu mới được chấp thuận |
| Thêm bảng điểm, giấy tờ ủy quyền vào QR công khai | Tiện tra cứu bị biến thành chia sẻ vượt mục đích | Chỉ công khai phần được phép, kiểm tra quyền cho nội dung chi tiết, giữ liên kết hồ sơ nhạy cảm trong vùng phân quyền |

## Bài thực hành

Bốn bài là bốn hồ sơ độc lập. Các mã, quy trình và quyền nêu trong từng đề là giả định cho đúng cơ sở và phiên bản đó; không cộng dữ kiện giữa các bài hoặc với R-301.

### Bài 1. Một nhu cầu, hai sản phẩm

Trường Nam Hà áp dụng NH-SG-v1: dịch vụ BS-SG chỉ sao các trường văn bằng từ mục ghi đã xác minh; XN-KQ xác nhận kết quả học tập đã chốt. Người học N01 đã được kiểm tra quyền nộp/nhận, yêu cầu một bản thông tin văn bằng và một xác nhận điểm HP-A. Sổ SG-N01 có thông tin văn bằng nhưng không có điểm; nguồn HT-N01 có HP-A = 7,0 đã chốt, mẫu XN-KQ cho phép xác nhận điểm này. Nguồn và quyền ký đều đủ.

Hãy lập bảng hai đầu ra gồm loại dịch vụ, nguồn, nội dung được phép, nội dung không được tự thêm và điều kiện đóng yêu cầu. Không tự đặt số hiệu văn bằng chưa được đề cho.

### Bài 2. Nguồn đổi trong khoảng duyệt và phát hành

Tại Trường Đông Sơn, DS-SG-v2 yêu cầu nguồn hiện hành phải khớp đúng phiên bản đã duyệt ngay trước phát hành. Hồ sơ D02 đã duyệt bản sao dựa trên SG-D02-v1. Trước ký, cơ quan có thẩm quyền đính chính nguồn thành v2 và thay một trường thuộc chính nội dung dự thảo. Phí đã thu, chưa có tài liệu nào phát hành.

Hãy nêu trạng thái của bản dự thảo v1, các bước để có thể phát hành hợp lệ và dấu vết cần giữ. Viết hai tiêu chí Given–When–Then cho lần ký bị chặn và lần phát hành sau khi hoàn tất đối chiếu/phê duyệt lại.

### Bài 3. Chỉ mục rỗng và người trùng tên

Trường Tây Bình quản lý sổ giấy đã nhận bàn giao cho giai đoạn 2000–2005 theo TB-SG-v1. Chỉ mục điện tử đang số hóa dở. Người học T03 có quyền yêu cầu hợp lệ, báo học giai đoạn 2002 nhưng tìm điện tử chưa thấy. Kho giấy có hai mục cùng họ tên thuộc hai người khác nhau; chưa có kết luận mục nào khớp T03, và chưa kiểm xong phạm vi sổ cần tìm.

Hãy phân loại kết quả tra cứu hiện tại, lập ba việc xử lý tiếp với chủ trách nhiệm và quyết định được/không được phát hành lúc này. Chỉ ra phản hồi nào có thể gửi T03 mà không tiết lộ hồ sơ của người khác.

### Bài 4. Thiết kế đối soát thao tác lặp và giao nhận

Trường Bắc An áp dụng BA-SG-v3: khóa thao tác K04 chỉ tương ứng một lệnh phát hành; người đại diện P04 chỉ có quyền nộp, còn người học B04 có quyền nhận. Tài liệu BS04 đã phát hành hợp lệ theo SG04-v1, phản hồi mạng bị mất nên cùng lệnh K04 được gửi lại. Chưa giao kết quả. Sau đó thư gửi B04 bị trả lại; chưa có lệnh phát hành mới hay bằng chứng nhận. Không có sai nguồn.

Hãy lập bảng kết quả sau từng sự kiện gồm số lần phát hành, trạng thái giao nhận, việc tiếp theo và chủ xử lý. Viết ít nhất ba tiêu chí nghiệm thu phủ gửi lặp, P04 đến nhận và thư bị trả lại; nêu dữ liệu tối thiểu chuyển cho bộ phận giao thay vì gửi cả hồ sơ ủy quyền và học tập.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1:** Đầu ra thứ nhất là BS-SG, dùng mục ghi SG-N01 và chỉ các trường văn bằng nằm trong mẫu được duyệt; không thêm điểm HP-A. Đầu ra thứ hai là XN-KQ, dùng HT-N01 để xác nhận HP-A = 7,0 và không coi sổ văn bằng là nguồn điểm. Mỗi đầu ra giữ loại dịch vụ, nội dung/mẫu được duyệt, nguồn và phiên bản, người ký, mã lần cấp, số bản và bằng chứng giao đúng người. Chỉ đóng toàn yêu cầu khi cả hai được phát hành và giao/đối soát theo chính sách; một đầu ra xong không làm đầu ra còn lại tự hoàn tất.
2. **Bài 2:** Dự thảo v1 không còn đủ điều kiện phát hành theo DS-SG-v2, dù đã thu phí. Giữ v1 và dấu duyệt làm lịch sử, xác minh căn cứ đính chính v2, lập nội dung mới và phê duyệt lại phần chịu ảnh hưởng; kiểm tra nguồn vẫn là bản đó và quyền ký còn đúng trước phát hành. **Given** nguồn đã đổi trường trong dự thảo từ v1 sang v2, **When** ký bản v1, **Then** chặn và nêu nguồn không khớp, không tạo lần cấp. **Given** bản dự thảo mới đã duyệt trên v2 và nguồn/quyền ký vẫn hợp lệ, **When** phát hành, **Then** lưu đúng nội dung mới, liên kết v2 và định danh lần cấp, đồng thời không sửa mất v1.
3. **Bài 3:** Đây là chưa đủ căn cứ khớp nguồn, không phải kết luận không có mục ghi. Việc thứ nhất: đơn vị quản lý sổ tra đủ phạm vi giấy/bàn giao, ghi các vùng đã tìm. Việc thứ hai: người đối chiếu được phân quyền so dữ kiện nhận diện có căn cứ để phân biệt hai người, yêu cầu T03 bổ sung đúng dữ kiện cần thiết nếu còn thiếu. Việc thứ ba: đầu mối có thẩm quyền kết luận khớp hoặc hướng xử lý tiếp và lưu chứng cứ. Chưa phát hành khi chưa xác định đúng mục ghi. Có thể báo “Hồ sơ đang tra nguồn lưu trữ và cần đối chiếu thêm thông tin nhận diện”, kèm việc T03 cần làm; không gửi danh sách hay ảnh hồ sơ của hai người cùng tên để T03 tự chọn.
4. **Bài 4:** Sau phát hành là một lần cấp BS04, chưa giao. K04 lặp trả lại BS04 đã ghi nhận, không tạo lần hai hay thu phí lặp. P04 đến nhận thì bộ phận giao yêu cầu căn cứ nhận phù hợp hoặc chờ B04, không ghi đã giao. Thư trả lại giữ một lần cấp đã phát hành, chuyển giao thất bại/chờ xử lý; bộ phận giao xác minh địa chỉ/kênh hợp lệ với B04 rồi giao lại đúng quy trình, không đổi người nhận hoặc phát hành mới tự động. Ba tiêu chí: **Given** K04 đã tạo BS04, **When** nhận lại K04, **Then** trả cùng BS04 và tổng phát hành vẫn một; **Given** P04 chỉ có quyền nộp, **When** nhận thay, **Then** không ghi giao thành công khi thiếu quyền; **Given** thư BS04 bị trả, **When** đối soát, **Then** giữ sự kiện phát hành và mở việc giao lại, chưa ghi B04 đã nhận. Bộ phận giao chỉ cần mã tài liệu, số bản, người/kênh nhận đã được xác minh, chỉ dẫn giao và liên kết kiểm tra quyền trong phạm vi nhiệm vụ, không nhận toàn bộ bảng điểm hay giấy tờ nhạy cảm không cần thiết.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cấp bản sao từ sổ gốc không đồng nghĩa cấp lại một văn bằng gốc?
2. Bản số hóa có thể hỗ trợ tra cứu nhưng chưa được dùng làm nguồn cấp khi nào?
3. Tại sao quyền nộp và quyền nhận phải được kiểm tra riêng?
4. Một nguồn đổi sau duyệt nhưng trước phát hành làm thay đổi quyết định xử lý nào?
5. Vì sao phát hành, gửi và nhận cần được lưu thành các sự kiện khác nhau?
6. Khi một người xin bản sao lần nữa, điều gì phân biệt nhu cầu mới với thao tác gửi lặp?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Hai loại sản phẩm có căn cứ, mục đích và quy trình riêng. Bản sao dựa vào mục ghi được quản lý, không tự sinh một văn bằng gốc mới hoặc quyết định công nhận mới.
2. Khi chưa đối chiếu, chưa xác định vai trò nguồn hoặc chưa đủ căn cứ thuộc phạm vi quản lý. Dấu “đã số hóa” chỉ mô tả công việc nhập/chụp, không chứng minh nội dung chính xác và đủ thẩm quyền.
3. Căn cứ đại diện có thể giới hạn một hành vi hoặc một kênh. Dùng quyền nộp thay quyền nhận làm lộ dữ liệu hoặc giao kết quả cho người chưa được phép.
4. Phải kiểm tra lại nội dung và phần phê duyệt chịu ảnh hưởng theo chính sách, không tiếp tục ký chỉ vì có dấu duyệt cũ. Điều đó không tự xóa nguồn cũ, dấu duyệt hoặc yêu cầu đã tiếp nhận.
5. Tài liệu có thể đã tồn tại hợp lệ nhưng gửi thất bại hoặc người nhận chưa nhận. Tách sự kiện cho phép xử lý giao lại mà không nhân đôi tài liệu hoặc báo hoàn tất sai.
6. Cần so mã yêu cầu/khóa thao tác, mục đích, số bản và thời điểm theo quy tắc của cơ sở, không chỉ so họ tên. Một lệnh gửi lại có thể trả cùng kết quả, còn nhu cầu mới được xác minh có thể có lần cấp mới hợp lệ.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Phân loại đúng dịch vụ, tách bản sao từ sổ, chứng thực, xác nhận học tập và cấp lại.
- [ ] Xác định sổ/mục ghi thuộc phạm vi quản lý và căn cứ bàn giao nếu có.
- [ ] Phân biệt chỉ mục, bản số hóa và nguồn đã đối chiếu; tra thiếu không tự biến thành không tồn tại.
- [ ] Kiểm tra quyền nộp, quyền nhận và phạm vi/kênh đại diện riêng cho từng đầu ra.
- [ ] Mỗi trường nội dung truy được nguồn và phiên bản được phép, không thêm điểm ngoài sổ.
- [ ] Lưu riêng số vào sổ, mã yêu cầu, mã lần cấp, ngày cấp gốc và ngày bản sao.
- [ ] Dự thảo chịu ảnh hưởng bị chặn khi nguồn hoặc quyền ký không còn phù hợp trước phát hành.
- [ ] Dấu duyệt tham chiếu đúng nội dung, mẫu và phiên bản nguồn, không tự kế thừa sang bản mới.
- [ ] Khóa thao tác và đối soát ngăn gửi lặp làm tăng số lần cấp hoặc thu phí ngoài ý muốn.
- [ ] Phát hành, gửi và nhận có bằng chứng riêng; một phần giao xong không tự đóng mọi đầu ra.
- [ ] Lỗi sau giao giữ tài liệu cũ, căn cứ và quyết định xử lý, không sửa đè để che lịch sử.
- [ ] Dữ liệu gửi bộ phận giao/tra cứu công khai giới hạn theo nhiệm vụ và quyền truy cập.

## Kết luận

Cấp bản sao hoặc xác nhận từ sổ gốc là nghiệp vụ **phát hành thông tin có căn cứ**, không phải thao tác sao chép và in. Phân tích đúng phải giữ được ranh giới giữa sổ gốc và dữ liệu vận hành, giữa bản sao và cấp lại, giữa hồ sơ yêu cầu và tài liệu đã phát hành, giữa quyền nộp và quyền nhận.

Một quy trình tốt cho phép trả lời ngắn gọn nhưng có bằng chứng: **đã cấp gì, cho ai, dựa vào nguồn nào, theo chính sách nào, do ai duyệt và đã giao cho ai**.

## Tài liệu tham khảo

Các tình huống và mã chính sách trong bài là giả định học tập. Khi triển khai, cần tra văn bản sửa đổi, thay thế, điều khoản chuyển tiếp và quy định của đúng cơ sở cho loại tài liệu, thời điểm và đối tượng liên quan; không dùng các nguồn dưới đây để suy rằng mọi cơ sở có cùng thẩm quyền hoặc thời hạn giải quyết.

1. **Chính phủ, Nghị định 23/2015/NĐ-CP về cấp bản sao từ sổ gốc, chứng thực bản sao từ bản chính, chứng thực chữ ký và chứng thực hợp đồng, giao dịch.** Tra ranh giới sản phẩm, thẩm quyền, quyền yêu cầu và thủ tục cấp từ sổ gốc; đọc cùng các sửa đổi có hiệu lực trước khi chốt hồ sơ và thời hạn. [Hồ sơ văn bản trên Cổng Chính phủ](https://vanban.chinhphu.vn/?docid=179100&pageid=27160).
2. **Bộ Giáo dục và Đào tạo, Thông tư 10/2026/TT-BGDĐT, Quy chế văn bằng, chứng chỉ của hệ thống giáo dục quốc dân.** Tra quản lý sổ, văn bằng/chứng chỉ và quy trình có liên quan cấp bản sao để xác định nguồn cùng trách nhiệm của cơ sở; không lấy hồ sơ điểm tạm thay nội dung sổ. [Trang văn bản chính thức](https://vanban.chinhphu.vn/?docid=217140&pageid=27160).
3. **Chính phủ, Nghị định 30/2020/NĐ-CP về công tác văn thư.** Tra quy trình ký ban hành, quản lý văn bản và lập/lưu hồ sơ khi thiết kế lần phát hành, bản đã giao và dấu vết xử lý sai sót; kiểm tra đối tượng áp dụng thay vì mặc định cho mọi đơn vị. [Trang văn bản chính thức](https://chinhphu.vn/?docid=199378&pageid=27160).

