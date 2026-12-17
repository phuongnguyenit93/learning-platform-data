# Cấp mã sinh viên và ngăn tạo hồ sơ trùng

> **Trọng tâm bài học:** phân biệt danh tính người học, sự kiện nhập học, hồ sơ học tập và mã sinh viên để xác lập đúng một kết quả nghiệp vụ. **Nguyên tắc cốt lõi:** chỉ cấp hoặc dùng lại mã theo chính sách có phiên bản của cơ sở, bảo vệ kết quả khi gửi lại hoặc xử lý đồng thời và không xóa lịch sử học thật để dọn trùng.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt người học, hồ sơ tuyển sinh, hồ sơ học tập và mã sinh viên.
- Xác định phạm vi duy nhất của mã và sự kiện cho phép cấp mã.
- Phân biệt một hồ sơ trùng với hai quá trình học hợp lệ của cùng một người.
- Đặc tả cách xử lý gửi lại yêu cầu, hai yêu cầu đồng thời và thông tin nhận dạng xung đột.
- Mô tả việc hợp nhất hồ sơ mà không làm mất lịch sử học tập, tài chính và quyết định học vụ.

## 1. Bài toán nằm ở đâu trong quy trình nhập học?

Một người có thể nộp nhiều hồ sơ tuyển sinh, được xét ở nhiều đợt, đổi nguyện vọng hoặc quay lại học sau khi đã tốt nghiệp. Vì vậy, hệ thống không thể áp dụng quy tắc đơn giản: **mỗi hồ sơ trúng tuyển tạo một sinh viên mới**.

Cấp mã sinh viên là bước xác lập một định danh chính thức để các bộ phận đào tạo, tài chính, khảo thí và hỗ trợ người học cùng tham chiếu. Sai ở bước này có thể làm học phí nằm ở một hồ sơ, kết quả học tập nằm ở hồ sơ khác, hoặc một người được xét tốt nghiệp hai lần trên hai tập dữ liệu không đầy đủ.

Bài học tập trung vào ba quyết định nghiệp vụ:

1. Hồ sơ nhập học này thuộc về người nào đã có hoặc chưa có trong cơ sở đào tạo?
2. Cần tạo hồ sơ học tập mới, dùng lại hồ sơ cũ hay đưa trường hợp vào đối soát?
3. Theo chính sách của cơ sở đào tạo, cần cấp mã mới hay dùng lại mã sinh viên hiện có?

Đây là phân tích nghiệp vụ giáo dục và đào tạo, không phải hướng dẫn chung về viết yêu cầu hay thiết kế cơ sở dữ liệu.

## 2. Không đồng nhất mã sinh viên với con người

### 2.1. Các đối tượng phải tách riêng

| Đối tượng | Ý nghĩa nghiệp vụ | Điều không được suy ra |
|---|---|---|
| Người học | Một cá nhân được quản lý trong phạm vi cơ sở đào tạo | Hai hồ sơ cùng tên chắc chắn là cùng người |
| Hồ sơ tuyển sinh | Một lần nộp hồ sơ cho một đợt hoặc phương thức tuyển sinh | Mỗi hồ sơ phải có một mã sinh viên riêng |
| Quyết định trúng tuyển | Căn cứ xác định việc được tiếp nhận theo phạm vi cụ thể | Trúng tuyển đồng nghĩa đã hoàn tất nhập học |
| Hồ sơ học tập | Một quá trình học thuộc chương trình, khóa và hình thức đào tạo xác định | Cùng người thì chỉ được có một hồ sơ học tập |
| Mã sinh viên | Mã nghiệp vụ chính thức theo quy tắc của cơ sở đào tạo | Mã luôn có phạm vi toàn quốc hoặc có cùng ý nghĩa ở mọi trường |
| Tài khoản truy cập | Phương tiện đăng nhập các dịch vụ | Một tài khoản chính là một hồ sơ học tập |

Ví dụ, một cựu sinh viên quay lại học chương trình thứ hai có thể có một hồ sơ người học, hai hồ sơ học tập và một hoặc hai mã sinh viên. Kết quả phụ thuộc chính sách cấp mã, không phụ thuộc vào việc tên và ngày sinh có thay đổi hay không.

Tên gọi trên biểu mẫu cũng dễ gây nhầm. “Hồ sơ sinh viên” ở bộ phận tuyển sinh có thể là bộ giấy tờ nhập học, trong khi ở phòng đào tạo lại là quá trình học. Khi thống nhất yêu cầu, cần ghi rõ đang nói đến đối tượng nào.

### 2.2. Hai mô hình cấp mã đều có thể hợp lệ

| Mô hình | Phạm vi mã | Khi cùng người học chương trình thứ hai |
|---|---|---|
| Mã theo người trong cơ sở đào tạo | Một mã chính thức cho một người trong phạm vi đã quy định | Dùng lại mã, tạo hoặc liên kết hồ sơ học tập phù hợp |
| Mã theo quá trình học | Một mã cho một hồ sơ học tập được thành lập hợp lệ | Có thể cấp mã mới, vẫn liên kết về cùng một người |

Không có cơ sở để mặc định một mô hình là quy định chung cho mọi cơ sở đào tạo. Nếu một trường có nhiều phân hiệu, đơn vị liên kết hoặc hệ thống mã cũ, còn phải xác định các đơn vị đó dùng chung hay tách không gian mã.

**Ngăn trùng người học không có nghĩa là cấm một người có nhiều quá trình học.**

## 3. Chính sách giả định dùng xuyên suốt bài

Các quy tắc và dữ liệu dưới đây là tình huống học tập tại **Cơ sở đào tạo MH giả định**, không phải quy định học vụ của một cơ sở thực tế.

### 3.1. Hồ sơ chính sách

| Thuộc tính | Giá trị giả định |
|---|---|
| Cơ sở áp dụng | MH, gồm các đơn vị đào tạo dùng chung hệ thống quản lý người học |
| Phiên bản | `MH-ID-2026.1` |
| Hiệu lực | Từ 01/08/2026, áp dụng cho các sự kiện xác lập nhập học phát sinh từ ngày này |
| Phạm vi mã | Một mã sinh viên chính thức cho một người trong toàn MH |
| Hình thức mã | `MH-` và phần số tuần tự; ví dụ `MH-000142` |
| Thời điểm cấp | Khi đủ điều kiện xác lập nhập học và việc lập/liên kết hồ sơ học tập được ghi nhận thành công |
| Mã đã dùng | Không cấp lại cho người khác, kể cả khi người học thôi học hoặc hồ sơ bị hủy |
| Người học quay lại | Dùng lại mã đã xác minh, lập/liên kết quá trình học theo quyết định tiếp nhận |
| Trường hợp chưa rõ danh tính | Chuyển đối soát; không tự cấp thêm mã chính thức để bỏ qua xung đột |

Điều kiện xác lập nhập học của MH trong ví dụ gồm: có quyết định tiếp nhận còn hiệu lực, người học đã xác nhận nhập học, bộ phận được phân quyền đã kiểm tra các điều kiện đầu vào và không còn xung đột nhận dạng đang chặn. Đây là một tập điều kiện được chọn cho bài học; không suy thành quy tắc rằng mọi trường đều cấp mã sau cùng một mốc.

Nếu một cơ sở cấp mã tạm ngay khi xác nhận nhập học, phải phân biệt mã tạm với mã chính thức, quy định phạm vi sử dụng và cách chuyển đổi. Không để mã tạm được dùng như bằng chứng hoàn tất nhập học khi chưa đủ điều kiện.

### 3.2. Chính sách mã không thay thế chính sách chương trình

Một hồ sơ học tập trong ví dụ có thể gắn với:

