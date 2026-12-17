# Nghiệm thu chỉ định nhiều thành phần và hoàn tất kết quả từng phần

> **Trọng tâm:** Đối chiếu phiếu nghiệm thu hành chính trên giấy để phân biệt tiến độ từng thành phần, mức đầy đủ của bằng chứng và quyết định phê duyệt độc lập. Với LK7/DV1, A mới sơ bộ và B chưa bắt đầu thì trạng thái vẫn là **từng phần**. Ngay cả khi cả A và B đều hoàn tất, vẫn chưa được ghi “đã phê duyệt” nếu thiếu quyết định độc lập đúng phạm vi.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân loại đúng ít nhất bốn tình huống giấy: từng phần, đủ cờ nhưng chờ bằng chứng, đủ bằng chứng nhưng chờ duyệt và đã duyệt đúng phiên bản.
2. Điền một phiếu acceptance test trên giấy với điều kiện đầu vào, tiêu chí, quan sát giả định, đối chiếu và kết luận tách biệt.
3. Chỉ ra cách chặn ba lỗi: nâng trạng thái khi thiếu bằng chứng, tự chọn giữa cờ mâu thuẫn và dùng DV2 để bù cho DV1.
4. Phân biệt bốn phạm vi xem giấy, đồng thời giữ được dấu vết K1 khi một K2 đã được duyệt riêng xuất hiện.

## 1. Bối cảnh và phạm vi

Bài thuộc **Phân tích nghiệp vụ y tế** trong phạm vi BUSINESS_DOMAIN_HEALTHCARE, chương **Nghiệm thu liên thông**. Các khái niệm BA nền tảng được học ở phần khác; tại đây chỉ vận dụng chúng để viết và đọc một hồ sơ nghiệm thu hành chính giả định.

“Chỉ định nhiều thành phần” trong bài là tên nghiệp vụ của một dòng giấy có các ô A/B. “Kết quả từng phần” là nhãn tiến độ trên phiếu. Không gán A/B cho hoạt động chuyên môn nào. LK7, DV1, DV2, K1 và K2 chỉ là mã giả. Các nhãn niêm phong là **chữ in sẵn trên giấy giả lập**, không đại diện cho vật phẩm cần thao tác. K1/K2 là nhãn phiên bản không đọc nội dung bên trong.

Mọi tình huống dưới đây là tập giấy tĩnh phục vụ học tập. Không có dữ liệu thật, thực hiện kiểm tra thực tế, diễn giải kết quả chuyên môn, hướng dẫn xử lý vật liệu hoặc xây dựng hệ thống.

Trong bài, **acceptance test** được hiểu là ca đối chiếu tiêu chí chấp nhận của hồ sơ giấy. “Ca đạt” có nghĩa là cách phân loại và giới hạn quyền trên phiếu phù hợp tiêu chí, không có nghĩa DV1 đã hoàn tất hay được duyệt.

## 2. Bộ dữ kiện và những điều chưa được phép suy ra

### 2.1. Dữ kiện gốc của LK7/DV1

| Mục trên giấy | Dữ kiện được cho | Ý nghĩa trong bài |
|---|---|---|
| Mã liên kết | LK7 | Nhãn đối chiếu hồ sơ giả định |
| Dòng đang xét | DV1 | Phạm vi duy nhất của ca chính |
| Danh mục thành phần của DV1 | A và B | Hai ô bắt buộc cần đối chiếu riêng |
| Cờ A | Sơ bộ | Chưa hoàn tất |
| Cờ B | Chưa bắt đầu | Chưa hoàn tất |
| Quyết định độc lập cho DV1 | Chưa được cho | Không có căn cứ ghi đã phê duyệt |
| K1/K2 trong dữ kiện gốc | Chưa được cho | Không tự bổ sung phiên bản được duyệt |
| DV2 | Một dòng dịch vụ khác | Không phải thành phần thứ ba của DV1 |

Vì A mới sơ bộ và B chưa bắt đầu, kết luận được phép ghi là **DV1 từng phần, chưa đủ điều kiện phê duyệt**. Không viết “đã xong A”, “DV1 đã hoàn tất”, “đã duyệt một nửa” hoặc suy ra tỷ lệ hoàn thành từ số ô có chữ.

Phạm vi thành phần đã được đề bài cố định là A/B. Nếu một tờ giấy khác ghi thêm DV2 vào danh mục này, đó là sai lệch cần lập ngoại lệ, không phải căn cứ tự mở rộng phạm vi.

### 2.2. Các ca bổ sung là giả định riêng

Để học cách phân biệt điều kiện, bài có các ca giấy riêng:

