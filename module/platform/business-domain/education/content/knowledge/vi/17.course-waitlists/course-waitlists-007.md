# Chuyển quyền nhận chỗ khi người trước từ chối

> **Trọng tâm bài học:** Phân tích cách kết thúc một lời mời bị từ chối và cấp quyền mới cho người kế tiếp đủ điều kiện, không chuyển một lần đăng ký giữa hai sinh viên. **Nguyên tắc cốt lõi:** Mỗi chỗ chỉ có một quyền giữ hiệu lực, thứ tự phải theo chính sách đã gắn và điều kiện học vụ phải được kiểm chứng theo đúng chương trình của từng người tại thời điểm quyết định.

## Mục tiêu học tập

- Phân biệt lời mời, mục chờ, lần đăng ký và lần thi trong luồng chuyển quyền nhận chỗ.
- Xác định người được xét kế tiếp bằng thứ tự hàng chờ và điều kiện theo cơ sở, khóa, chương trình, phiên bản chính sách.
- Tính hạn lời mời mới và đối chiếu số đăng ký, số chỗ giữ với sức chứa hiện hành.
- Xử lý các nhánh từ chối trùng lặp, sát hạn, thiếu dữ liệu học vụ và giảm sức chứa mà không cấp trùng chỗ.
- Lập bộ kết quả và bằng chứng để nghiệm thu việc chuyển quyền từ người từ chối sang người đủ điều kiện.

## 1. Bản chất nghiệp vụ

Khi một lớp học phần hết chỗ, cơ sở đào tạo có thể cho người học vào danh sách chờ. Một chỗ trống xuất hiện không nhất thiết được mở cho mọi người đăng ký ngay. Theo chính sách của trường, chỗ đó có thể được giữ tạm và mời một người đang chờ xác nhận trong một khoảng thời gian.

Nếu người được mời từ chối, hệ thống phải kết thúc quyền nhận chỗ của người đó rồi xác định người kế tiếp. Đây là **chuyển quyền được nhận một chỗ học**, không phải chuyển một bản ghi đăng ký học phần từ sinh viên này sang sinh viên khác.

Ví dụ, An được mời vào lớp `CSDL-261-02` nhưng chọn “Từ chối chỗ này”. Bình, người kế tiếp theo thứ tự hợp lệ, chỉ nhận một lời mời mới. Bình chưa trở thành người đã đăng ký lớp cho đến khi xác nhận và vượt qua các kiểm tra tại thời điểm xác nhận.

Bài học tập trung vào đoạn nghiệp vụ:

> Lời mời còn hiệu lực → người học từ chối → thu hồi quyền cũ → chọn người kế tiếp → phát hành quyền mới hoặc kết luận không còn người phù hợp.

Việc tuyển sinh, xây dựng chương trình, tính điểm và thu học phí chỉ xuất hiện khi chúng là điều kiện liên quan đến quyền nhận chỗ. Không mặc định cùng một quy tắc áp dụng cho mọi cơ sở đào tạo.

## 2. Các đối tượng phải được phân biệt

| Đối tượng | Ý nghĩa trong luồng chuyển quyền |
|---|---|
| Học phần | Đơn vị kiến thức trong danh mục, ví dụ `CSDL201`. Không có một hàng chờ duy nhất cho mọi lần học học phần này. |
| Lớp học phần | Lần tổ chức cụ thể của học phần, có kỳ học, lịch, sức chứa và nhóm người học. Quyền nhận chỗ phải chỉ rõ lớp đích. |
| Kỳ học | Phạm vi lịch học và các mốc đăng ký. Hết hạn đăng ký có thể làm một chỗ trống không còn được phép cấp tiếp. |
| Chương trình áp dụng cho khóa | Căn cứ kiểm tra học phần thuộc chương trình, điều kiện tiên quyết, học lại và tín chỉ được công nhận của từng sinh viên. |
| Mục chờ | Yêu cầu chờ của một sinh viên trong một phạm vi xác định, kèm thứ tự, trạng thái và phiên bản chính sách. Không phải một lần đăng ký đã thành công. |
| Lời mời nhận chỗ | Quyền tạm thời dành riêng cho một mục chờ, có thời điểm bắt đầu, hạn xác nhận và trạng thái. |
| Lần đăng ký | Hồ sơ sinh viên thực sự đăng ký một lớp học phần. Một mục chờ hoặc lời mời chưa đủ để tạo ra trạng thái đã đăng ký. |
| Lần thi | Một lần dự thi gắn với hoạt động đánh giá theo quy định của trường; không được tạo hoặc chuyển cho người khác khi chuyển quyền nhận chỗ. |

Một sinh viên học lại có thể có lần đăng ký cũ và lần thi cũ. Việc được mời học lại trong kỳ mới phải tạo, nếu thành công, lần đăng ký mới đúng quy định; không sửa chủ sở hữu hay xóa lịch sử học cũ.

Nếu đăng ký bắt buộc gồm lớp lý thuyết và nhóm thực hành, “một chỗ” cần được định nghĩa là khả năng đăng ký đủ tổ hợp thành phần. Còn một chỗ lý thuyết nhưng tất cả nhóm thực hành phù hợp đều hết chỗ không nhất thiết tạo ra một quyền nhận chỗ khả thi.

## 3. Chính sách minh họa phải có nơi áp dụng và phiên bản

Các quy tắc dưới đây là **dữ liệu giả định để học phân tích nghiệp vụ**, không phải quy định pháp luật hay quy chế của một trường có thật.

| Nội dung | Chính sách minh họa |
|---|---|
| Cơ sở đào tạo | Trường Đại học Minh Hải, cơ sở MH1, giả định |
| Chính sách hàng chờ | `MH1-WL-2026.1`, áp dụng cho đợt đăng ký kỳ `2026-HK1` |
| Phạm vi hàng chờ | Từng lớp học phần; không tự chuyển sang lớp khác cùng học phần |
| Xếp thứ tự | Nhóm ưu tiên được trường phê duyệt, sau đó thời điểm vào hàng chờ, cuối cùng mã thứ tự duy nhất để phân xử hòa |
| Thời hạn lời mời | Tối đa 30 phút, nhưng không vượt quá thời điểm đóng đợt cấp chỗ |
| Khoảng hiệu lực | Từ lúc phát hành đến trước hạn xác nhận; đúng thời điểm hết hạn thì không còn quyền nhận |
| Từ chối hợp lệ | Chỉ người được mời hoặc người được trường ủy quyền hợp lệ có thể từ chối lời mời đang mở |
| Hệ quả từ chối | Đóng lời mời và kết thúc mục chờ tại lớp đó; không tự đưa lại xuống cuối hàng |
| Người kế tiếp không đủ điều kiện | Kết thúc mục chờ với lý do theo chính sách, lưu bằng chứng và xét người tiếp theo; không âm thầm sửa thứ tự người còn lại |
| Không kiểm chứng được điều kiện | Chuyển việc cấp chỗ sang chờ rà soát, không đồng nhất với “không đủ điều kiện” |
| Sau khi xác nhận | Kiểm tra lại điều kiện và sức chứa, sau đó mới ghi nhận lần đăng ký |
| Khi đổi chính sách | Mục chờ hiện có tiếp tục theo phiên bản đã gắn, trừ khi có quyết định chuyển đổi được ghi nhận rõ |