```text
Người học: P-142
Mã sinh viên: MH-000142
Hồ sơ học tập: HS-26-083
Khóa tuyển sinh: K26
Chương trình áp dụng: CT-CNTT-K26-v1
Chính sách cấp mã đã áp dụng: MH-ID-2026.1
```

`MH-ID-2026.1` trả lời cách nhận diện và cấp mã. `CT-CNTT-K26-v1` cùng phiên bản quy chế học vụ áp dụng trả lời những câu hỏi khác như điều kiện tiên quyết, học lại hay xét hoàn thành chương trình. Thay mã sinh viên hoặc hợp nhất hồ sơ không được tự động đổi chương trình áp dụng của khóa.

Khi thay chính sách cấp mã, cần xác định rõ hồ sơ cũ có được giữ nguyên, bổ sung mã mới hay chuyển đổi theo một quyết định riêng. Không chạy lại toàn bộ quy tắc mới rồi âm thầm đổi mã đã phát hành.

## 4. Bốn lớp chống trùng khác nhau

Chỉ kiểm tra “mã sinh viên chưa tồn tại” là chưa đủ. Một người vẫn có thể bị tạo thành hai hồ sơ với hai mã khác nhau, và cả hai mã đều duy nhất.

| Lớp kiểm tra | Câu hỏi cần trả lời | Ví dụ khóa hoặc căn cứ |
|---|---|---|
| Nhận diện người | Đây có phải một người đã có trong MH? | Liên kết danh tính đã xác minh, giấy tờ nhận dạng theo phạm vi phù hợp |
| Nguồn nhập học | Sự kiện nhập học này đã xử lý chưa? | MH + mã sự kiện nhập học từ hệ thống nguồn có thẩm quyền |
| Hồ sơ học tập | Quá trình học này đã được thành lập chưa? | Liên kết với sự kiện nhập học gốc và quyết định có liên quan |
| Mã chính thức | Mã này đã thuộc về người khác chưa? | Không gian mã MH + mã sinh viên |

### 4.1. Khóa nội bộ và mã hiển thị

Nên có định danh nội bộ ổn định cho người học và cho hồ sơ học tập. Không dùng họ tên hoặc mã sinh viên có cấu trúc như khóa duy nhất để nối mọi dữ liệu.

Lý do nghiệp vụ:

- Một người có thể thay tên hoặc thay giấy tờ.
- Có thể tồn tại mã cũ cần giữ để tra cứu chứng từ.
- Chính sách cấp mã có thể thay đổi sau một lần sáp nhập đơn vị.
- Một quá trình học có thể được bảo lưu, chuyển chương trình hoặc kết thúc mà người học vẫn là cùng một người.

Trong bài học, mã hiển thị không chứa ngày sinh, số giấy tờ hay mã ngành. Nếu một cơ sở thực sự dùng mã chứa khóa hoặc đơn vị, phải nói rõ đó là thông tin tại thời điểm cấp hay thông tin luôn cập nhật. Không tự đổi mã mỗi lần người học chuyển ngành.

### 4.2. Khóa nguồn phải do nguồn có thẩm quyền xác lập

Mã yêu cầu ngẫu nhiên do giao diện sinh ra chỉ giúp nhận diện một lần gửi. Nó không bảo đảm hai cán bộ xử lý cùng sự kiện nhập học sẽ nhận cùng khóa.

MH giả định sử dụng một mã sự kiện nhập học ổn định từ phân hệ tuyển sinh. Khi phải dùng khóa ghép, cần làm rõ đầy đủ phạm vi, chẳng hạn cơ sở, hệ thống nguồn, đợt tuyển và mã dòng tiếp nhận. Không mặc định số quyết định là duy nhất cho từng người nếu một quyết định chứa nhiều người.

Không dùng riêng tổ hợp “người + khóa + ngành” để cấm tạo mới trên mọi trường hợp. Người học có thể được tiếp nhận lại bằng một quyết định khác sau khi quá trình cũ đã kết thúc. Có được mở quá trình mới hay phải khôi phục quá trình cũ là câu hỏi học vụ cần chính sách riêng.

## 5. Dùng dữ liệu nhận dạng như thế nào?

### 5.1. Bằng chứng có độ tin cậy khác nhau

| Dữ liệu đối chiếu | Cách sử dụng phù hợp | Giới hạn |
|---|---|---|
| Định danh người đã xác minh trong cùng hệ thống | Tìm lại hồ sơ người học tương ứng | Phải kiểm tra quyền truy cập và nguồn liên kết |
| Giấy tờ nhận dạng đã xác minh | Đối chiếu theo loại giấy tờ, nơi/cơ quan cấp hoặc quốc gia khi cần và số giấy tờ | Có thể có giấy tờ mới, sai dữ liệu hoặc liên kết nhầm |
| Họ tên và ngày sinh | Tìm ứng viên có khả năng trùng | Không đủ để tự động hợp nhất |
| Email, số điện thoại | Hỗ trợ liên hệ và tìm ứng viên | Có thể dùng chung, thay đổi hoặc nhập sai |
| Địa chỉ, thông tin người liên hệ | Bổ sung ngữ cảnh đối soát | Không phải bằng chứng duy nhất về cùng người |

“Trùng số giấy tờ” chỉ có ý nghĩa khi hiểu đúng phạm vi giấy tờ. Hai loại giấy tờ hoặc hai quốc gia có thể dùng cùng chuỗi ký tự. Không lấy một ô số nhập tự do làm định danh chung cho mọi người học trong và ngoài nước.

### 5.2. Chuẩn hóa để so sánh, không xóa dữ liệu gốc

Các quy tắc chuẩn hóa cần gắn với từng loại dữ liệu:

- Bỏ khoảng trắng thừa ở đầu/cuối khi phù hợp.
- Xử lý khác biệt chữ hoa, chữ thường của mã giấy tờ theo quy tắc loại giấy tờ.
- Giữ số giấy tờ dưới dạng chuỗi để không mất số `0` ở đầu.
- Chuyển ngày sinh sang định dạng so sánh rõ ràng sau khi đã xác định ngày, tháng, năm.
- Có thể dùng tên không dấu để tìm ứng viên, nhưng không coi đó là tên chính thức thay thế.
- Giữ bản khai ban đầu và thông tin sửa đổi để truy nguyên.

Không tự bỏ dấu phân cách, ký tự hay số `0` trong mọi loại giấy tờ chỉ vì muốn hai chuỗi giống nhau.

### 5.3. Kết quả đối chiếu không chỉ có đúng hoặc sai

MH dùng bốn kết quả nghiệp vụ:

1. **Đã xác minh cùng người:** có đủ căn cứ để liên kết với người học hiện có.
2. **Có khả năng trùng:** có ứng viên tương tự nhưng chưa đủ bằng chứng; cần đối soát.
3. **Xung đột danh tính:** một dữ liệu nhận dạng đã xác minh đang gắn với người khác, hoặc các nguồn đáng tin cậy mâu thuẫn.
4. **Chưa tìm thấy:** chưa có kết quả phù hợp trong phạm vi tra cứu; không đồng nghĩa đã chứng minh đây là người hoàn toàn mới.

Theo chính sách MH, trường hợp 2 và 3 chưa được cấp mã chính thức. Trường hợp 4 chỉ được tạo người mới sau khi hoàn tất bước kiểm tra danh tính tối thiểu mà MH đã quy định.

Nếu người học chưa có giấy tờ chuẩn, bộ phận có thẩm quyền có thể dùng quy trình xác minh thay thế đã được phê duyệt. Không điền một số giả giống nhau cho tất cả các trường hợp thiếu giấy tờ. Hồ sơ công việc chờ xử lý có thể có mã tiếp nhận riêng, nhưng mã đó chưa phải mã sinh viên chính thức.