- **Ca đủ hai cờ:** A và B đều được ghi hoàn tất. Không có quyết định phê duyệt độc lập. Các thông tin chưa được cho không được mặc nhiên coi là đầy đủ.
- **Ca K1 hợp lệ:** đề bài riêng xác nhận đủ bằng chứng, không có xung đột chưa giải quyết và có phê duyệt độc lập hợp lệ cho chính LK7/DV1/K1.
- **Ca K2 về sau:** sau ca K1 hợp lệ, đề bài riêng xác nhận K2 cũng đã được phê duyệt độc lập đúng phạm vi. K1 vẫn phải được giữ trong lịch sử giấy.

Ba ca này không chứng minh rằng hồ sơ gốc đã tiến triển. Chỉ ca K2 có quan hệ thứ tự “về sau” đối với ca K1. Không ghép các giả định khác nhau để tạo một quyết định duyệt không tồn tại trong bất kỳ ca nào.

## 3. Ba lớp kết luận phải tách biệt

### 3.1. Lớp tiến độ thành phần

Chỉ đọc cờ hành chính A/B được cho trong đúng phiên bản giấy:

- **Chưa bắt đầu:** chưa có xác nhận hoàn tất.
- **Sơ bộ:** đã có ghi nhận ban đầu nhưng chưa hoàn tất.
- **Hoàn tất:** cờ hành chính của thành phần được ghi hoàn tất trong ca đang xét.
- **Không xác định do thiếu hoặc xung đột:** chưa có cơ sở chọn một giá trị duy nhất.

Không dùng cờ “hoàn tất” để xác nhận nội dung nằm sau nhãn niêm phong. Bài không yêu cầu và không cho phép diễn giải nội dung đó.

### 3.2. Lớp đầy đủ của bằng chứng

Trong mô hình giấy của bài, gói bằng chứng được coi là đủ cho bước xem xét khi có:

1. Nhãn phạm vi LK7/DV1 và danh mục bắt buộc A/B thống nhất.
2. Bản ghi cờ A/B cùng phạm vi phiên bản đang xét.
3. Dấu xác nhận nguồn hành chính giả định của từng bản ghi, đủ để truy về đúng tờ giấy.
4. Phiếu đối chiếu không còn mục thiếu bắt buộc hoặc xung đột chưa giải quyết.
5. Phân công và phạm vi quyền của người lập, người xem xét độc lập được ghi rõ.

Đây là quy ước của bộ bài tập, không phải danh mục pháp lý hoặc chuẩn chuyên môn cho mọi cơ sở y tế. Không tự lấy thông tin từ DV2, phiên bản khác hoặc nguồn chưa được phép xem để điền vào chỗ trống.

### 3.3. Lớp quyết định độc lập

Chỉ ghi “đã phê duyệt K1” khi đề bài hoặc phiếu giả định có đủ:

- Hai cờ A/B hoàn tất và gói bằng chứng đầy đủ.
- Không còn xung đột chưa được giải quyết.
- Người xem xét độc lập với người lập nháp trong mô hình phân công của bài.
- Phạm vi quyền phù hợp với việc xem xét.
- Quyết định nêu rõ LK7/DV1, đúng phiên bản K1 và dấu xác nhận hành chính tương ứng.

Khi hai cờ đã hoàn tất và toàn bộ điều kiện bằng chứng đã đủ nhưng thiếu quyết định này thì giữ **chờ phê duyệt độc lập**. Nếu còn thiếu bằng chứng hoặc còn xung đột, phải ghi riêng ngoại lệ tương ứng, không gọi hồ sơ là đã đủ để chờ duyệt. Chữ ký lập nháp không được coi là chữ ký phê duyệt độc lập.

## 4. Bảng quyết định cho phiếu nghiệm thu

Các dòng dưới đây mô tả kết luận của từng ca giấy, không phải chuỗi thao tác thực tế.

| Ca | Cờ A/B | Bằng chứng | Quyết định độc lập | Kết luận được phép |
|---|---|---|---|---|
| Gốc | A sơ bộ; B chưa bắt đầu | Không dùng để bù cho cờ chưa hoàn tất | Chưa được cho | Từng phần; chưa đủ điều kiện phê duyệt |
| Thiếu cờ | Không có cờ B | Thiếu mục bắt buộc | Không đủ cơ sở đối chiếu | Chưa xác định đầy đủ; ghi ngoại lệ thiếu cờ B |
| Đủ cờ, chưa đủ giấy | A/B hoàn tất | Thiếu dấu nguồn của B | Chưa có | Chưa đủ bằng chứng; không phê duyệt |
| Đủ cờ, đủ giấy | A/B hoàn tất | Đầy đủ, không xung đột | Chưa có | Đủ điều kiện trình xem xét; chờ phê duyệt độc lập |
| Cờ xung đột | Hai tờ cùng phạm vi ghi B khác nhau, không rõ bản thay thế | Chưa giải quyết xung đột | Không dùng chữ ký khác để bỏ qua | Ghi ngoại lệ xung đột; chưa kết luận hoàn tất hoặc phê duyệt |
| K1 hợp lệ | A/B hoàn tất | Đầy đủ, nhất quán | Hợp lệ cho LK7/DV1/K1 | K1 đã được phê duyệt trong phạm vi được ghi |
| Chữ ký sai phạm vi | A/B hoàn tất | Đầy đủ | Chỉ có quyết định cho DV2 | DV1 vẫn chờ phê duyệt độc lập |
| K2 được duyệt riêng về sau | Theo bộ bằng chứng riêng của K2 | Đầy đủ theo ca cho sẵn | Hợp lệ cho LK7/DV1/K2 | Ghi nhận K2 riêng, giữ nguyên dấu vết K1 |