Bảng này cố ý lựa chọn một cách xử lý cụ thể để kiểm chứng được kết quả. Một trường khác có thể giữ vị trí cho người tạm vướng điều kiện, cho phép quay lại cuối hàng hoặc sử dụng thời hạn khác. Khi phân tích một hệ thống thật, phải xác nhận các lựa chọn đó với đơn vị có thẩm quyền, không biến ví dụ thành quy tắc mặc định.

Cần phân biệt ba căn cứ:

- **Chính sách cấp chỗ** quyết định thứ tự và thời hạn của hàng chờ.
- **Chương trình của sinh viên** quyết định cách đánh giá điều kiện học vụ. Sinh viên khóa 2024 và khóa 2025 có thể cùng chờ một lớp nhưng chịu hai chương trình khác nhau.
- **Dữ kiện hiện tại** như lịch đã đăng ký, tín chỉ được công nhận và tình trạng bị khóa đăng ký được kiểm tra tại thời điểm ra quyết định.

Không nên dùng “chính sách mới nhất” không có mã phiên bản để giải thích một quyết định đã xảy ra.

## 4. Mô hình quyền nhận chỗ và các bất biến

### 4.1. Một quyền mới, không phải đổi tên trên quyền cũ

Giả sử lời mời `O-A` thuộc mục chờ `W-A` của An. Khi An từ chối:

1. `O-A` chuyển từ `OPEN` sang `DECLINED`.
2. `W-A` chuyển sang `DECLINED`, theo chính sách minh họa.
3. Chỗ đã giữ cho `O-A` trở thành chỗ cần phân bổ tiếp trong phạm vi hàng chờ.
4. Nếu Bình được chọn, tạo lời mời mới `O-B`, tham chiếu `W-B` và chỗ đang phân bổ.
5. `O-B` lưu liên hệ kế tiếp từ `O-A` để truy vết, nhưng không thay người sở hữu `O-A`.

Nhờ vậy có thể chứng minh ai đã từ chối, ai thực sự được mời sau đó và khoảng thời gian mỗi quyền tồn tại.

### 4.2. Bất biến về sức chứa

Trong ví dụ đơn giản, mỗi lời mời giữ đúng một chỗ và mỗi lần đăng ký hợp lệ chiếm một chỗ:

`Số đã đăng ký + số chỗ đang giữ hiệu lực ≤ sức chứa được phép`

Ví dụ sức chứa 40, đã đăng ký 39 và có một lời mời đang mở thì không còn chỗ để phát lời mời thứ hai. Việc An từ chối rồi Bình được mời không làm số chỗ đã đăng ký tăng lên; chỉ thay đổi người có quyền xác nhận một chỗ.

Nếu trường có nhiều loại hạn ngạch, cần kiểm tra cả sức chứa tổng lẫn hạn ngạch của nhóm nhận chỗ. Người kế tiếp trong hàng chung chưa chắc đủ điều kiện dùng chỗ dành riêng cho một nhóm. Không được dùng phép đếm tổng để bỏ qua hạn ngạch.

### 4.3. Bất biến về độc quyền và thứ tự

- Một chỗ đang được giữ không thuộc đồng thời hai lời mời còn hiệu lực.
- Một mục chờ không có hai lời mời đang mở cho cùng phạm vi cấp chỗ.
- Lời mời đã từ chối không được xác nhận thành công về sau.
- Gửi lại yêu cầu từ chối không cấp thêm một chỗ và không làm bỏ qua thêm một người.
- Người kế tiếp phải là người đứng đầu tập ứng viên hợp lệ theo thứ tự đã công bố, không phải người phản hồi thông báo nhanh nhất.
- Nếu không tìm được người đủ điều kiện, kết quả đó phải được ghi nhận, không để một chỗ bị giữ vô thời hạn không rõ lý do.

Nếu nhiều người cùng được mời cạnh tranh một chỗ, đó là một mô hình phân bổ khác và phải được phê duyệt riêng; không gọi là chuyển quyền độc quyền theo hàng chờ.

## 5. Luồng xử lý từ chối và cấp tiếp

```mermaid
flowchart TD
    A["Nhận yêu cầu từ chối lời mời"] --> B{"Đúng người, đang mở và trước hạn?"}
    B -->|Không| C["Giữ kết quả đã chốt hoặc xử lý hết hạn đúng thẩm quyền"]
    B -->|Có| D["Chốt từ chối một lần và giữ chỗ chờ phân bổ"]
    D --> E{"Lớp, đợt và sức chứa cho phép cấp tiếp?"}
    E -->|Không| F["Đóng lượt cấp tiếp với lý do dừng"]
    E -->|Có| G{"Còn ứng viên theo thứ tự chính sách?"}
    G -->|Không| H["Xử lý chỗ theo chính sách khi hết ứng viên"]
    G -->|Có| I["Kiểm tra điều kiện theo chương trình của ứng viên"]
    I --> J{"Kết quả kiểm chứng?"}
    J -->|Không đủ điều kiện| K["Đóng mục chờ kèm lý do theo MH1-WL-2026.1"]
    K --> G
    J -->|Chưa kiểm chứng được| L["Chuyển lượt phân bổ sang rà soát có hạn xử lý"]
    J -->|Đủ điều kiện| M["Giữ chỗ và phát hành một lời mời mới có hạn"]
    M --> N["Gửi thông báo và chờ xác nhận"]
    N --> O["Kiểm tra lại khi nhận trước khi tạo lần đăng ký"]
```

Sơ đồ mô tả chính sách minh họa, không mặc định mọi trường đều kết thúc mục chờ của người chưa đạt điều kiện. Nhánh đã có kết quả ở C chỉ đọc lại quyết định cũ; không tự mở thêm một vòng cấp tiếp.

### Bước 1: Xác định đúng lời mời

Yêu cầu từ chối phải chỉ rõ mã lời mời, không chỉ mã học phần. Hệ thống kiểm tra người thao tác có quyền với lời mời đó, lớp học phần còn thuộc đợt xử lý, và lời mời đang ở trạng thái cho phép từ chối.

Thông tin cần hiển thị trước khi người học xác nhận từ chối:

> Bạn đang từ chối chỗ trong lớp CSDL-261-02, kỳ 2026-HK1. Theo chính sách MH1-WL-2026.1, mục chờ này sẽ kết thúc và không được khôi phục tự động.

Không dùng câu mơ hồ như “Hủy” vì người học có thể hiểu là đóng hộp thoại, hủy lời mời hay hủy một lần đăng ký đã thành công.

### Bước 2: Chốt kết quả của quyền cũ

Tại thời điểm xử lý có thẩm quyền, hệ thống kiểm tra lại trạng thái hiện tại. Nếu lời mời còn mở và chưa hết hạn, ghi nhận từ chối, thời điểm, người thao tác và chính sách đã áp dụng.

Chốt trạng thái cũ và thu hồi quyền giữ chỗ phải là một quyết định nhất quán. Không được báo cho An “đã từ chối” nhưng vẫn cho phép màn hình cũ xác nhận thành công. Cũng không được thu hồi giữ chỗ mà không để lại kết quả nghiệp vụ của lời mời.

Nếu lời mời đã hết hạn, hệ thống có thể ghi nhận thao tác đến muộn nhưng trạng thái kết thúc là `EXPIRED`, không sửa lịch sử thành `DECLINED`. Nếu đã được xác nhận thành đăng ký, thao tác từ chối lời mời phải bị từ chối; sinh viên muốn rút lớp phải đi qua quy trình rút đăng ký riêng.

### Bước 3: Xác định chỗ có còn được cấp tiếp hay không

Sau khi quyền cũ kết thúc, kiểm tra:

- Lớp còn mở, chưa bị hủy hoặc tạm dừng cấp chỗ.
- Sức chứa và hạn ngạch hiện tại còn cho phép cấp quyền mới.
- Đợt cấp chỗ chưa đóng.
- Không có quyết định học vụ hay điều chỉnh lịch khiến việc cấp chỗ không còn hợp lệ.

Nếu sức chứa vừa giảm xuống bằng số người đã đăng ký, lời mời của An kết thúc nhưng không có lời mời cho Bình. “Có người từ chối” không đồng nghĩa “chắc chắn còn một chỗ để cấp”.

### Bước 4: Chọn người kế tiếp và kiểm tra điều kiện

Lấy người đứng đầu trong các mục chờ còn hoạt động theo thứ tự của phiên bản chính sách. Kiểm tra điều kiện của chính người đó, không tái sử dụng kết quả kiểm tra của An.

| Điều kiện | Dữ liệu cần đối chiếu |
|---|---|
| Điều kiện tiên quyết | Chương trình áp dụng cho khóa, kết quả học phần trước và quyết định công nhận tín chỉ đã có hiệu lực |
| Trùng lịch | Lịch lớp đích với lịch của các lần đăng ký hiện đang hiệu lực; kiểm tra cả nhóm thực hành bắt buộc |
| Tải học tập | Tổng tín chỉ đã đăng ký và giới hạn được phép của sinh viên trong kỳ |
| Học lại, học cải thiện | Quy tắc cho khóa/chương trình, kết quả lần học trước và điều kiện được đăng ký lại |
| Trùng đăng ký | Sinh viên đã có lần đăng ký tương đương trong kỳ hay chưa, theo quy định của trường |
| Hạn chế đăng ký | Trạng thái học vụ, điều kiện tài chính nếu chính sách cơ sở có quy định, thời gian hiệu lực của hạn chế |
| Hạn ngạch | Sinh viên có thuộc nhóm được sử dụng chỗ còn lại hay không |

Ví dụ, Bình đã học một học phần tương đương ở cơ sở khác nhưng hồ sơ công nhận tín chỉ còn chờ duyệt. Không tự xem hồ sơ chờ duyệt là đã đạt tiên quyết. Tương tự, việc đã nộp phúc khảo chưa đương nhiên làm thay đổi điểm đang có hiệu lực. Cần dùng kết quả đã được công nhận theo chính sách của chương trình.

Theo chính sách minh họa, nếu không đủ điều kiện với dữ liệu xác định, đóng mục chờ kèm lý do và xét người tiếp theo. Nếu dịch vụ dữ liệu học vụ không phản hồi, không kết luận sinh viên không đủ điều kiện để nhường cho người phía sau. Ghi nhận `REVIEW_REQUIRED` cho lượt phân bổ, giữ chỗ trong phạm vi xử lý có hạn rà soát và chuyển bộ phận phụ trách; đến hạn chưa xử lý phải dừng lượt cấp tự động để có quyết định, không giữ chỗ im lặng vô thời hạn.

### Bước 5: Phát hành quyền mới

Khi chọn được Bình, phát hành `O-B` với:

- Người nhận, mục chờ, lớp học phần, kỳ học và phạm vi chỗ.
- Thời điểm bắt đầu, hạn xác nhận và múi giờ hiển thị.
- Phiên bản chính sách cấp chỗ và căn cứ điều kiện học vụ đã kiểm tra.
- Lời mời trước đó hoặc nguyên nhân phát sinh chỗ.
- Kết quả giữ chỗ thành công.

Hạn mới được tính từ thời điểm phát hành `O-B`, không kế thừa phần thời gian còn lại của An, trừ khi chính sách trường quy định khác. Trong ví dụ, `hạn mới = thời điểm sớm hơn giữa lúc phát hành + 30 phút và giờ đóng đợt`. Nếu phát hành khi đợt đã đóng thì không tạo lời mời.

Chỉ gửi thông báo sau khi lời mời và quyền giữ chỗ đã được ghi nhận thành công. Thông báo thất bại là vấn đề giao tin, không được tự tạo thêm lời mời hoặc đổi người kế tiếp. Kênh tra cứu chính thức phải phản ánh được lời mời hiện hành; nếu trường bảo đảm một thời gian phản hồi tối thiểu sau khi giao tin, phải định nghĩa riêng cách tính hạn và cách thu hồi quyền cũ trước khi gia hạn.

### Bước 6: Kết thúc vòng chuyển quyền

Có ba kết quả chính:

1. **Đã mời người kế tiếp:** quyền được giữ bởi lời mời mới, chưa phải đã đăng ký.
2. **Không còn ứng viên hợp lệ:** không còn lời mời mở; xử lý chỗ trống theo chính sách của trường, chẳng hạn mở đăng ký trực tiếp hoặc chờ đợt khác.
3. **Không thể cấp tiếp hoặc cần rà soát:** lưu rõ lý do, người/bộ phận chịu trách nhiệm và thời hạn xử lý.