## 6. Luồng xác lập nhập học và cấp mã

```mermaid
flowchart TD
    A[Tiếp nhận sự kiện nhập học] --> B{Sự kiện đã xử lý?}
    B -->|Có| C[Trả kết quả đã lưu hoặc trạng thái đang xử lý]
    B -->|Chưa| D[Kiểm tra điều kiện nhập học và chính sách áp dụng]
    D --> E{Đủ điều kiện?}
    E -->|Không| F[Ghi nhận thiếu điều kiện, chưa cấp mã]
    E -->|Có| G[Đối chiếu người học]
    G --> H{Kết luận danh tính}
    H -->|Nghi trùng hoặc xung đột| I[Chờ đối soát]
    H -->|Cùng người đã xác minh| J[Liên kết người học hiện có]
    H -->|Người mới đã xác minh| K[Tạo người học mới]
    J --> L[Lập hoặc liên kết hồ sơ học tập]
    K --> L
    L --> M{Đã có mã hợp lệ theo phạm vi MH?}
    M -->|Có| N[Dùng lại mã]
    M -->|Chưa| O[Cấp mã mới có bảo vệ duy nhất]
    N --> P[Ghi nhận kết quả chính thức và lịch sử]
    O --> P
    P --> Q[Đồng bộ các phân hệ và thông báo]
```

### 6.1. Các điểm kiểm soát

**Trước khi cấp mã:**

- Xác định đúng cơ sở đào tạo và phiên bản chính sách có hiệu lực.
- Kiểm tra sự kiện nhập học chưa bị hủy hoặc thay thế.
- Xác định danh tính và tình trạng đối soát.
- Xác định hồ sơ học tập, khóa và phiên bản chương trình áp dụng.

**Khi ghi nhận kết quả:**

- Không được công bố thành công nếu hồ sơ học tập chưa được ghi nhận hợp lệ.
- Không để hai yêu cầu cùng tạo hai mã chính thức cho cùng người trong phạm vi MH.
- Lưu kết quả liên kết người học, hồ sơ học tập, mã sinh viên và sự kiện nguồn cùng dấu vết xử lý.
- Ghi rõ mã là cấp mới hay được dùng lại.

**Sau khi cấp mã:**

- Chuyển mã và các liên kết cần thiết sang hệ thống đào tạo, tài chính, tài khoản và thẻ sinh viên.
- Nếu một phân hệ lỗi, ghi trạng thái đồng bộ chưa hoàn tất và thử lại bằng cùng định danh.
- Không tạo thêm người hoặc cấp mã mới chỉ vì email thông báo hay tác vụ tạo tài khoản thất bại.

Việc bộ phận tài chính đã nhận một khoản tiền không tự xác nhận danh tính. Nếu cơ sở có điều kiện tài chính trước nhập học, cần kiểm tra đúng khoản thu theo chính sách, nhưng vẫn giữ riêng kết luận về người học và trạng thái thanh toán.

### 6.2. Trạng thái xử lý cần nhìn thấy

Một cấu trúc trạng thái có thể dùng cho công việc cấp mã tại MH:

| Trạng thái | Ý nghĩa | Được coi là có mã chính thức? |
|---|---|---|
| Chưa đủ điều kiện | Sự kiện chưa đáp ứng điều kiện nhập học | Không |
| Chờ đối soát danh tính | Có nghi trùng, xung đột hoặc thiếu bằng chứng | Không |
| Đủ điều kiện cấp mã | Đã qua kiểm tra, chưa hoàn tất ghi nhận | Không |
| Đã xác lập | Người, hồ sơ học tập và mã chính thức đã được ghi nhận | Có |
| Đã xác lập, chờ đồng bộ | Kết quả chính thức có, phân hệ đích còn lỗi | Có |
| Đã hủy trước xác lập | Sự kiện bị hủy trước khi có kết quả chính thức | Không |

Không dùng một ô “thành công/thất bại” để gộp cả trạng thái nhập học, cấp mã, tài khoản và đồng bộ. Người học có thể đã có mã chính thức nhưng chưa đăng nhập được vì tài khoản chưa tạo xong.

## 7. Hai bài toán dễ làm phát sinh mã trùng

### 7.1. Gửi lại cùng yêu cầu

Người học bấm nút hai lần hoặc cán bộ gửi lại vì màn hình hết thời gian chờ. Hệ thống phải phân biệt **không nhận được phản hồi** với **nghiệp vụ chưa xảy ra**.

Quy tắc MH:

- Cùng sự kiện nhập học, cùng nội dung nghiệp vụ: trả lại kết quả đã lưu, không tạo lại.
- Cùng sự kiện đang xử lý: trả trạng thái đang xử lý hoặc cho tra cứu tiến độ, không khởi tạo một lần cấp mã độc lập.
- Cùng khóa yêu cầu nhưng nội dung quan trọng khác nhau: báo xung đột, không âm thầm ghi đè.
- Cần sửa nội dung đã xác lập: dùng quy trình sửa đổi có lưu lịch sử, không giả lập một yêu cầu nhập học mới.

Ví dụ: sự kiện `NH-26-083` đã cấp `MH-000142`, nhưng phản hồi bị mất. Lần gửi lại `NH-26-083` phải trả về `MH-000142`, không cấp `MH-000143`.

### 7.2. Hai bộ phận xử lý đồng thời

Giả sử cả hai yêu cầu cùng làm các bước sau:

```text
Đọc: chưa có mã
Tự lấy mã tiếp theo
Tạo hồ sơ người học và mã
```

Nếu chỉ kiểm tra trước khi ghi, cả hai đều có thể nhìn thấy “chưa có”. Vì vậy, quy tắc duy nhất phải được bảo vệ tại điểm ghi nhận, không chỉ bằng việc vô hiệu hóa nút trên màn hình.

Các bất biến cần yêu cầu hệ thống bảo đảm:

```text
Trong MH, một mã chính thức không thuộc về hai người khác nhau.
Trong MH, một người đã xác định không nhận hai mã chính thức đang có hiệu lực.
Một sự kiện nhập học không tạo hai kết quả xác lập độc lập.
Một yêu cầu thất bại khi ghi không được thông báo là đã cấp mã thành công.
```

Khi một yêu cầu thắng và ghi thành công, yêu cầu còn lại phải đọc lại kết quả hoặc chuyển sang giải quyết xung đột. Nó không được tiếp tục cấp một mã khác như cách “khắc phục lỗi trùng”.

**Giới hạn cần nhận diện:** bảo vệ duy nhất trên định danh người nội bộ không ngăn được hai hồ sơ người khác nhau cùng đại diện một người thật. Với giấy tờ đã xác minh, còn cần bảo vệ liên kết nhận dạng trong phạm vi phù hợp và xử lý trường hợp tranh chấp liên kết. Khi chưa có căn cứ nhận dạng ổn định, phải dựa vào quy trình đối soát và chấp nhận rằng tìm ứng viên chỉ giảm rủi ro, không chứng minh tuyệt đối không trùng.

Các trường hợp hai bộ phận nhập hai sự kiện khác nhau cho cùng người cũng phải đi qua lớp nhận diện người. Tính lặp an toàn của một sự kiện không thay thế chống trùng danh tính giữa các sự kiện.

## 8. Quản lý vòng đời của mã

### 8.1. Mã đã phát hành không phải số thứ tự có thể tái chế

Theo `MH-ID-2026.1`:

- Mã chính thức đã phát hành không cấp cho người khác.
- Thôi học, bảo lưu, tốt nghiệp hoặc quay lại học không làm mất danh tính người học.
- Người học đổi ngành không tự động đổi mã.
- Nếu phát hành nhầm mã, phải có quyết định xử lý, liên kết mã cũ và mã được giữ lại; không xóa dấu vết.
- Khoảng trống trong dãy số do giữ chỗ, hủy hoặc lỗi có thể chấp nhận theo chính sách. Không cố lấp số trống bằng cách tái sử dụng mã đã công bố.