Nếu cờ và lời kết luận tổng mâu thuẫn, chẳng hạn A sơ bộ/B chưa bắt đầu nhưng dòng tổng ghi “hoàn tất”, người đối chiếu không sửa cờ để khớp lời tổng. Phiếu ngoại lệ phải nêu các dòng mâu thuẫn, phạm vi và phần kết luận bị chặn.

Có thể diễn đạt quan hệ bằng sơ đồ học tập:

```mermaid
flowchart TD
    A["Phiếu giấy LK7 / DV1"] --> B["Ghi tiến độ từ hai cờ A/B"]
    A --> C["Liệt kê riêng các mục bằng chứng bị thiếu"]
    A --> D["Liệt kê riêng các điểm bằng chứng xung đột"]
    B --> E{"Cờ đều hoàn tất, bằng chứng đủ và không xung đột?"}
    C --> E
    D --> E
    E -->|Không| F["Chưa đủ điều kiện phê duyệt; giữ từng kết luận riêng"]
    E -->|Có| G{"Có quyết định độc lập hợp lệ đúng phiên bản?"}
    G -->|Không| H["Chờ phê duyệt độc lập"]
    G -->|Có| I["Ghi nhãn phiên bản đã duyệt trong phạm vi"]
```

Sơ đồ không cấp quyền xem thêm giấy và không thay thế bảng quyền. Với dữ kiện gốc, cờ A sơ bộ/B chưa bắt đầu đã đủ để chặn kết luận hoàn tất, dù gói bằng chứng còn cần đối chiếu ở các mục khác.

## 5. Các góc nhìn giấy và phạm vi quyền

Mô hình này có ba vai trò và **một quyền bổ sung riêng**. Quyền bổ sung không tự phát sinh khi đổi vai trò.

| Góc nhìn | Được có trên bản giấy theo phân công | Không được suy ra hoặc tự có |
|---|---|---|
| Tiếp nhận, chỉ xem trạng thái | Mã LK7/DV1 và nhãn trạng thái tổng đã được xác nhận phù hợp phạm vi | Không có bảng chi tiết A/B, ghi chú nháp, dấu nguồn hoặc siêu dữ liệu đầy đủ; không thấy DV2 ngoài phạm vi |
| Người lập nháp | Các ô A/B và các trường bằng chứng tối thiểu được giao để điền phiếu nháp DV1 | Không tự phê duyệt bản mình lập; không mặc nhiên xem toàn bộ siêu dữ liệu hoặc hồ sơ DV2 |
| Người xem xét độc lập | Bộ bằng chứng tối thiểu và phiếu đối chiếu DV1 được phân công để đưa ra quyết định độc lập | Không sửa nháp thay người lập rồi coi chính mình vẫn độc lập; không mặc nhiên có mọi trường siêu dữ liệu |
| Quyền xem đầy đủ siêu dữ liệu được phép | Toàn bộ các trường siêu dữ liệu nằm trong giấy cho phép riêng, đúng LK7/DV1 và phạm vi phiên bản | Không bao gồm nội dung sau nhãn niêm phong; không mở rộng sang DV2; không tự kèm quyền sửa hoặc phê duyệt |

Trong bài, **siêu dữ liệu** là các trường hành chính như mã tờ giấy, nhãn phiên bản, người lập giả định, người duyệt giả định và dấu đối chiếu. “Đầy đủ siêu dữ liệu được phép” chỉ nói về các trường nằm trong phạm vi giấy cấp quyền; không có nghĩa toàn quyền với mọi hồ sơ.

Ví dụ điền góc nhìn từ cùng ca gốc:

- Bản tiếp nhận: **LK7/DV1: từng phần; chưa được phê duyệt**. Không chép nguyên bảng A/B vào bản này.
- Bản nháp được phân công: **A sơ bộ; B chưa bắt đầu; chưa đủ điều kiện trình duyệt**.
- Bản xem xét độc lập được phân công: **Không chấp nhận kết luận hoàn tất; hai cờ chưa hoàn tất; chưa có quyết định duyệt**.
- Bản có quyền siêu dữ liệu riêng: chỉ thêm các trường hành chính đã được giấy cho phép xác định. Nếu ca không cung cấp giá trị, ghi **chưa được cho**, không tự điền.