Không được mặc định trả chỗ cho đăng ký tự do trong lúc vòng xét hàng chờ vẫn đang chạy. Nếu việc chọn người tiếp theo được xử lý nền, chỗ phải ở trạng thái `PENDING_ALLOCATION` và vẫn được tính là chỗ không khả dụng cho đăng ký tự do cho đến khi vòng xử lý kết thúc. Trạng thái này cần hạn xử lý và cơ chế tiếp tục khi gián đoạn.

## 6. Trạng thái và bảng quyết định

### 6.1. Các vòng đời liên quan

```text
Lời mời:
OPEN → ACCEPTED
OPEN → DECLINED
OPEN → EXPIRED
OPEN → REVOKED   (quyết định có thẩm quyền, ví dụ lớp bị hủy)

Mục chờ theo MH1-WL-2026.1:
WAITING → OFFERED → DECLINED
                 → ENROLLED
                 → EXPIRED
WAITING → INELIGIBLE
WAITING → WITHDRAWN

Chỗ trong lượt phân bổ:
HELD_BY_OFFER → PENDING_ALLOCATION → HELD_BY_NEW_OFFER
                                  → RELEASED_BY_POLICY
                                  → REVIEW_REQUIRED
                                  → CLOSED_NO_CAPACITY
```

Đây là ba vòng đời khác nhau. `DECLINED` của lời mời không phải `WITHDRAWN` của một lần đăng ký. `REVIEW_REQUIRED` mô tả lượt phân bổ đang vướng dữ liệu, không gán lỗi học vụ cho sinh viên.

### 6.2. Quyết định khi nhận thao tác từ chối

| Tình trạng lúc chốt xử lý | Kết quả với quyền cũ | Có bắt đầu cấp tiếp không? |
|---|---|---|
| Đang mở, chưa hết hạn, đúng người | Ghi nhận `DECLINED` một lần | Có, nếu lớp/đợt/sức chứa cho phép |
| Đã từ chối trước đó | Trả lại kết quả đã ghi nhận | Không khởi tạo một vòng cấp tiếp mới |
| Đã hết hạn | Giữ hoặc chốt `EXPIRED` theo cùng quy tắc thời gian | Chỉ vòng xử lý hết hạn được sở hữu việc cấp tiếp; không tạo thêm vòng |
| Đã xác nhận thành công | Giữ `ACCEPTED`; không hủy đăng ký bằng thao tác này | Không |
| Đã bị thu hồi do lớp bị hủy | Giữ `REVOKED` | Không |
| Người khác thao tác | Không thay đổi | Không |
| Quyền cũ hợp lệ nhưng đợt vừa đóng | Ghi nhận từ chối | Không phát hành quyền mới |

Một kết quả đã kết thúc phải ổn định khi xử lý lại cùng yêu cầu. Không nên trả chung “lỗi” cho mọi trường hợp vì người học cần biết mình đã từ chối, đã hết hạn hay đã đăng ký.

## 7. Sản phẩm mẫu: từ chối không đồng nghĩa người kế tiếp có thể học

### 7.1. Dữ kiện

Áp dụng `MH1-WL-2026.1` tại cơ sở MH1 cho lớp `CSDL-261-02`, học phần `CSDL201`, kỳ `2026-HK1`:

- Sức chứa 40; đã đăng ký 39; lớp không có hạn ngạch riêng.
- Lịch học thứ Ba 08:00–10:00, không có nhóm thực hành đi kèm.
- An có lời mời `O-A` từ 09:00 đến trước 09:30 ngày 10/08/2026, múi giờ `Asia/Ho_Chi_Minh`.
- Đợt cấp chỗ đóng lúc 12:00 cùng ngày.
- Tất cả mục chờ trong bảng thuộc cùng nhóm ưu tiên, thứ tự là số đã được chốt khi vào hàng.
- Chương trình khóa 2025 phiên bản `CT-CNTT-K25.1` yêu cầu đạt `CS101` trước khi học `CSDL201` và tối đa 20 tín chỉ trong kỳ.
- Chương trình khóa 2024 phiên bản `CT-CNTT-K24.2` cho phép tín chỉ tương đương `CS100` đã được công nhận đáp ứng điều kiện đầu vào của `CSDL201`; giới hạn tải trong ví dụ cũng là 20 tín chỉ.
- `CSDL201` có 3 tín chỉ. Các sinh viên bên dưới không bị khóa đăng ký và không có đăng ký khác cho cùng học phần trong kỳ.

| Thứ tự | Sinh viên | Chương trình | Dữ kiện tại 09:12 |
|---|---|---|---|
| 1 | An | CT-CNTT-K25.1 | Đang được mời; chọn từ chối |
| 2 | Bình | CT-CNTT-K25.1 | Đạt CS101, nhưng có lớp khác thứ Ba 09:00–11:00 |
| 3 | Chi | CT-CNTT-K25.1 | Chưa đạt CS101; đang phúc khảo, chưa có kết quả mới |
| 4 | Dũng | CT-CNTT-K24.2 | Có quyết định công nhận CS100 đã hiệu lực; không trùng lịch; đã đăng ký 15 tín chỉ |
| 5 | Hà | CT-CNTT-K25.1 | Đạt CS101; không trùng lịch; đã đăng ký 16 tín chỉ |

### 7.2. Diễn biến và kết quả đúng

Lúc 09:12, hệ thống chốt yêu cầu từ chối của An, sau đó hoàn tất xét người kế tiếp và phát hành lời mời mới lúc 09:13:

1. Đóng `O-A` là `DECLINED`, kết thúc mục chờ của An. Số đã đăng ký vẫn là 39.
2. Xét Bình: không đủ điều kiện vì trùng lịch. Theo chính sách đã chọn, đóng mục chờ kèm mã lý do trùng lịch, không mời Bình chỉ vì đứng thứ hai.
3. Xét Chi: dùng điểm đang có hiệu lực. Hồ sơ phúc khảo chưa tạo ra kết quả đạt tiên quyết; kết thúc mục chờ với lý do chưa đáp ứng điều kiện đầu vào.
4. Xét Dũng theo `CT-CNTT-K24.2`, không áp nhầm tiên quyết của khóa 2025. Tín chỉ tương đương đã được công nhận nên đáp ứng điều kiện. Tải sau đăng ký là 18 tín chỉ, trong giới hạn giả định áp dụng cho Dũng là 20 tín chỉ.
5. Tạo `O-D` lúc 09:13, hạn xác nhận 09:43. Hà vẫn `WAITING`; không nhận lời mời đồng thời cho cùng chỗ.

Tại 09:13, trạng thái đúng là **39 người đã đăng ký + 1 chỗ giữ cho Dũng**, không phải 40 người đã đăng ký. Khi Dũng xác nhận, phải kiểm tra lại. Nếu Dũng vừa đăng ký một lớp trùng lịch sau lúc được mời, không được dựa vào kết quả 09:13 để ghi nhận thành công.