Không có yêu cầu nghiệp vụ nào trong ví dụ buộc mã phải liên tiếp không có khoảng trống. Nếu một cơ sở có yêu cầu đó, cần phân tích riêng ảnh hưởng đến đối soát và khả năng xử lý đồng thời.

### 8.2. Mã cũ, mã bị ngừng và mã thay thế

Cần phân biệt:

- **Mã hiện hành:** dùng trong giao dịch mới.
- **Mã lịch sử:** từng được sử dụng trên dữ liệu hợp lệ, vẫn cần tra cứu.
- **Mã ngừng do cấp trùng:** không dùng để tạo giao dịch mới, chuyển tra cứu đến hồ sơ đã được xác định đúng.
- **Mã được giữ chỗ nhưng chưa phát hành:** chưa phải kết quả cấp mã chính thức.

Tra cứu mã lịch sử không đồng nghĩa tự động cho phép đăng nhập. Liên kết danh tính nghiệp vụ và xác thực tài khoản là hai vấn đề khác nhau; xử lý sai có thể làm lộ dữ liệu của người khác.

## 9. Xử lý nghi trùng và hợp nhất hồ sơ

### 9.1. Không hợp nhất chỉ vì một điểm tương đồng

Một hàng đợi đối soát cần cho cán bộ thấy:

- Sự kiện nhập học cần giải quyết và lý do bị chặn.
- Các hồ sơ ứng viên, dữ liệu giống và khác nhau.
- Nguồn, thời điểm và trạng thái xác minh của từng dữ liệu.
- Các quá trình học đang gắn với mỗi hồ sơ.
- Hạn xử lý liên quan đến đợt nhập học và người chịu trách nhiệm.

Cán bộ có thẩm quyền có thể kết luận: cùng người, khác người, thông tin khai sai cần sửa hoặc chưa đủ bằng chứng. Nếu xác định là hai người khác nhau, cần lưu căn cứ và phạm vi kết luận để hệ thống không liên tục chặn lại chỉ vì cùng tên.

Đối với đổi giấy tờ, phải có liên kết giấy tờ cũ và mới sau xác minh. Không xóa giấy tờ cũ rồi coi hồ sơ mất căn cứ nhận dạng. Ngược lại, không tự nối hai hồ sơ chỉ vì người dùng khai rằng giấy tờ đã được đổi.

### 9.2. Hợp nhất là một quyết định có kiểm soát

Khi đã xác minh hai hồ sơ người thực chất là một người:

1. Chỉ định hồ sơ người được giữ và mã chính thức được giữ theo chính sách, không tùy ý chọn bản mới nhất.
2. Lập danh sách liên kết bị ảnh hưởng: tuyển sinh, quá trình học, khoản thu, kết quả học tập, tài khoản, thẻ và văn bản đã phát hành.
3. Phân biệt liên kết sai với dữ liệu học tập có thật cần giữ nguyên.
4. Xin phê duyệt ở mức mà chính sách MH quy định; lưu người đề xuất, người duyệt, căn cứ và thời điểm.
5. Chuyển các tham chiếu phù hợp về hồ sơ được giữ; tạo quan hệ truy nguyên từ hồ sơ/mã ngừng sang hồ sơ/mã đúng.
6. Đồng bộ các phân hệ, kiểm tra dữ liệu mồ côi và giao dịch còn tham chiếu mã cũ.
7. Chuẩn bị cách khôi phục liên kết nếu kết luận hợp nhất sai; không xóa phá hủy hồ sơ nguồn.

Từ thời điểm lập danh sách ảnh hưởng đến khi hoàn tất, cần kiểm soát giao dịch mới trên hai hồ sơ. Nếu vẫn cho ghi tự do mà không có cơ chế chuyển tiếp, một khoản thu hoặc kết quả mới có thể tiếp tục rơi vào hồ sơ đã ngừng.

### 9.3. Không “dọn trùng” bằng cách xóa lịch sử học tập

Phải giữ các khác biệt sau:

| Đối tượng | Cách phân biệt | Rủi ro nếu gộp theo mỗi mã học phần |
|---|---|---|
| Học phần | Đơn vị kiến thức trong danh mục và chương trình | Không xác định được người học đã học vào dịp nào |
| Lớp học phần | Một lần mở học phần cụ thể trong kỳ học, có nhóm và lịch riêng | Mất thông tin lớp, giảng viên, lịch và sĩ số |
| Kỳ học | Khoảng tổ chức đào tạo theo lịch của cơ sở | Gộp kết quả ở các kỳ khác nhau |
| Lần đăng ký | Một giao dịch đăng ký của người học vào lớp học phần | Xóa nhầm lần học lại hoặc làm sai chỗ đang giữ |
| Lần thi | Một lần dự thi gắn với quy định đánh giá và lần học liên quan | Mất lần thi bổ sung hoặc lịch sử điểm |
| Công nhận tín chỉ | Một quyết định công nhận dựa trên minh chứng và chương trình đích | Tự biến thành một lần học đã hoàn tất tại trường |

Ví dụ, cùng học phần `HP-CSDL` có lần đăng ký ở kỳ 1 bị không đạt và lần học lại ở kỳ 3 đã đạt. Đây không phải hai dòng trùng chỉ vì sau hợp nhất chúng thuộc cùng người. Lịch sử phúc khảo của một lần thi cũng phải giữ liên kết với lần thi đó, không chuyển thành một lần thi mới.

Nếu sau hợp nhất phát hiện cùng người đang giữ hai chỗ ở cùng lớp, phải chuyển xử lý theo chính sách đăng ký của kỳ học. Không tự tăng chỗ trống, xóa danh sách chờ hoặc chọn ngẫu nhiên một lần đăng ký. Các điều kiện tiên quyết, trùng lịch, học lại và công nhận tín chỉ vẫn được kiểm tra theo hồ sơ học tập, chương trình áp dụng cho khóa và phiên bản quy chế tương ứng.

Tương tự, không xóa một khoản thu chỉ vì hai khoản cùng số tiền. Cần đối chiếu đúng nghĩa vụ, giao dịch và chứng từ; chuyển người có thẩm quyền xử lý nếu thực sự thu trùng.

## 10. Bảng quyết định cho bộ phận nhập học

Áp dụng trong phạm vi `MH-ID-2026.1`; mọi hàng có “đã xác minh” đều giả định đủ bằng chứng theo quy trình MH.

| Tình huống | Hành động đối với người học | Hành động đối với hồ sơ học tập và mã |
|---|---|---|
| Sự kiện nguồn đã xác lập thành công | Không tạo người mới | Trả lại hồ sơ và mã đã lưu |
| Sự kiện chưa đủ điều kiện nhập học | Chưa kết luận bằng việc cấp mã | Giữ công việc chờ xử lý, chưa cấp mã |
| Người mới, đủ điều kiện và đã xác minh | Tạo người học | Tạo hồ sơ học tập hợp lệ, cấp một mã |
| Cùng người đã có mã, sự kiện mới hợp lệ | Liên kết người đã có | Tạo/liên kết hồ sơ học tập phù hợp, dùng lại mã |
| Cùng người nhưng có dấu hiệu tạo lặp cùng quá trình học | Không tạo thêm người | Đối chiếu nguồn, dùng lại kết quả hoặc chuyển xử lý; không tự tạo hồ sơ học tập thứ hai |
| Chỉ trùng tên và ngày sinh | Tạo hồ sơ đối soát ứng viên | Chưa tự hợp nhất hay cấp thêm mã chính thức |
| Giấy tờ đã xác minh xung đột giữa hai người | Chặn cấp và chuyển người có thẩm quyền | Không tự sửa giấy tờ hoặc chuyển mã |
| Đã cấp mã, tạo tài khoản thất bại | Giữ người học đã xác lập | Thử lại tạo tài khoản với cùng mã |
| Đã có mã nhưng sau đó thôi học | Giữ danh tính và lịch sử | Đổi trạng thái học tập theo quyết định; không cấp mã đó cho người khác |