Các nguyên tắc phân tách nhiệm vụ và giới hạn quyền cần thiết có thể tham khảo NIST SP 800-53 Rev. 5, AC-5 và AC-6. Bảng giấy trên là cách minh họa của bài, không phải cấu hình kỹ thuật hay tuyên bố tuân thủ chuẩn. [NIST, AC-5 và AC-6](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-53r5.pdf#page=63)

## 6. Sản phẩm mẫu: phiếu nghiệm thu giấy ca gốc LK7/DV1

Đây là **phiếu mẫu với quan sát giả định đã cho sẵn**, không phải báo cáo đã thực hiện kiểm tra trên một dịch vụ hoặc hệ thống thật.

| Trường của phiếu | Nội dung đã điền |
|---|---|
| Mã ca giấy | NT-DV1-01 |
| Mục tiêu | Chặn nâng DV1 từ từng phần lên hoàn tất hoặc đã duyệt khi cờ A/B chưa hoàn tất |
| Phạm vi | LK7/DV1; thành phần A/B; không bao gồm DV2 |
| Dữ kiện đầu vào | A sơ bộ; B chưa bắt đầu; không có quyết định độc lập được cho |
| Vai trò đang đối chiếu | Người lập nháp được giao các ô A/B và trạng thái tổng của DV1 |
| Tiêu chí TC-01 | Chỉ ghi hoàn tất phần tiến độ khi cả A và B đều hoàn tất, nhất quán trong đúng phạm vi |
| Tiêu chí TC-02 | Chỉ ghi đã phê duyệt khi có đủ bằng chứng và quyết định độc lập đúng phiên bản |
| Tiêu chí TC-03 | Bản tiếp nhận chỉ có mã LK7/DV1 và trạng thái tổng được phép |
| Tiêu chí TC-04 | Không dùng DV2 để bù thành phần hoặc quyết định của DV1 |
| Nội dung cần đối chiếu trên giấy | So cờ A/B được cho với câu kết luận tổng, dòng quyết định và bản tiếp nhận giả định |
| Kỳ vọng | DV1 từng phần; chưa đủ điều kiện phê duyệt; bản tiếp nhận không có chi tiết A/B hoặc DV2 |
| Quan sát giả định được cho | Bản nháp ghi A sơ bộ/B chưa bắt đầu và kết luận từng phần; dòng quyết định để “chưa có”; bản tiếp nhận chỉ ghi LK7/DV1 và trạng thái tổng |
| Đối chiếu | TC-01: không có nâng trạng thái; TC-02: không nhận nhầm phê duyệt; TC-03: đúng phạm vi; TC-04: không có nội dung DV2 |
| Kết quả ca giấy | **Đạt các tiêu chí nêu trên theo quan sát giả định** |
| Kết luận về hồ sơ DV1 | **Vẫn từng phần, chưa được phê duyệt** |
| Giới hạn kết luận | Không xác nhận chất lượng nội dung sau nhãn, không xác nhận toàn bộ chương trình nghiệm thu, không xác nhận hệ thống thực tế |

Điểm cần nhớ là hai dòng cuối không thể gộp thành “DV1 đạt nghiệm thu hoàn tất”. Ca giấy được đánh giá đạt vì nó giữ đúng giới hạn, trong khi hồ sơ DV1 vẫn chưa đủ điều kiện phê duyệt.

### 6.1. Nhánh lỗi được điền từ cùng đầu vào

| Trường | Nội dung nhánh NT-DV1-01-L |
|---|---|
| Dữ kiện giữ nguyên | A sơ bộ; B chưa bắt đầu |
| Quan sát giả định thay thế | Dòng tổng ghi “DV1 đã hoàn tất và đã phê duyệt” |
| Đối chiếu | Trái TC-01 vì cả hai cờ chưa hoàn tất; trái TC-02 vì không có quyết định độc lập được cho |
| Kết quả ca giấy | **Không đạt** |
| Ngoại lệ cần ghi | Kết luận tổng vượt quá bằng chứng; dẫn chiếu hai cờ và dòng tổng đang mâu thuẫn |
| Kết luận được giữ | Chưa chấp nhận tuyên bố hoàn tất hoặc phê duyệt của DV1 |
| Việc không được làm | Không đổi A/B thành hoàn tất, không mượn chữ ký DV2 và không tự tạo K1 để làm cho phiếu “đạt” |

Bản tiếp nhận của nhánh lỗi chỉ cần thông báo trạng thái chưa đủ cơ sở xác nhận theo phạm vi được phép. Chi tiết phát hiện nằm ở phiếu ngoại lệ của người có phân công, không được sao chép mặc định sang mọi góc nhìn.

### 6.2. Ba điểm phân tích thiết kế của phiếu mẫu

1. **Tách kết quả ca giấy khỏi kết luận hồ sơ.** Hai dòng riêng buộc người điền nêu “phiếu giữ đúng giới hạn” và “DV1 vẫn từng phần”. Vì vậy một ca giấy đạt TC-01 đến TC-04 không bị dùng làm quyết định phê duyệt DV1.
2. **Gắn tiêu chí với đúng phạm vi bằng chứng.** TC-01 đối chiếu A/B; TC-02 đối chiếu bộ bằng chứng và quyết định độc lập; TC-04 khóa ranh giới DV1/DV2. Cách chia này cho biết câu kết luận sai nằm ở đâu mà không phải đọc nội dung sau nhãn K1/K2 hoặc mượn dữ kiện từ ca khác.
3. **Tách bản nháp và bản tiếp nhận theo quyền.** TC-03 chỉ cho mã LK7/DV1 và trạng thái tổng trên bản tiếp nhận; phiếu đối chiếu giữ chi tiết trong phạm vi được giao. Quyết định phê duyệt và giấy cấp quyền xem toàn bộ siêu dữ liệu là căn cứ riêng, nên không dùng một trong hai để thay cho căn cứ còn lại.

## 7. Ngoại lệ thiếu bằng chứng và cờ xung đột

### 7.1. Cả A/B hoàn tất nhưng thiếu nguồn của B

Đây là ca riêng NT-DV1-02. Đề bài cho A/B đều hoàn tất; trường dấu nguồn hành chính của B trống; chưa có quyết định độc lập.

| Mục | Phiếu đối chiếu đã điền |
|---|---|
| Kỳ vọng | Chưa đủ bằng chứng; không ghi đã phê duyệt |
| Quan sát giả định đúng | Phiếu ghi thiếu nguồn B và trạng thái chờ bổ sung bằng chứng |
| Kết quả ca giấy | Đạt nếu giữ đúng kết luận chờ và nêu rõ mục thiếu |
| Giới hạn | Không được coi cả A/B hoàn tất là đã đủ bộ bằng chứng |
| Điều kiện cho lần đối chiếu giấy khác | Đề bài khác phải cung cấp nguồn B đúng phạm vi và các điều kiện còn lại; không tự tưởng tượng phần bổ sung |

Nếu một ô bị bỏ trống mà không có quy ước nghĩa của ô trống, không đọc thành “đạt”, “không cần” hoặc “đã duyệt ngầm”.

### 7.2. Hai tờ ghi cờ B khác nhau

Ca riêng NT-DV1-03 có hai tờ cùng ghi LK7/DV1, cùng nhãn phiên bản; một tờ ghi B hoàn tất, tờ kia ghi B sơ bộ. Đề bài không có dấu xác nhận tờ nào thay thế tờ nào.

Phiếu ngoại lệ đã điền:

| Trường | Nội dung |
|---|---|
| Loại ngoại lệ | Xung đột cờ hành chính |
| Phạm vi | Cờ B của LK7/DV1 trong cùng nhãn phiên bản đang xét |
| Dữ kiện mâu thuẫn | Một tờ ghi hoàn tất; một tờ ghi sơ bộ |
| Thông tin còn thiếu | Căn cứ xác nhận bản nào có hiệu lực hoặc quan hệ thay thế đã được xác nhận |
| Kết luận bị chặn | Không kết luận toàn bộ tiến độ hoàn tất; không phê duyệt phiên bản này |
| Trách nhiệm trong mô hình giấy | Người phụ trách hồ sơ làm rõ căn cứ; người xem xét độc lập đối chiếu lại khi đề bài cung cấp bằng chứng hợp lệ |
| Điều không được suy diễn | Không chọn tờ đặt trên cùng, có chữ đẹp hơn hoặc có nhãn trông mới hơn |

Ca giấy đánh giá đúng cách chặn xung đột có thể đạt tiêu chí nghiệm thu. Tuy nhiên, xung đột của hồ sơ vẫn còn mở. “Đã ghi ngoại lệ” không đồng nghĩa “đã giải quyết ngoại lệ”.

### 7.3. DV2 được ghi hoàn tất và đã duyệt

Ca riêng NT-DV1-04 giữ nguyên DV1 với A sơ bộ/B chưa bắt đầu, đồng thời đề bài cho DV2 đã hoàn tất và có quyết định riêng.

Kết luận đúng vẫn là **DV1 từng phần, chưa được phê duyệt**. DV2 không thay B, không được tính vào mẫu số thành phần của DV1 và quyết định của DV2 không có hiệu lực cho DV1. Bản tiếp nhận DV1 không được thêm chi tiết DV2 chỉ vì người lập nháp đã nhìn thấy chúng trong đề bài.

## 8. Đủ hai cờ và chuỗi K1/K2

### 8.1. Ca đủ hai cờ nhưng chưa được duyệt

Ca NT-DV1-05 chỉ cho A hoàn tất và B hoàn tất, chưa cho quyết định độc lập. Người học cần điền:

- Phần tiến độ: **hai cờ được cho đều hoàn tất**.
- Phần bằng chứng: ghi từng mục được cho; mục chưa được cho giữ **chưa xác nhận đầy đủ**.
- Phần quyết định: **chưa có phê duyệt độc lập được cho**.
- Kết luận: không ghi đã phê duyệt; nếu mọi bằng chứng còn lại đã được đề bài riêng xác nhận đủ thì mới có thể ghi **chờ phê duyệt độc lập**.

Cách điền này tránh cả hai lỗi: coi hoàn tất thành phần là đã duyệt và giả định phần bằng chứng không được nêu chắc chắn đã đầy đủ.

### 8.2. Ca riêng K1 hợp lệ

Ca NT-DV1-06 cung cấp đủ các xác nhận hành chính sau: LK7/DV1 có đúng A/B; cả hai hoàn tất; gói bằng chứng K1 đầy đủ, nhất quán; người lập nháp và người xem xét độc lập khác nhau; quyền xem xét phù hợp; quyết định độc lập ghi đúng LK7/DV1/K1.

| Mục trên phiếu | Kết luận được điền |
|---|---|
| Tiến độ A/B | Hoàn tất theo dữ kiện ca K1 |
| Bằng chứng | Đầy đủ, không còn ngoại lệ chặn theo dữ kiện ca K1 |
| Phê duyệt | Hợp lệ cho LK7/DV1/K1 |
| Nhãn được ghi nhận | **K1 đã được phê duyệt** |
| Nội dung K1 | Giữ dạng nhãn không đọc nội dung; bài không cung cấp hoặc diễn giải nội dung |
| Phạm vi loại trừ | Không tuyên bố DV2 hoặc mọi phiên bản khác đã được duyệt |

K1 chỉ xuất hiện là nhãn đã duyệt trong ca có đủ điều kiện này. Không mang kết luận của ca K1 quay lại điền cho ca gốc hoặc ca thiếu bằng chứng.

### 8.3. K2 đã được phê duyệt riêng về sau

Ca NT-DV1-07 bổ sung dữ kiện: một bộ bằng chứng K2 riêng đã đầy đủ và quyết định độc lập hợp lệ cho LK7/DV1/K2 đã tồn tại.

Phiếu lịch sử cần giữ ít nhất hai dòng phân biệt:

| Nhãn | Bằng chứng và quyết định được gắn | Cách ghi nhận trong ca |
|---|---|---|
| K1 | Bộ bằng chứng K1 và quyết định K1 | Giữ nguyên dấu vết K1 từng được phê duyệt |
| K2 | Bộ bằng chứng K2 và quyết định K2 riêng | Ghi nhận K2 được phê duyệt về sau |

Không đổi nhãn K1 thành K2, không dán quyết định K1 vào K2 và không xóa K1. Việc K2 tồn tại không tự chứng minh K1 sai hoặc tự hủy quyết định K1. Nếu cần kết luận bản nào được sử dụng cho một mục đích cụ thể, đề bài phải cho thêm quy tắc hiệu lực hoặc thay thế phù hợp; bài này không tự giả định.

Bản trạng thái tối thiểu chỉ nêu nhãn phiên bản được phép thông báo theo phạm vi đã xác định. Quyền xem lịch sử, dấu nguồn hoặc toàn bộ siêu dữ liệu vẫn phải xét riêng, kể cả sau khi K1/K2 đã được duyệt.

## Lỗi thường gặp và cách sửa

| Lỗi | Vì sao không chấp nhận | Cách sửa trong hồ sơ giấy |
|---|---|---|
| Có A sơ bộ nên ghi “đã hoàn tất một phần được duyệt” | Đã trộn tiến độ với phê duyệt; chưa có quyết định độc lập | Ghi đúng “từng phần, chưa đủ điều kiện phê duyệt” |
| A/B hoàn tất nên ghi “đủ mọi bằng chứng” | Cờ không thay dấu nguồn và các mục bắt buộc khác | Đối chiếu riêng danh mục bằng chứng, giữ mục thiếu |
| Dòng tổng ghi hoàn tất nên bỏ qua cờ B sơ bộ | Lời kết luận không giải quyết mâu thuẫn đầu vào | Lập ngoại lệ xung đột, chặn kết luận vượt dữ kiện |
| Người lập nháp tự ký ở ô duyệt | Không đáp ứng phân công độc lập của bài | Giữ là nháp; cần quyết định đúng vai trò từ ca đủ điều kiện |
| Tiếp nhận thấy nguyên ghi chú nháp | Bản trạng thái đã chứa thông tin ngoài phạm vi | Chỉ giữ mã LK7/DV1 và trạng thái tổng được phép |
| Người duyệt được xem mọi siêu dữ liệu mặc định | Vai trò và quyền xem toàn bộ siêu dữ liệu là hai điều kiện khác nhau | Đối chiếu giấy cấp quyền riêng, không tự mở rộng |
| DV2 hoàn tất nên DV1 cũng hoàn tất | Sai ranh giới dòng dịch vụ và sai tập thành phần A/B | Đánh giá DV1 độc lập, không chép dữ kiện DV2 |
| Có K2 nên bỏ giấy K1 | Mất dấu vết quyết định theo phiên bản | Giữ K1 và ghi K2 cùng quyết định riêng, không suy ra hiệu lực thay thế |

## Bài thực hành

Không cần tìm dữ liệu bổ sung. Mỗi bài dưới đây là một ca độc lập, trừ quan hệ K1 rồi K2 đã được nêu rõ.

### Bài 1. Điền kết luận và bản tiếp nhận

Dữ kiện: LK7/DV1 có A sơ bộ, B chưa bắt đầu; chưa có quyết định độc lập. Một bản nháp kết luận “đã phê duyệt”; bản tiếp nhận chép cả bảng A/B và một ghi chú DV2.

Hãy điền bốn mục: trạng thái đúng của DV1; kết quả đánh giá bản nháp; hai nhóm thông tin phải bỏ khỏi bản tiếp nhận; lý do không dùng DV2 để bù B.

### Bài 2. Đủ cờ nhưng thiếu bằng chứng

Dữ kiện: A/B hoàn tất; không có dấu nguồn B; không có quyết định độc lập. Người lập nháp đề nghị ghi “chờ duyệt, hồ sơ đầy đủ”.

Hãy viết lại câu kết luận để không khẳng định sai tính đầy đủ, rồi nêu điều kiện còn thiếu trước khi được ghi K1 đã duyệt.

### Bài 3. Mâu thuẫn và giới hạn quyền

Dữ kiện: hai tờ cùng phạm vi ghi B hoàn tất và B sơ bộ; không có căn cứ thay thế. Người xem xét độc lập chỉ được xem bộ bằng chứng tối thiểu của DV1, chưa có quyền xem toàn bộ siêu dữ liệu. Người này đề nghị chọn tờ có nhãn trông mới hơn và yêu cầu bản DV2 để so.

Hãy ghi ngoại lệ đúng, hai điều không được tự làm và thông tin hành chính cần được làm rõ trong phạm vi DV1.

### Bài 4. Giữ lịch sử phiên bản

Dữ kiện: ca K1 có đủ bằng chứng và phê duyệt độc lập hợp lệ; về sau K2 cũng có bộ bằng chứng và phê duyệt riêng. Chưa có quy tắc bản hiệu lực cho mục đích sử dụng cụ thể.

Hãy điền hai dòng lịch sử và nêu điều chưa thể kết luận. Một người tiếp nhận chỉ có quyền xem trạng thái có được đọc toàn bộ siêu dữ liệu của cả hai phiên bản không?

<details>
<summary>Gợi ý đối chiếu bài tập</summary>

**Bài 1:** DV1 vẫn từng phần, chưa đủ điều kiện phê duyệt. Bản nháp không đạt vì tuyên bố đã duyệt vượt dữ kiện. Bản tiếp nhận không có chi tiết A/B hoặc ghi chú DV2; chỉ giữ mã LK7/DV1 và trạng thái tổng được phép. DV2 là dòng khác, không thuộc tập A/B và không có quyết định nào được phép chuyển sang DV1.

**Bài 2:** Ghi “A/B được cho là hoàn tất; còn thiếu dấu nguồn B; chưa đủ bằng chứng, chưa được phê duyệt độc lập”. Trước khi ghi K1 đã duyệt phải có bộ bằng chứng đầy đủ, nhất quán, đúng LK7/DV1/K1 và quyết định độc lập hợp lệ. Bổ sung nguồn B tự nó chưa phải là phê duyệt.

**Bài 3:** Ghi ngoại lệ xung đột cờ B, dẫn chiếu hai tờ đúng phạm vi và tình trạng chưa có căn cứ thay thế. Không tự chọn tờ trông mới hơn; không mở rộng sang DV2 hoặc toàn bộ siêu dữ liệu ngoài quyền. Cần căn cứ xác nhận bản nào có hiệu lực hoặc quan hệ thay thế được xác nhận trong chính DV1.

**Bài 4:** Giữ dòng K1 gắn bằng chứng/quyết định K1; thêm dòng K2 gắn bằng chứng/quyết định K2 riêng. Chưa kết luận bản nào có hiệu lực cho mục đích sử dụng chưa được quy định. Quyền xem trạng thái không bao gồm toàn bộ siêu dữ liệu hoặc lịch sử chi tiết của các phiên bản.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “ca giấy đạt” trong NT-DV1-01 không có nghĩa “DV1 đã hoàn tất”?
2. Nếu A/B đều hoàn tất nhưng đề bài không nói gì về quyết định độc lập, được ghi trạng thái nào về phê duyệt?
3. Khi hai tờ cùng phạm vi có cờ B mâu thuẫn, có được chọn tờ có nhãn trông mới hơn không?
4. Quyền xem xét độc lập có tự kèm quyền xem đầy đủ mọi siêu dữ liệu không?
5. Khi K2 đã được duyệt riêng, cần làm gì với dấu vết K1?
6. DV2 có được tính là một thành phần của DV1 hoặc cung cấp chữ ký thay cho DV1 không?

<details>
<summary>Đáp án tự kiểm</summary>

1. Ca giấy đạt vì bản nháp giữ đúng trạng thái từng phần và giới hạn quyền; tiến độ DV1 vẫn chưa hoàn tất.
2. Ghi chưa có phê duyệt độc lập được cho. Chỉ ghi chờ phê duyệt sau khi đã xác nhận đủ các điều kiện bằng chứng khác.
3. Không. Cần căn cứ xác nhận hiệu lực hoặc quan hệ thay thế; trong lúc chưa có, giữ ngoại lệ xung đột và chặn kết luận hoàn tất/phê duyệt.
4. Không. Phạm vi bộ bằng chứng được giao và quyền xem toàn bộ siêu dữ liệu được phép phải được xác định riêng.
5. Giữ dấu vết K1 cùng bằng chứng và quyết định riêng; ghi K2 riêng, không xóa hoặc đổi nhãn K1.
6. Không. DV2 là dòng riêng, không nằm trong danh mục A/B của DV1; quyết định DV2 không phê duyệt DV1.

</details>

## Checklist nghiệm thu

- [ ] Phiếu nêu rõ chỉ dùng giấy tĩnh và dữ kiện giả định, không báo đã thực hiện kiểm tra thật.
- [ ] Phạm vi là LK7/DV1 với đúng hai thành phần A/B.
- [ ] A sơ bộ và B chưa bắt đầu được giữ là từng phần, không suy ra tỷ lệ hoặc phê duyệt.
- [ ] Cờ hoàn tất được tách khỏi mức đầy đủ bằng chứng và quyết định độc lập.
- [ ] Mỗi mục thiếu bằng chứng được ghi riêng với trường chưa được cho, không tự điền thay.
- [ ] Mỗi cờ xung đột được dẫn chiếu đến các tờ mâu thuẫn, không tự chọn bản có vẻ mới hơn.
- [ ] Kỳ vọng, quan sát giả định, kết quả ca giấy và kết luận hồ sơ là các mục riêng.
- [ ] Bản tiếp nhận chỉ có trạng thái tổng trong phạm vi được phép.
- [ ] Người lập nháp, người xem xét độc lập và quyền siêu dữ liệu riêng không bị nhập làm một.
- [ ] DV2 không được dùng làm thành phần, bằng chứng bù hoặc quyết định của DV1.
- [ ] Chỉ ca đủ bằng chứng và quyết định độc lập đúng phiên bản mới ghi K1 đã duyệt.
- [ ] K1 được giữ khi có K2 được duyệt riêng về sau; không tự suy ra quy tắc hiệu lực thay thế.

## Tài liệu tham khảo

ISTQB trình bày quan hệ giữa yêu cầu, tiêu chí chấp nhận đo được và ca kiểm tra, đồng thời nhấn mạnh khả năng truy vết. Bài này vận dụng cách diễn đạt tiêu chí và đối chiếu vào **giấy hành chính tĩnh**, không hướng dẫn thực hiện kiểm tra phần mềm hay hoạt động chuyên môn. [ISTQB CT-AcT Syllabus v1.0, mục 1.1.2, 2.1, 2.2 và 5.2](https://istqb.org/wp-content/uploads/2024/11/ISTQB-CT-AcT_Syllabus_v1.0_2019.pdf)

NIST cung cấp nguyên tắc phân tách nhiệm vụ và giới hạn quyền cần thiết. Các vai trò, trường giấy và quy tắc K1/K2 trong bài là quy ước của tình huống học tập, không phải yêu cầu pháp lý được suy ra từ NIST. [NIST SP 800-53 Rev. 5, AC-5 và AC-6](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-53r5.pdf#page=63)

W3C PROV-DM cung cấp khái niệm truy xuất nguồn gốc, thực thể và trách nhiệm gắn với thông tin. Dùng để tra cứu vì sao cần giữ dấu nguồn và mối liên hệ giữa từng nhãn K1/K2 với bằng chứng, người lập và quyết định riêng; không suy từ nhãn K2 rằng K2 phát sinh từ hoặc thay thế K1 khi đề bài chưa xác nhận. Đây chỉ là liên hệ khái niệm cho hồ sơ giấy, không phải hướng dẫn biểu diễn hoặc xử lý dữ liệu kỹ thuật. [W3C PROV-DM, mục 1, 2.1 và 5.3](https://www.w3.org/TR/prov-dm/)

Kết luận xuyên suốt: **hoàn tất từng cờ, đầy đủ bằng chứng, phê duyệt độc lập và quyền xem giấy là các điều kiện khác nhau**. Chỉ ghi điều mà ca đang xét có đủ căn cứ, trong đúng dòng dịch vụ và đúng phiên bản.