Nếu Dũng xác nhận hợp lệ lúc 09:20, quyền giữ chỗ chuyển thành một lần đăng ký mới; kết quả là 40 người đã đăng ký và không còn lời mời mở cho chỗ này. Nếu Dũng từ chối, Hà mới được xét theo dữ kiện tại thời điểm đó.

### 7.3. Bộ đầu ra nghiệm thu hoàn chỉnh

Bảng sau là sản phẩm nghiệp vụ của kịch bản chính, dùng cùng dữ kiện ở 7.1 và kết quả kiểm tra lại hợp lệ lúc 09:20. Các mã lý do là nhãn minh họa để diễn đạt kết quả, không phải mã chuẩn dùng chung cho các trường.

| Thời điểm / đối tượng | Quyết định và bằng chứng phải lưu | Kết quả quan sát được |
|---|---|---|
| 09:12, `O-A` và mục chờ của An | Đúng người, lời mời còn mở trước 09:30, yêu cầu từ chối có mã chống lặp, áp dụng `MH1-WL-2026.1` | `O-A` và mục chờ của An là `DECLINED`; không tạo lần đăng ký cho An |
| Khoảng xét sau 09:12, Bình | Lịch lớp đích thứ Ba 08:00–10:00 giao với lớp đã đăng ký 09:00–11:00 | Mục chờ là `INELIGIBLE`, lý do `TIME_CONFLICT`; không có lời mời cho Bình |
| Khoảng xét sau 09:12, Chi | Kết quả CS101 đang hiệu lực chưa đạt; phúc khảo chưa có quyết định mới | Mục chờ là `INELIGIBLE`, lý do `PREREQUISITE_NOT_MET`; không dùng hồ sơ phúc khảo như điểm đạt |
| 09:13, Dũng | `CT-CNTT-K24.2`, quyết định công nhận CS100 đã hiệu lực, tải dự kiến 15 + 3 = 18 ≤ 20, lịch không trùng | Mục chờ là `OFFERED`; tạo `O-D` mới thuộc Dũng, liên kết từ `O-A`, mở 09:13 đến trước 09:43 |
| 09:13, toàn lớp | 39 lần đăng ký đang hiệu lực, một chỗ giữ bởi `O-D`, không có giữ chỗ nguồn còn hiệu lực | Chưa tăng sĩ số; Hà vẫn `WAITING`; đăng ký tự do không được lấy chỗ này |
| 09:20, Dũng xác nhận | `O-D` vẫn mở trước hạn; điều kiện, sức chứa và quyền giữ chỗ được kiểm tra lại thành công | `O-D` là `ACCEPTED`, mục chờ là `ENROLLED`; tạo lần đăng ký mới cho Dũng, không tạo lần thi từ thao tác này |
| 09:20, toàn lớp | Quyền giữ chỗ đã được tiêu thụ bởi lần đăng ký mới, không tồn tại thêm một quyền giữ cho cùng chỗ | 40 người đã đăng ký, 0 chỗ giữ còn hiệu lực; Hà tiếp tục chờ |

**Nhánh biên độc lập:** nếu trước 09:12 sức chứa mới đã có hiệu lực là 39, đóng `O-A` sau từ chối hợp lệ nhưng kết thúc lượt cấp tiếp là `CLOSED_NO_CAPACITY`. Không xét tới phát hành `O-D`, số đã đăng ký vẫn là 39. Nhật ký phải nêu sức chứa và thời điểm hiệu lực khiến kết quả khác kịch bản chính.

### 7.4. Vì sao chọn các quyết định này?

1. **Tách quyền cũ và quyền mới:** mã `O-A` vẫn gắn với An, `O-D` gắn với Dũng. Liên kết nguồn–đích giải thích được chuyển quyền mà không sửa lịch sử người sở hữu.
2. **Chọn người theo căn cứ cá nhân:** Bình trùng lịch, Chi chưa có kết quả phúc khảo, Dũng đã được công nhận tín chỉ theo chương trình khóa 2024. Thứ tự xét không thay thế kiểm tra điều kiện và không cho phép áp chương trình khóa 2025 cho mọi người.
3. **Tách mời và đăng ký:** ở 09:13 còn 39 người đăng ký; chỉ sau xác nhận hợp lệ 09:20 mới là 40. Cách phân biệt này ngăn thông báo hoặc quyền giữ chỗ bị tính thành kết quả học vụ đã hoàn tất.
4. **Chốt theo sức chứa hiện hành:** từ chối chỉ giải phóng quyền cũ, không cam kết rằng luôn có chỗ mới. Nhánh giảm sức chứa bảo vệ những lần đăng ký đang hợp lệ thay vì cấp thêm vượt trần.

## 8. Tranh chấp tại chỗ cuối và các trường hợp biên

### 8.1. An mở hai thiết bị: một bên nhận, một bên từ chối

Hai thao tác có thể đến gần nhau. Hệ thống phải chốt đúng một kết quả đầu tiên hợp lệ theo thứ tự xử lý có thẩm quyền:

- Nếu nhận chỗ được chốt thành công trước, từ chối đến sau chỉ được báo lời mời đã được sử dụng. Không hủy đăng ký vừa tạo.
- Nếu từ chối được chốt trước, nhận chỗ đến sau không được phục hồi quyền cũ, kể cả màn hình vẫn còn nút xác nhận.

Không suy ra thứ tự từ thời gian trên thiết bị người học. Cần lưu thứ tự quyết định và thời điểm của hệ thống để giải thích khiếu nại.

### 8.2. Từ chối trùng với hết hạn

Với khoảng hiệu lực kết thúc trước 09:30, lời mời không thể được nhận hoặc từ chối hợp lệ tại 09:30 trở đi. Một tiến trình hết hạn và thao tác từ chối có thể cùng cố đóng `O-A`; chỉ một quá trình được chốt kết quả và sở hữu lượt cấp tiếp. Quá trình còn lại đọc kết quả đã có, không phát thêm lời mời.

Nếu thao tác được chốt hợp lệ lúc 09:29:59 thì là từ chối. Nếu đến lúc có thẩm quyền xử lý đã là 09:30:00 thì là hết hạn, dù người học nói đã bấm trước đó. Chính sách cần nói rõ mốc nào có giá trị, tránh để đồng hồ thiết bị quyết định quyền học tập.

### 8.3. Hai lượt xử lý cùng thấy Bình đứng đầu

Có thể xảy ra khi thông điệp từ chối được gửi lại hoặc hệ thống khôi phục sau gián đoạn. Yêu cầu nghiệp vụ là chỉ một lượt được giữ chỗ và tạo lời mời cho mục chờ đã chọn. Lượt còn lại phải nhận kết quả đã có hoặc tiếp tục với một chỗ khác thực sự còn trống, không tạo `O-B1` và `O-B2` cho cùng mục chờ.