Đối với chuyển trường, liên kết đào tạo hoặc tiếp nhận từ hệ thống khác, mã bên ngoài là một định danh có nguồn gốc riêng. Chỉ chuyển thành mã nội bộ khi chính sách MH quy định rõ; không mặc định cùng chuỗi mã nghĩa là cùng người.

## Sản phẩm mẫu và ví dụ đối chiếu

Các ví dụ 11.1–11.3 là những tình huống độc lập với nhau và với đoạn minh họa ở mục 3.2; không ghép các dữ kiện chương trình chỉ vì một mã ví dụ xuất hiện lại.

### 11.1. Cựu sinh viên quay lại học

Dữ kiện độc lập:

- P-142 có mã `MH-000142`, quá trình học HS-20-011 đã tốt nghiệp.
- Sự kiện NH-26-083 tiếp nhận cùng người vào chương trình thứ hai.
- Danh tính đã xác minh, sự kiện hợp lệ và chương trình cho phép tiếp nhận.
- Hồ sơ mới áp dụng `CT-QTKD-K26-v1`.

**Kết quả:** dùng P-142 và `MH-000142`; tạo hồ sơ học tập mới gắn với NH-26-083. Không mở lại HS-20-011 chỉ vì cùng mã sinh viên. Không tự mang toàn bộ kết quả cũ sang chương trình mới; công nhận tín chỉ cần quyết định riêng theo chương trình đích.

### 11.2. Hai hồ sơ giống tên nhưng khác người

Dữ kiện độc lập:

- Hai hồ sơ có cùng họ tên và ngày sinh.
- Giấy tờ đã được kiểm tra và chứng minh là hai người khác nhau.
- Mỗi người có sự kiện nhập học riêng, đủ điều kiện theo MH.

**Kết quả:** hai hồ sơ người học, hai hồ sơ học tập và hai mã chính thức. Lưu kết luận khác người để giảm cảnh báo lặp. Không cho phép một cán bộ hợp nhất chỉ dựa trên tên không dấu.

### 11.3. Ví dụ hoàn chỉnh: cấp mã, lỗi đồng bộ và gửi lại

Dữ kiện độc lập:

- NH-26-091 đã ghi nhận mã `MH-000151` và hồ sơ học tập thành công.
- Hệ thống tạo tài khoản chưa phản hồi.
- Cán bộ bấm “xử lý lại”.

**Kết quả:** tra lại NH-26-091, giữ nguyên `MH-000151`, đưa tác vụ tạo tài khoản vào thử lại có kiểm soát. Thông báo đúng: “Đã xác lập nhập học, tài khoản đang được xử lý”, không nói “chưa có mã”.

**Đầu vào trước khi xác lập:** MH áp dụng `MH-ID-2026.1`; NH-26-091 thuộc hệ thống tuyển sinh của MH, quyết định tiếp nhận QD-26-091 còn hiệu lực, người học đã xác nhận nhập học và đủ điều kiện đầu vào. Người này đã qua xác minh tối thiểu, không có ứng viên nghi trùng và chưa có mã; chương trình đích là `CT-CNTT-K26-v1`, khóa K26. Tại bước ghi nhận thành công, hệ thống đã tạo P-151, HS-26-091 và cấp mã hợp lệ `MH-000151` nêu trên.

**Sản phẩm đầu ra: bản ghi kết quả và tiêu chí nghiệm thu cho ca này.**

| Nhóm dữ liệu kết quả | Giá trị phải lưu |
|---|---|
| Phạm vi và nguồn | Cơ sở MH; nguồn tuyển sinh MH; sự kiện NH-26-091; quyết định QD-26-091 |
| Danh tính và quá trình học | P-151; HS-26-091; khóa K26; chương trình `CT-CNTT-K26-v1` |
| Kết quả cấp mã | `MH-000151`; hành động cấp mới; chính sách `MH-ID-2026.1` |
| Dấu vết | Tham chiếu kết luận xác minh; người xử lý có thẩm quyền; thời điểm ghi nhận thực tế; nội dung nghiệp vụ đã chấp nhận |
| Trạng thái sau lỗi tài khoản | Đã xác lập, chờ đồng bộ; tác vụ tạo tài khoản gắn với P-151 và cùng mã, chưa có xác nhận hoàn tất |

| Ca nghiệm thu | Given: điều kiện ban đầu | When: sự kiện | Then: kết quả bắt buộc |
|---|---|---|---|
| Xác lập lần đầu | Đầu vào hợp lệ như trên, chưa có kết quả nguồn | Cán bộ xác lập nhập học | Ghi một liên kết NH-26-091 → P-151 → HS-26-091 và `MH-000151`; chỉ báo đã xác lập sau khi ghi thành công |
| Đồng bộ lỗi | Kết quả chính thức đã lưu | Tác vụ tạo tài khoản hết thời gian chờ | Giữ kết quả cấp mã; ghi chờ đồng bộ và tra cứu/thử lại tác vụ bằng cùng định danh, không cấp mã khác |
| Gửi lại không đổi nội dung | NH-26-091 đã có kết quả chính thức | Cán bộ bấm xử lý lại | Trả lại P-151, HS-26-091, `MH-000151` và trạng thái đồng bộ thực tế; số người, hồ sơ học tập và mã cấp thêm đều bằng 0 |
| Kết thúc luồng | Phân hệ tài khoản đã xác nhận thành công cho cùng người | Nhận kết quả đồng bộ | Đánh dấu tác vụ hoàn tất; người học tra cứu được cùng mã, không coi đây là một lần nhập học khác |

**Ba lựa chọn thiết kế và lý do:**

1. Dùng cặp phạm vi nguồn và mã sự kiện làm căn cứ tra cứu kết quả, vì nút bấm hoặc mã phiên giao diện có thể đổi khi cán bộ gửi lại.
2. Ghi quan hệ người–quá trình học–chương trình theo khóa cùng kết quả cấp mã, vì có mã nhưng thiếu hồ sơ học tập vẫn chưa đủ căn cứ để đăng ký học phần hoặc xét tiến độ.
3. Tách kết quả chính thức khỏi tác vụ tài khoản, vì lỗi truyền tin không phủ nhận nhập học đã xảy ra; kiểm tra kết quả đích trước khi thử lại cũng tránh tạo tài khoản lặp.

**Nhánh ngoại lệ:** nếu lần gửi lại NH-26-091 đổi chương trình sang `CT-QTKD-K26-v1`, không trả thành công như thể yêu cầu mới đã được thực hiện và không ghi đè HS-26-091. Trả xung đột nội dung, giữ kết quả cũ và chuyển quy trình sửa/chuyển chương trình có thẩm quyền; lưu cả yêu cầu bị từ chối lẫn quyết định sửa nếu có. Một sửa đổi được duyệt không được làm mất dấu vết `CT-CNTT-K26-v1` tại thời điểm nhập học.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Mỗi quyết định trúng tuyển tạo một người mới | Nhầm hồ sơ tuyển sinh với cá nhân; người đổi nguyện vọng bị tách học phí và điểm | Sai: tạo người từ mỗi dòng trúng tuyển → Đúng: kiểm tra sự kiện tiếp nhận hợp lệ rồi nhận diện người trước khi lập quá trình học |
| Ghép hai hồ sơ vì cùng tên không dấu và ngày sinh | Dữ liệu tìm ứng viên bị dùng như bằng chứng; có thể chuyển điểm và quyền truy cập sang người khác | Chuyển đối soát, so sánh nguồn xác minh; chỉ liên kết sau kết luận có thẩm quyền, lưu cả kết luận khác người |
| Dùng số giấy tờ như số nguyên và bỏ mọi ký tự | Làm mất số 0 đầu hoặc nhập nhằng loại/quốc gia cấp; vừa bỏ sót vừa tạo nghi trùng sai | Giữ bản gốc dạng chuỗi, chuẩn hóa theo từng loại giấy tờ và đối chiếu đủ phạm vi; không sửa toàn bộ dữ liệu để ép khớp |
| Thử lại tạo người và cấp mã khi tài khoản lỗi | Gộp lỗi đồng bộ với lỗi nghiệp vụ; một lần nhập học sinh nhiều mã | Tra cứu kết quả theo sự kiện; giữ mã đã cấp và chỉ xử lý lại tác vụ tài khoản chưa hoàn tất |
| Chỉ kiểm tra mã chưa tồn tại trước khi ghi | Hai yêu cầu cùng nhìn thấy trạng thái trống; mỗi yêu cầu đều cấp thành công một mã khác | Bảo vệ duy nhất tại điểm xác lập cho người, nhận dạng đã xác minh và sự kiện; yêu cầu thua đọc lại kết quả hoặc báo xung đột |
| Khi hợp nhất, giữ mỗi mã học phần một dòng hoặc trả ngay một suất cho danh sách chờ | Nhầm lịch sử học lại/lần thi với dữ liệu trùng và nhầm số dòng với chỗ thực tế | Giữ định danh lần đăng ký, lần thi, phúc khảo và công nhận tín chỉ; xử lý hai đăng ký cùng lớp theo chính sách kỳ học rồi tính lại chỗ thực sự được giải phóng |
| Cấp lại mã người đã thôi học cho người mới | Coi mã là số thứ tự có thể tái chế; chứng từ cũ tra ra sai người | Đánh dấu trạng thái học tập, giữ liên kết mã lịch sử và cấm tái cấp mã đã phát hành theo `MH-ID-2026.1` |

## Bài thực hành

Các bài 1–4 độc lập, đều áp dụng `MH-ID-2026.1`. Không cộng gộp số lượng giữa các bài. Với bài 1–3, hãy xác định: có tạo người học mới và hồ sơ học tập mới không, cấp mới bao nhiêu mã chính thức, trả kết quả/trạng thái nào và lưu căn cứ gì để xử lý lại an toàn.

### Bài 1 (tình huống B). Một người, hai quá trình học

- P-088 đã có mã `MH-000088` và quá trình học HS-21-022 đã tốt nghiệp.
- NH-26-202 tiếp nhận chính người đó vào chương trình thứ hai được phép học.
- Danh tính đã xác minh; NH-26-202 chưa được xử lý; mọi điều kiện nhập học đã đủ.
- Hồ sơ mới phải áp dụng `CT-NN-K26-v2`.

**Đầu ra:** một dòng kết quả người–mã–hồ sơ học tập–chương trình và danh sách căn cứ cần lưu; nêu cách giữ quá trình đã tốt nghiệp.

### Bài 2 (tình huống C). Chưa đủ bằng chứng

- NH-26-203 có họ tên, ngày sinh giống P-070.
- Email của hai hồ sơ khác nhau; người nộp khai đã đổi giấy tờ nhưng chưa cung cấp bằng chứng liên kết.
- Các điều kiện nhập học khác đã đủ.
- MH chưa có kết luận xác minh danh tính và không cho bỏ qua bước này để cấp mã chính thức.

**Đầu ra:** quyết định tại thời điểm hiện tại, bản ghi công việc đối soát tối thiểu và điều kiện để xử lý tiếp; không dự đoán trước hai hồ sơ là cùng hay khác người.

### Bài 3 (tình huống A). Hai yêu cầu cùng một sự kiện

- NH-26-201 tiếp nhận một người mới đã xác minh, đủ điều kiện nhập học.
- Hai yêu cầu đến gần như đồng thời, cùng mã sự kiện và cùng nội dung.
- Chưa có kết quả nào được ghi nhận trước hai yêu cầu này.

**Đầu ra:** số kết quả cuối cùng, phản hồi của yêu cầu thắng và yêu cầu còn lại, cùng hai tiêu chí nghiệm thu kiểm tra tại điểm ghi nhận thay vì chỉ khóa nút giao diện.

### Bài 4 (tình huống D). Hợp nhất và kiểm chứng chỗ cuối của lớp

Quyết định đã duyệt QD-HN-04 xác minh P-310 và P-311 là cùng người, giữ P-310 và mã `MH-000310`, ngừng mã cấp trùng `MH-000311` nhưng giữ tra cứu lịch sử. Quyết định xác minh các bản ghi sau cùng thuộc quá trình học HS-26-310, khóa K26, chương trình `CT-CNTT-K26-v1`. Không phải suy luận lại danh tính trong bài này.

- Kỳ HK2-26: LHP-CSDL-262 của HP-CSDL có sức chứa 30, gồm 29 người khác đang giữ chỗ hợp lệ. Do lỗi danh tính tách đôi, DK-1 của P-310 và DK-2 của P-311 đều được ghi giữ chỗ tại lớp này; DK-1 được ghi nhận trước DK-2. Q-022 đứng đầu danh sách chờ, chưa giữ chỗ.
- Quy tắc giả định `MH-DK-2026.1` áp dụng tại MH cho kỳ HK2-26, khóa K26: một người chỉ giữ một chỗ trong cùng lớp; khi sửa trùng đã được phê duyệt, giữ lần đăng ký đủ điều kiện sớm nhất, vô hiệu hóa lần trùng sau và lưu lý do. Chỉ xét người chờ khi thực sự còn chỗ; không dùng số dòng bị vô hiệu hóa như số chỗ giải phóng.
- Theo `CT-CNTT-K26-v1`, HP-CSDL yêu cầu HP-CSLT đã đạt; CN-01 là quyết định công nhận HP-CSLT hợp lệ cho chính HS-26-310 và phiên bản chương trình này. LHP-CSDL-262 học thứ Ba ca 1, LHP-MANG-262 mà người này đang đăng ký học thứ Ba ca 2; MH quy định hai ca không giao nhau nên không trùng lịch.
- Lần đăng ký DK-0 của HP-CSDL ở HK1-26 có lần thi TT-0 không đạt và phúc khảo PK-0 chưa có kết luận. `MH-DK-2026.1` cho phép học lại dựa trên kết quả chính thức đang có; phúc khảo chưa kết luận chưa đổi kết quả đó. Không có điều kiện học lại hoặc chặn học vụ nào khác trong ca này.

**Đầu ra:** bảng xử lý mã cũ, DK-1, DK-2 và Q-022; kiểm chứng tiên quyết, lịch, học lại; tính số chỗ còn được giữ sau sửa trùng. Liệt kê các liên kết của DK-0, TT-0, PK-0, CN-01 cần bảo toàn và giải thích vì sao không gộp chúng theo HP-CSDL.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

| Tình huống | Người học mới | Hồ sơ học tập mới | Mã cấp mới | Kết luận |
|---|---:|---:|---:|---|
| Bài 1 (B) | 0 | 1 | 0 | Dùng `MH-000088`; giữ quá trình cũ và gắn chương trình mới vào hồ sơ mới |
| Bài 2 (C) | 0 ở bước hiện tại | 0 ở bước hiện tại | 0 | Chờ đối soát; chưa đủ cơ sở để tạo người mới hay dùng mã của P-070 |
| Bài 3 (A) | 1 | 1 | 1 | Chỉ một kết quả xác lập; cả hai yêu cầu cuối cùng tham chiếu cùng kết quả |
| Bài 4 (D) | 0 | 0 | 0 | Sửa liên kết theo quyết định đã duyệt; giữ mã chính thức và xử lý đăng ký trùng theo chính sách kỳ học |