Mỗi thao tác nguồn cần một mã chống lặp; mỗi lời mời cần mã duy nhất. Nhật ký phải liên kết được “từ chối O-A” với đúng một kết quả cấp tiếp, kể cả khi thông báo được gửi lại nhiều lần.

### 8.4. Người ngoài hàng chờ đăng ký đúng lúc chỗ được thu hồi

Nếu chính sách dành chỗ cho hàng chờ, người đăng ký trực tiếp không được chen vào khoảng giữa thu hồi `O-A` và tạo quyền mới. Chỗ ở `PENDING_ALLOCATION` vẫn chưa khả dụng cho luồng đăng ký tự do. Chỉ khi kết luận không còn ứng viên và chính sách cho phép trả chỗ, luồng đăng ký trực tiếp mới được tranh chỗ đó.

### 8.5. Đổi lịch, giảm sĩ số hoặc hủy lớp

Từ chối vẫn là một sự kiện có thật, nhưng quyền mới phải dựa vào trạng thái lớp hiện tại. Nếu lịch đổi, kiểm tra xung đột bằng lịch mới. Nếu sĩ số giảm, đánh giá sức chứa mới. Nếu lớp bị hủy, dừng cấp tiếp và đóng các quyền còn mở theo quyết định có thẩm quyền.

Không khắc phục việc lớp thiếu chỗ bằng cách đổi trạng thái từ chối của An thành đã đăng ký hoặc lấy chỗ của sinh viên đã đăng ký khác.

### 8.6. Muốn rút lại việc từ chối

Theo chính sách minh họa, không có khôi phục tự động. Nếu Dũng đã nhận quyền mới, không thu hồi quyền của Dũng chỉ vì An đổi ý. Nếu trường cho phép ngoại lệ, phải có quyết định, người phê duyệt và đánh giá ảnh hưởng; không sửa nhật ký từ chối cũ. Một yêu cầu vào hàng lại phải là yêu cầu mới theo quy tắc được công bố.

## 9. Dữ liệu và bằng chứng cần lưu

| Nhóm dữ liệu | Những trường có ý nghĩa nghiệp vụ |
|---|---|
| Phạm vi | Cơ sở, đợt đăng ký, kỳ học, học phần, lớp học phần, thành phần bắt buộc nếu có |
| Mục chờ | Mã mục chờ, sinh viên, nhóm ưu tiên, khóa xếp thứ tự, thời điểm vào hàng, trạng thái |
| Lời mời | Mã lời mời, mục chờ, phạm vi chỗ, thời điểm mở/hết hạn, trạng thái kết thúc |
| Quyết định từ chối | Người thao tác, quyền đại diện nếu có, thời điểm chốt, mã yêu cầu chống lặp |
| Cấp tiếp | Lời mời nguồn, lượt phân bổ, ứng viên đã xét, kết quả, lời mời đích hoặc lý do không cấp |
| Điều kiện học vụ | Mã chương trình của sinh viên, phiên bản quy định, kết quả kiểm tra, mốc dữ liệu và quyết định công nhận liên quan |
| Giao tin | Kênh, thời điểm gửi, kết quả giao; không dùng “đã gửi” thay cho “đã xác nhận học” |
| Ngoại lệ | Bộ phận xử lý, lý do, hạn xử lý, quyết định và người phê duyệt |

Với người bị loại khỏi lượt xét, lưu lý do đủ cụ thể để giải thích. Với người được mời, lưu căn cứ đủ để tái hiện quyết định. Không chỉ lưu một cờ `eligible = true` không biết kiểm tra theo chương trình nào.

Không công khai bảng điểm, công nợ hay lý do bị chặn của Bình, Chi cho Hà để giải thích vì sao Hà chưa đến lượt. Sinh viên chỉ cần xem trạng thái quyền của mình và thông tin thứ tự được trường cho phép; cán bộ có trách nhiệm mới được xem bằng chứng chi tiết phù hợp nhiệm vụ.

Các chỉ số vận hành hữu ích gồm thời gian từ chối đến phát hành quyền mới, số chỗ đang chờ phân bổ quá hạn, số lượt cần rà soát, số lời mời không giao được và số sự cố cấp trùng. Tỷ lệ từ chối cao cần phân tích theo bối cảnh lịch, thời hạn và lựa chọn lớp, không mặc định người học có lỗi.

## Checklist nghiệm thu

- [ ] **Từ chối hợp lệ:** kiểm chứng khi người được mời từ chối một quyền đang mở trước hạn, quyền và mục chờ của người đó kết thúc theo chính sách; quyền mới chỉ được cấp cho ứng viên tiếp theo đủ điều kiện.
- [ ] **Không tăng sĩ số sớm:** đối chiếu sau khi chuyển từ An sang Dũng nhưng Dũng chưa xác nhận, sĩ số đăng ký vẫn là 39; chỗ còn lại được giữ, không bán hoặc cấp lần nữa.
- [ ] **Đúng chương trình:** đối chiếu Dũng được xét theo `CT-CNTT-K24.2`; kết quả công nhận tín chỉ đã hiệu lực được sử dụng. Chi không được xem là đạt chỉ vì đang phúc khảo.
- [ ] **Chống lặp:** gửi lại cùng yêu cầu từ chối và xác minh trả cùng kết quả, không làm Hà được mời khi quyền của Dũng vẫn còn mở.
- [ ] **Tranh chấp nhận/từ chối:** thử hai thứ tự chốt và xác minh chỉ một kết quả cuối cùng tồn tại; kết quả thua không đảo ngược đăng ký hoặc hồi sinh lời mời.
- [ ] **Sát hạn:** thử trước hạn, đúng hạn và sau hạn; thao tác tại hoặc sau hạn không tạo kết quả từ chối hợp lệ và không khởi tạo vòng cấp tiếp trùng với vòng hết hạn.
- [ ] **Đợt đóng hoặc lớp hủy:** xác minh không phát hành quyền mới; lý do dừng được lưu và trạng thái chỗ không bị treo không giải thích được.
- [ ] **Thiếu dữ liệu:** xác minh lỗi tra cứu học vụ không bị chuyển thành lý do “không đủ điều kiện”; lượt phân bổ được đưa vào xử lý ngoại lệ có người chịu trách nhiệm và hạn xử lý.
- [ ] **Giao tin lỗi:** mô phỏng gửi thất bại và xác minh không tạo lời mời thứ hai; tra cứu chính thức vẫn cho thấy quyền đã phát hành và hạn có hiệu lực.
- [ ] **Kiểm tra lại khi nhận:** kiểm chứng người được mời vừa phát sinh trùng lịch hoặc vượt tải không được đăng ký bằng kết quả kiểm tra cũ.