1. **Bài 1:** kết quả liên kết P-088 → `MH-000088` → một hồ sơ học tập mới của NH-26-202 → `CT-NN-K26-v2`, khóa K26. Giữ nguyên HS-21-022 đã tốt nghiệp, vì nhập học chương trình thứ hai là quá trình mới chứ không phải mở lại quá trình cũ. Lưu căn cứ cùng người, quyết định tiếp nhận, mã sự kiện, chính sách cấp mã và phiên bản chương trình; không tự công nhận tín chỉ từ chương trình trước.
2. **Bài 2:** tạo công việc “Chờ đối soát danh tính” cho NH-26-203, giữ bản khai ban đầu, ứng viên P-070, dữ liệu giống/khác, yêu cầu bằng chứng liên kết giấy tờ cũ–mới, người chịu trách nhiệm và lý do chặn. Chỉ tiếp tục khi người có thẩm quyền kết luận từ bằng chứng hợp lệ; nếu kết luận khác người thì thực hiện quy trình tạo người mới, nếu cùng người thì dùng hồ sơ đã xác minh. Email khác nhau không tự chứng minh khác người; các số 0 chỉ mô tả thời điểm đang chờ.
3. **Bài 3:** yêu cầu thắng trả kết quả đã xác lập; yêu cầu còn lại trả đang xử lý nếu chưa có kết quả hoặc đọc lại đúng kết quả đã lưu khi việc ghi hoàn tất. Lưu mã sự kiện có phạm vi nguồn, dấu vết nội dung đã chấp nhận và các liên kết kết quả. Hai tiêu chí nghiệm thu: (a) cho hai yêu cầu cùng vượt bước đọc “chưa có”, cuối cùng chỉ ghi một người, một hồ sơ học tập, một mã; (b) gửi lại sau mất phản hồi nhận đúng kết quả cũ, số bản ghi nghiệp vụ mới bằng 0. Bảo vệ tại điểm ghi mới ngăn được việc hai màn hình cùng vượt kiểm tra ban đầu.
4. **Bài 4:** kết quả xử lý như bảng dưới. CN-01 thỏa tiên quyết đúng quá trình và chương trình đích; ca 1 và ca 2 không giao nhau nên không trùng lịch; kết quả chính thức TT-0 vẫn không đạt nên đủ điều kiện học lại theo phiên bản chính sách đã cho. DK-1 đủ điều kiện và sớm hơn nên được giữ.

| Đối tượng bài 4 | Xử lý và lý do |
|---|---|
| `MH-000310`, `MH-000311` | Giữ mã đầu; ngừng mã cấp trùng sau, liên kết tra cứu về P-310 theo QD-HN-04, không tái cấp mã cũ và không tự chuyển quyền tài khoản |
| DK-1 | Giữ một lần đăng ký hiệu lực vào LHP-CSDL-262 cho HS-26-310 |
| DK-2 | Vô hiệu hóa vì trùng lần giữ chỗ sau sửa danh tính, lưu bản ghi, lý do và quyết định; không xóa để che lỗi |
| Sĩ số và Q-022 | Sau sửa có 29 + 1 = 30 chỗ được giữ, còn 0 chỗ; Q-022 vẫn chờ. Con số 31 trước sửa là dữ liệu ghi sai, bỏ một dòng trùng không tạo ra chỗ thứ 31 hợp lệ |
| DK-0, TT-0, PK-0 | Giữ DK-0 thuộc lớp của HK1-26, TT-0 thuộc lần đăng ký đó và PK-0 thuộc TT-0; không ghép vào DK-1 của HK2-26. Phúc khảo có kết luận sau này phải đi qua quy trình cập nhật kết quả riêng |
| CN-01 | Giữ quyết định công nhận HP-CSLT, minh chứng, HS-26-310 và `CT-CNTT-K26-v1`; không biến thành lần thi hay lần học lại của HP-CSDL |

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “mọi mã sinh viên đều khác nhau” chưa chứng minh không có hồ sơ người học trùng?
2. Phạm vi cơ sở đào tạo và phiên bản chính sách ảnh hưởng thế nào đến quyết định cấp hay dùng lại mã?
3. Tại sao “chưa tìm thấy hồ sơ” khác với “đã xác minh đây là người mới”?
4. Nếu cùng mã sự kiện nhưng nội dung trọng yếu khác nhau, vì sao không được âm thầm trả kết quả cũ như một lần thành công mới?
5. Mã lịch sử dẫn về đúng hồ sơ có đồng nghĩa người nhập mã đó được quyền đăng nhập không?
6. Vì sao khi hợp nhất phải giữ riêng học phần, lớp học phần, kỳ học, lần đăng ký và lần thi?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Mã có thể đều duy nhất nhưng hai hồ sơ người khác nhau vẫn đại diện cùng một cá nhân. Phải kiểm tra cả danh tính, sự kiện nguồn và quá trình học, không chỉ không gian mã.
2. Mã có thể theo người hoặc theo quá trình học, dùng chung hoặc tách giữa đơn vị. Cần dùng chính sách có hiệu lực cho sự kiện tại đúng cơ sở, lưu phiên bản đã áp dụng để giải thích kết quả và không đổi hồi tố tùy tiện.
3. Chưa tìm thấy chỉ là kết quả tra cứu trong phạm vi và chất lượng dữ liệu hiện có. Người nộp có thể đổi giấy tờ hoặc dữ liệu cũ sai, nên vẫn phải qua xác minh tối thiểu trước khi tạo người mới.
4. Kết quả cũ chỉ đáp ứng nội dung đã chấp nhận, không chứng minh thay đổi mới đã thực hiện. Phải báo xung đột và chuyển sửa đổi có kiểm soát để tránh làm sai chương trình, điều kiện nhập học hoặc dấu vết phê duyệt.
5. Không. Liên kết mã phục vụ nhận diện và tra cứu nghiệp vụ; xác thực tài khoản và quyền truy cập phải được kiểm tra riêng, nếu không người biết mã cũ có thể xem dữ liệu của người khác.
6. Các đối tượng có ý nghĩa và thời điểm khác nhau: một học phần có nhiều lớp theo kỳ, một người có thể đăng ký học lại và có nhiều lần thi. Gộp theo học phần làm mất lịch sử điểm, phúc khảo, lịch và chỗ giữ; công nhận tín chỉ cũng phải giữ quyết định riêng theo chương trình đích.

</details>

## 13. Các tiêu chí nghiệm thu quan trọng

### Nhận diện và điều kiện cấp

- Một sự kiện chưa đủ điều kiện không sinh mã chính thức dù có đủ dữ liệu cá nhân.
- Cùng tên, ngày sinh hoặc số điện thoại không tự động gây hợp nhất.
- Người đã có mã tại MH được nhận diện và dùng lại mã theo chính sách, kể cả đã tốt nghiệp.
- Người không có loại giấy tờ thường dùng được chuyển đúng quy trình thay thế, không được điền số giả để vượt kiểm tra.
- Kết quả xác lập lưu được cơ sở, chính sách và phiên bản đã áp dụng.

### Gửi lại và đồng thời

- Gửi lại cùng sự kiện sau khi mất phản hồi nhận lại cùng mã và hồ sơ học tập.
- Cùng khóa yêu cầu nhưng khác nội dung trọng yếu phải được báo xung đột.
- Hai yêu cầu đồng thời cùng sự kiện không tạo hai người, hai hồ sơ học tập hoặc hai mã.
- Hai sự kiện khác nhau có cùng nhận dạng đã xác minh không âm thầm tạo hai người.
- Lỗi đồng bộ không làm chạy lại nghiệp vụ cấp mã.

### Sửa sai và lịch sử

- Hủy nhập học sau cấp mã giữ được dấu vết mã đã phát hành và quyết định hủy.
- Đổi tên, đổi giấy tờ hoặc chuyển ngành không tự tạo người mới.
- Hợp nhất sai có thể truy nguyên và khôi phục liên kết bằng quy trình kiểm soát.
- Hợp nhất không làm mất lần đăng ký học lại, lần thi, phúc khảo hoặc quyết định công nhận tín chỉ.
- Tra cứu mã lịch sử tìm được đúng hồ sơ được giữ nhưng không tự cấp quyền truy cập tài khoản.

Các tiêu chí đồng thời cần được kiểm tra ở điểm ghi nhận nghiệp vụ, không chỉ bằng thao tác tuần tự trên hai màn hình.

## 14. Theo dõi chất lượng và bảo vệ dữ liệu

### 14.1. Chỉ số nên theo dõi

| Chỉ số | Ý nghĩa vận hành |
|---|---|
| Số hồ sơ nghi trùng theo đợt nhập học | Khối lượng cần đối soát, chưa phải số trùng đã xác nhận |
| Số trường hợp trùng đã xác minh | Chất lượng nhận diện và nhập dữ liệu |
| Thời gian chờ đối soát | Nguy cơ người học chậm hoàn tất nhập học |
| Số yêu cầu gửi lại được trả kết quả cũ | Khả năng xử lý lặp an toàn |
| Số kết quả đã xác lập nhưng chưa đồng bộ | Việc cần xử lý giữa các phân hệ |
| Số lần hợp nhất bị kết luận sai | Chất lượng quyết định và nhu cầu cải thiện phê duyệt |

Phải xác định mẫu số khi dùng tỷ lệ: chẳng hạn số trùng đã xác minh chia cho số sự kiện nhập học được kiểm tra trong cùng đợt. Không diễn giải mọi cảnh báo giống tên là hồ sơ trùng thực tế.

Không đặt mục tiêu “càng ít cảnh báo càng tốt” nếu điều đó chỉ đạt được bằng cách bỏ kiểm tra. Cần cân bằng tốc độ nhập học với mức độ chắc chắn về danh tính.

### 14.2. Quyền truy cập và dấu vết

- Chỉ cho bộ phận được phân quyền xem dữ liệu nhận dạng đầy đủ cần cho đối soát.
- Che dữ liệu giấy tờ trên màn hình tác nghiệp thông thường và trong báo cáo không cần chi tiết.
- Nhật ký ghi ai đã xem xét, kết luận, cấp mã, sửa liên kết và phê duyệt hợp nhất; không chép toàn bộ giấy tờ vào nhật ký lỗi.
- Không hiển thị toàn bộ danh sách người trùng tên cho người nộp hồ sơ tự lựa chọn.
- Lưu dữ liệu và minh chứng theo chính sách được cơ sở phê duyệt và yêu cầu áp dụng; bài học không đặt ra một thời hạn lưu chung cho mọi nơi.

Ngăn tạo hồ sơ trùng không được biến thành cơ chế cho một người dò tìm thông tin của người học khác.

## Checklist nghiệm thu

- [ ] Ghi rõ phạm vi mã theo người/quá trình học và các đơn vị dùng chung; kiểm chứng được một người học chương trình thứ hai nhận kết quả đúng chính sách.
- [ ] Xác định đủ sự kiện cho phép cấp mã, điều kiện chặn và kết quả của ca chưa đủ điều kiện, không phát hành mã chính thức sớm.
- [ ] Khóa nguồn gồm đúng phạm vi cơ sở/hệ thống/sự kiện; hai yêu cầu của hai cán bộ cho cùng sự kiện tra về cùng kết quả.
- [ ] Tách dữ liệu tìm ứng viên khỏi bằng chứng xác minh; thử ca cùng tên/ngày sinh nhưng khác người mà không tự hợp nhất.
- [ ] Có quy trình đã duyệt cho đổi giấy tờ, thiếu giấy tờ và người học nước ngoài; lưu bản gốc, loại giấy tờ và phạm vi cấp, không điền số giả.
- [ ] Ca quay lại, học chương trình thứ hai và tiếp nhận lại chọn đúng hồ sơ; giữ nguyên quá trình đã tốt nghiệp và gắn chương trình theo khóa cho quá trình mới.
- [ ] Kiểm tra gửi lại sau mất phản hồi và hai yêu cầu đồng thời tại điểm ghi: chỉ một kết quả; cùng khóa nhưng đổi nội dung phải báo xung đột.
- [ ] Mã lịch sử, mã cấp nhầm và mã ngừng vẫn truy nguyên được; không tái cấp mã đã phát hành hay dùng tra cứu mã thay xác thực tài khoản.
- [ ] Khi hợp nhất, bảo toàn lần đăng ký, lần thi, phúc khảo, chứng từ và quyết định công nhận tín chỉ; kiểm lại tiên quyết, trùng lịch, học lại, chỗ cuối và danh sách chờ theo chương trình/chính sách áp dụng.
- [ ] Trạng thái và tác vụ thử lại phân biệt được lỗi cấp mã với lỗi tài khoản, đồng bộ và thông báo; lỗi phân hệ không tạo thêm mã.
- [ ] Mỗi quyết định lưu cơ sở, phiên bản chính sách, chương trình theo khóa và dấu vết phê duyệt; dữ liệu nhận dạng chỉ hiện cho đúng người được phân quyền.

**Điểm cốt lõi:** mã duy nhất chỉ giải quyết trùng mã. Muốn ngăn hồ sơ trùng, phải đồng thời quản lý danh tính người học, nguồn nhập học, quá trình học và lịch sử cấp mã. Hệ thống tốt không chỉ từ chối tạo trùng mà còn giữ được hai quá trình học thực sự khác nhau của cùng một người.

## Tài liệu tham khảo

1. **Common Education Data Standards (CEDS), Bộ Giáo dục Hoa Kỳ** — [CEDS](https://ceds.ed.gov/).
   Tra cứu các khái niệm Person Identifier và hệ thống định danh để phân biệt cá nhân, loại mã và phạm vi định danh; không dùng chúng như chính sách cấp mã bắt buộc cho MH.
2. **1EdTech, OneRoster 1.2.1 CSV Binding** — [Đặc tả CSV chính thức](https://www.imsglobal.org/spec/oneroster/v1p2/bind/csv).
   Tra cứu trường `sourcedId`, dữ liệu users và các tham chiếu tổ chức/lớp khi đặc tả đồng bộ định danh giữa các phân hệ; chuẩn trao đổi này không thay thế quy trình xác minh hay quyết định hợp nhất của cơ sở.
3. **PESC, Admissions Application Approved Standard** — [Chuẩn hồ sơ tuyển sinh](https://pesc.org/admissions-application/).
   Tra cứu cấu trúc thông tin hồ sơ ứng tuyển khi xác định nguồn dữ liệu đầu vào nhập học và giữ ranh giới giữa một đơn ứng tuyển với một người học đã xác minh.

Các nguồn trên hỗ trợ chuẩn hóa dữ liệu và trao đổi hồ sơ giáo dục. Những quy tắc `MH-ID-2026.1`, `MH-DK-2026.1` và các chương trình dùng trong tình huống MH là giả định riêng, không được suy thành quy định chung hoặc áp dụng cho một trường thực tế nếu chưa có chính sách được duyệt.