Các tiêu chí trên kiểm chứng kết quả nghiệp vụ. Cách khóa dữ liệu, tổ chức tác vụ hay truyền sự kiện là lựa chọn triển khai, miễn bảo toàn các bất biến và có thể truy vết quyết định.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Đổi người nhận trên `O-A` từ An thành Dũng | Mất bằng chứng An đã từ chối; màn hình cũ và khiếu nại không còn đối chiếu được | Giữ `O-A = DECLINED`; tạo `O-D` thuộc mục chờ của Dũng và liên kết nguồn từ `O-A` |
| Mời Bình chỉ vì đứng ngay sau An | Nhầm thứ tự với đủ điều kiện; Bình đang trùng lịch | Xét Bình trước nhưng ghi lý do không đủ điều kiện theo chính sách, sau đó mới xét Chi và Dũng |
| Dùng hồ sơ phúc khảo hoặc công nhận còn chờ như kết quả đã đạt | Cho đăng ký dựa trên quyền học vụ chưa có hiệu lực | Dùng điểm/quyết định đã hiệu lực của đúng chương trình; lưu phiên bản và mốc dữ liệu kiểm chứng |
| Nguồn công nhận tín chỉ lỗi thì đánh dấu Dũng không đạt | Lỗi vận hành làm người sau vượt lượt không công bằng | Đặt lượt phân bổ vào `REVIEW_REQUIRED`, chỉ định người phụ trách và hạn xử lý; không tự đóng mục chờ Dũng vì lỗi dữ liệu |
| Tạo lời mời mới mỗi lần nhận lại yêu cầu từ chối | Một sự kiện nguồn tạo nhiều quyền cho cùng chỗ, vượt sức chứa | Đối chiếu mã chống lặp và kết quả cấp tiếp đã lưu; trả lại `O-D` đã có, không mời thêm Hà |
| Đếm thư mời đã gửi như một lần đăng ký thành công | Sĩ số tăng sớm; bỏ kiểm tra lại khi người học xác nhận | Tách số đăng ký và chỗ giữ: tại 09:13 là 39 + 1, chỉ tại xác nhận hợp lệ mới chuyển thành 40 + 0 |
| Dùng hạn 12:21 cho lời mời phát hành 11:51 | Quên giới hạn đóng đợt lúc 12:00; quyền tồn tại ngoài phạm vi được cấp | Lấy mốc sớm hơn giữa lúc phát hành + 30 phút và đóng đợt; hạn đúng là 12:00 |
| Cho đăng ký tự do trong lúc đang chọn người kế tiếp | Chỗ cuối bị người ngoài lấy trước khi cấp xong cho hàng chờ | Tính chỗ `PENDING_ALLOCATION` là chưa khả dụng; chỉ trả về luồng tự do khi có kết luận và chính sách cho phép |

## Bài thực hành

Các bài dùng bối cảnh giả định ở mục 7; mỗi bài là một biến thể **độc lập**, không cộng dồn các thay đổi. Mọi thời điểm đều ở ngày 10/08/2026, múi giờ `Asia/Ho_Chi_Minh`.

1. **Tính hạn và số chỗ:** thay giờ của `O-A` thành mở lúc 11:40, hạn 12:00; An từ chối hợp lệ lúc 11:50. Người đủ điều kiện tiếp theo được phát hành quyền lúc 11:51, đợt vẫn đóng lúc 12:00, đã đăng ký 39/40. Hãy xuất hạn quyền mới, số đăng ký và số chỗ giữ ngay sau phát hành, kèm phép tính.
2. **Giảm sức chứa:** tại 09:12 sức chứa được điều chỉnh từ 40 xuống 39 và có hiệu lực ngay, trong khi 39 người vẫn đăng ký hợp lệ. An từ chối lời mời còn hiệu lực. Hãy ghi trạng thái `O-A`, kết quả lượt cấp tiếp, việc có/không phát hành `O-D` và số đăng ký cuối lượt; giải thích vì sao không lấy chỗ của người đã đăng ký.
3. **Thiếu dữ liệu học vụ:** sau khi Bình và Chi đã bị loại với dữ liệu xác định, tại lúc xét Dũng nguồn về quyết định công nhận tín chỉ không phản hồi. Hãy quyết định có được coi Dũng không đạt để mời Hà không, rồi liệt kê trạng thái lượt phân bổ và tối thiểu ba thông tin để bàn giao rà soát.
4. **Xử lý lại và tranh suất cuối:** `O-D` đã được tạo hợp lệ lúc 09:13, chưa được xác nhận. Hệ thống nhận lại yêu cầu từ chối `O-A` ba lần và có người ngoài hàng chờ muốn đăng ký chỗ cuối. Hãy lập bảng kết quả cho hai loại yêu cầu, nêu Hà có được mời không và liệt kê bằng chứng chứng minh không phát sinh chỗ mới.
5. **Thiết kế xử lý khiếu nại:** An từ chối hợp lệ, Dũng đã được mời nhưng chưa xác nhận; An đề nghị khôi phục vì bấm nhầm. Với `MH1-WL-2026.1` không có khôi phục tự động, hãy viết ba tiêu chí nghiệm thu dạng Given–When–Then cho: yêu cầu khôi phục thông thường; yêu cầu vào hàng mới; hồ sơ ngoại lệ chưa được phê duyệt. Các tiêu chí phải giữ nguyên lịch sử `O-A` và bảo vệ quyền của Dũng, không tự đặt thêm quyền ưu tiên cho An.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Hạn là **12:00**, do bị chặn bởi giờ đóng đợt; không phải 12:21. Số đã đăng ký vẫn là 39, chỉ có thêm quyền giữ chỗ cho người được mời.
   Phép tính: `min(11:51 + 30 phút, 12:00) = 12:00`; số đăng ký/chỗ giữ là **39/1**. Lời mời mới không phải lần đăng ký mới.
2. `O-A = DECLINED`; lượt cấp tiếp là `CLOSED_NO_CAPACITY`; không tạo `O-D`. Số đăng ký vẫn là **39**, số chỗ giữ sau đóng quyền là **0**. Người đã đăng ký vẫn có hồ sơ hợp lệ; giảm sức chứa không trao quyền tự hủy đăng ký của họ để phục vụ hàng chờ.
3. Không được mời Hà bằng cách coi Dũng không đạt. Chưa kiểm chứng được khác với không đủ điều kiện. Đặt lượt phân bổ là `REVIEW_REQUIRED`; ghi tối thiểu mã lượt/lời mời nguồn, ứng viên Dũng và chương trình cần đối chiếu, nguồn dữ liệu lỗi cùng mốc kiểm tra, người phụ trách và hạn xử lý. Chỗ chưa mở cho đăng ký tự do; đến hạn phải có quyết định xử lý thay vì treo im lặng.
4. Kết quả mong đợi:

   | Loại yêu cầu | Kết quả |
   |---|---|
   | Ba lần xử lý lại từ chối `O-A` | Trả kết quả đã ghi nhận, không mở lượt cấp mới, không mời Hà |
   | Đăng ký tự do chỗ đang giữ bởi `O-D` | Không được chiếm chỗ này khi quyền còn hiệu lực |

   Bằng chứng gồm mã chống lặp của yêu cầu nguồn, trạng thái kết thúc `O-A`, liên kết lượt phân bổ đến `O-D`, mục chờ của Dũng, hạn quyền và số đếm **39 đăng ký + 1 giữ chỗ**. Không có sự kiện giải phóng chỗ mới nên không thể cấp thêm quyền.
5. Ba tiêu chí mẫu, không mở rộng chính sách minh họa:

   - **Given** `O-A` đã từ chối và `O-D` còn mở, **When** An yêu cầu khôi phục thông thường, **Then** thông báo không có khôi phục tự động, giữ `O-A = DECLINED`, không đổi người nhận hay thu hồi `O-D`. Quyền mới của Dũng không phụ thuộc việc An đổi ý.
   - **Given** lịch sử từ chối được giữ nguyên, **When** An gửi yêu cầu vào hàng mới, **Then** xét như yêu cầu mới theo điều kiện và thứ tự được công bố, không hồi sinh mục chờ cũ hoặc tự nhận lại vị trí cũ. Yêu cầu mới chưa bảo đảm được vào hàng nếu thiếu điều kiện.
   - **Given** hồ sơ ngoại lệ chưa được phê duyệt, **When** cán bộ tiếp nhận, **Then** ghi người xử lý, lý do và ảnh hưởng cần đánh giá nhưng không thay đổi quyền của Dũng; mọi thay đổi sau này phải có quyết định đúng thẩm quyền. Như vậy hồ sơ chờ duyệt không được dùng như một phê duyệt đã hiệu lực.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không thể dùng mã học phần để xác định duy nhất lời mời cần từ chối?
2. Lời mời `ACCEPTED`, mục chờ `ENROLLED` và một lần thi có phải ba tên của cùng một hồ sơ không?
3. Khi hai người có cùng thời điểm vào hàng, vì sao cần khóa phân xử hòa đã công bố thay vì chọn người trả lời thông báo nhanh hơn?
4. Một ứng viên đang học lại và có điểm mới sau phúc khảo cần được xét theo những căn cứ nào trước khi được mời?
5. Vì sao `PENDING_ALLOCATION` không thể được hiển thị như một chỗ đăng ký tự do còn trống?
6. Có thể lấy cách xử lý từ chối của một trường khác rồi mặc định áp cho `MH1-WL-2026.1` không? Cần đối chiếu điều gì?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Một học phần có nhiều lớp và kỳ học; một sinh viên còn có thể có các yêu cầu ở phạm vi khác nhau. Phải chỉ rõ mã lời mời, chủ sở hữu, lớp, kỳ và trạng thái để không từ chối nhầm quyền.
2. Không. `ACCEPTED` kết thúc quyền nhận chỗ, `ENROLLED` thể hiện mục chờ đã đi đến đăng ký thành công; lần đăng ký mới là hồ sơ học lớp. Lần thi thuộc đánh giá, không được tự tạo hoặc chuyển người sở hữu khi chuyển quyền.
3. Khóa phân xử hòa khiến thứ tự có thể tái hiện và kiểm toán. Tốc độ nhận/trả lời thông báo phụ thuộc kênh giao tin, không phải thứ tự ưu tiên đã được phê duyệt.
4. Kiểm tra quy tắc học lại của đúng cơ sở, khóa/chương trình và phiên bản đang áp dụng, cùng điểm sau phúc khảo đã được quyết định có hiệu lực tại mốc xét. Sau đó đối chiếu tiên quyết, tải, lịch và hạn chế hiện tại; không coi việc vừa nộp phúc khảo như điểm mới đã có hiệu lực.
5. Chỗ đó đang được bảo vệ cho lượt xét hàng chờ dù chưa có lời mời mới. Mở cho đăng ký tự do sẽ tạo một cuộc tranh chỗ ngoài chính sách và có thể khiến lời mời kế tiếp không còn được bảo đảm.
6. Không. Phải đối chiếu phạm vi, phiên bản, thứ tự, hạn xác nhận và đặc biệt từ chối có kết thúc mục chờ hay vẫn giữ người học trong hàng. Tài liệu trường khác là nguồn so sánh; chỉ chính sách minh họa được công bố ở mục 3 quyết định kết quả ví dụ.

</details>

## 12. Điểm cần nhớ

Chuyển quyền nhận chỗ là một chuỗi quyết định có kiểm soát: đóng quyền cũ một lần, bảo vệ chỗ khỏi bị cấp trùng, chọn đúng người kế tiếp theo chính sách, kiểm tra đúng chương trình và phát hành một quyền mới có hạn rõ ràng. Thành công của chuỗi này được đo bằng việc giữ đúng công bằng và sức chứa, không phải chỉ bằng một thông báo “đã chuyển cho người tiếp theo”.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây dùng để đối chiếu các mô hình hàng chờ, **không phải căn cứ áp quy tắc của các trường đó cho Trường Đại học Minh Hải giả định**.

1. [UBC Okanagan — Joining, viewing, and registering from course waitlists](https://students.ok.ubc.ca/ws-tutorial/joining-viewing-and-registering-from-course-waitlists/)
   Tra cứu cách phân biệt nhận chỗ, từ chối chỗ nhưng vẫn ở hàng chờ và rời hàng chờ; minh họa rằng từ chối không luôn kết thúc mục chờ như chính sách MH1 đã chọn.
2. [Oracle PeopleSoft Campus Solutions — Managing Wait Lists](https://docs.oracle.com/en/applications/peoplesoft/campus-solutions/9.2.039/student-records/managing-wait-lists.html)
   Tra cứu thứ tự hàng chờ, yêu cầu chỗ cho các thành phần lớp liên quan và kiểm tra xung đột khi chuyển sang đăng ký; đây còn có mô hình tự động đăng ký, khác luồng mời xác nhận của ví dụ.
3. [Fordham University, Academic Records — Course Registration Waitlist Instructions](https://www.fordham.edu/about/leadership-and-administration/administrative-offices/academic-records/waitlist-instructions/)
   Tra cứu sự khác nhau giữa ở hàng chờ và đăng ký thực sự, hạn nhận chỗ và cấp sang người tiếp theo khi quá hạn; dùng để so sánh chính sách thời hạn, không nhập thời hạn hay ưu tiên của Fordham vào MH1.
