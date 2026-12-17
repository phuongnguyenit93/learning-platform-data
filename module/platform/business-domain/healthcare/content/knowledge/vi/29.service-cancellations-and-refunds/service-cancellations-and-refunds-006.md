# Hoàn về phương thức gốc và xử lý trường hợp cần đổi người nhận

> **Trọng tâm bài học:** Phân tích hồ sơ hoàn theo đúng dòng phân bổ khoản thu, nguồn lịch sử và phần giá trị còn lại của từng nguồn, thay vì suy từ tên người bệnh hoặc tổng chứng từ. **Nguyên tắc cốt lõi:** Giữ nguyên các tham chiếu lịch sử, tách phần giảm công nợ khỏi tiền đã thu và đưa đề nghị khác người nhận vào hàng đợi ngoại lệ; đủ dữ kiện giá trị không đồng nghĩa đã có kết quả hoàn.

> **Phạm vi:** Bài học phân tích nghiệp vụ hủy dịch vụ và hoàn tiền trong vận hành cơ sở y tế. Tất cả mã, số tiền, vai trò và quyết định bên dưới đều giả lập. Bài chỉ mô hình hóa quan hệ chứng từ, tham chiếu nguồn thu, tham chiếu người nhận đã có trong lịch sử được phép và hàng đợi ngoại lệ; không hướng dẫn thực hiện giao dịch, thêm đích thanh toán, xác minh danh tính hay xác lập quyền nhận tiền thực tế. Không có hướng dẫn chẩn đoán, điều trị hoặc tư vấn pháp lý, lâm sàng, tài chính.

## Mục tiêu học tập

- Phân biệt bên chịu phí, nguồn đã thu, người nộp và tham chiếu người nhận trong một ca giả lập.
- Lập bảng phân bổ số tiền cần hoàn về từng nguồn lịch sử, tách khỏi phần giảm công nợ chưa thu.
- Mô tả trạng thái ngoại lệ mà không tự sửa lịch sử thu tiền hoặc suy đoán quyền nhận tiền.
- Kiểm chứng rằng các lần hoàn đã ghi nhận và các khoản đang chờ không làm vượt số tiền của từng nguồn.
- Đề xuất dữ liệu truy vết và quyền xem tối thiểu cho hoạt động đối chiếu.

## 1. Vấn đề nghiệp vụ cần giải quyết

Một dịch vụ bị hủy sau khi đã thu tiền tạo ra ít nhất ba câu hỏi độc lập:

1. Dịch vụ và khoản phí nào thực sự được điều chỉnh?
2. Bên nào đã đóng góp bao nhiêu tiền cho khoản phí đó, phần nào còn là công nợ?
3. Phần hoàn được liên kết với tham chiếu nguồn thu và người nhận nào trong hồ sơ lịch sử đã được phép sử dụng?

Không thể trả lời câu thứ ba chỉ bằng cách nhìn tên người bệnh, người đang đến quầy hoặc tên trên một hồ sơ hiện tại. Người sử dụng dịch vụ, bên chịu phí, người đã thanh toán và người nhận theo hồ sơ được phép có thể là các vai trò khác nhau. Cũng không thể coi một yêu cầu đổi người nhận là một yêu cầu đổi thông tin liên hệ thông thường.

Trong **chính sách mô phỏng của bài này**, nguyên tắc mặc định là giữ quan hệ với phương thức và tham chiếu nguồn thu gốc đã lưu. Đây là một giả định thiết kế để học phân tích nghiệp vụ, không phải khẳng định mọi cơ sở, phương thức thanh toán hoặc khu vực đều có cùng quy định. Khi mặc định đó không áp dụng được hoặc xuất hiện đề nghị người nhận khác, hồ sơ đi vào hàng đợi ngoại lệ. Bài không mô tả cách đưa một đích thanh toán mới vào sử dụng.

## 2. Những đối tượng không được đồng nhất

### 2.1. Từ hồ sơ người bệnh đến khoản hoàn

| Đối tượng | Câu hỏi nó trả lời | Không được dùng thay cho |
|---|---|---|
| Hồ sơ người bệnh `HS-006` | Dữ liệu hành chính thuộc hồ sơ mô phỏng nào? | Chứng cứ về người được nhận hoàn |
| Lịch hẹn `LH-006` | Khoảng thời gian và nguồn lực đã được đặt là gì? | Lượt khám đã diễn ra hay khoản thu |
| Lượt khám `LK-006` | Hoạt động phục vụ được ghi nhận trong lần tiếp nhận nào? | Mọi lịch hẹn khác của cùng hồ sơ |
| Chỉ định dịch vụ `CD-006-B` | Dòng dịch vụ nào được yêu cầu và thuộc lượt nào? | Kết quả hoặc chứng từ thu |
| Kết quả `KQ-006` nếu có | Phiên bản kết quả và lịch sử phát hành nào tồn tại? | Bằng chứng rằng tiền đã được thu hay đã hoàn |
| Dòng phí `PHI-006-B` | Khoản phí nào, với phân bổ trách nhiệm nào, đang được điều chỉnh? | Tổng tiền của toàn bộ hồ sơ người bệnh |
| Dòng phân bổ khoản thu | Phần tiền nào của nguồn thu được gán cho dòng phí? | Toàn bộ giá trị chứng từ thu nhiều dịch vụ |
| Hồ sơ hoàn `HT-006` | Phạm vi, số tiền, trạng thái và tham chiếu đối chiếu là gì? | Quyết định hủy dịch vụ hoặc kết quả chuyển tiền thực tế |

Đặt trùng lịch có thể là lý do vận hành dẫn đến đề nghị hủy một dịch vụ. Nó không tự tạo ra một khoản hoàn và không cho phép lấy một chứng từ thu bất kỳ của cùng người bệnh để bù vào. Tương tự, gộp hồ sơ trùng phải giữ được liên kết chứng từ ban đầu; mã hồ sơ hợp nhất hiện tại không được làm mất người nộp, nguồn thu và phân bổ tại thời điểm lịch sử.

Nếu kết quả đã từng phát hành rồi được điều chỉnh, chuỗi phiên bản kết quả là một luồng dữ liệu riêng. Phiên bản mới không tự chứng minh dịch vụ đủ điều kiện hoàn. Trong bài, điều kiện điều chỉnh phí được coi là dữ kiện giả lập đã được ghi nhận ở một quyết định vận hành có mã tham chiếu; người học không đánh giá chuyên môn y tế.

### 2.2. Bốn vai trò dễ bị nhầm

- **Người bệnh:** chủ thể nhận dịch vụ trong tình huống học tập.
- **Bên chịu phí:** bên được phân bổ trách nhiệm phí theo dữ kiện giả lập, ví dụ phần người bệnh và phần đơn vị bảo trợ mô phỏng.
- **Bên đã thanh toán:** nguồn thực tế đã đóng góp tiền trong lịch sử giả lập. Phần được phân bổ trách nhiệm chưa chắc đã được thanh toán đủ.
- **Người nhận theo tham chiếu lịch sử được phép:** đối tượng được một bản ghi lịch sử giả lập xác định cho phạm vi cụ thể. Sự hiện diện của bản ghi này không phải hướng dẫn hoặc kết luận về quyền thực tế.

Ví dụ: một khoản phí có phần đơn vị bảo trợ chịu 600.000 đồng nhưng mới ghi nhận thu 400.000 đồng. Khi toàn bộ dòng phí được điều chỉnh về không, phần liên quan gồm **400.000 đồng tiền đã thu cần xử lý trong hồ sơ hoàn** và **200.000 đồng công nợ cần điều chỉnh**. Không được mô hình hóa cả 600.000 đồng thành tiền hoàn.

## 3. Hiểu đúng “phương thức gốc”

Một nhãn như “điện tử” hoặc “tại quầy” không đủ để xác định nguồn của một khoản hoàn. Hai lần thu cùng một phương thức vẫn là hai sự kiện khác nhau, có thể do hai bên khác nhau đóng góp và phân bổ vào các dòng phí khác nhau.

Trong mô hình của bài, quan hệ với nguồn gốc gồm:

| Thành phần | Ý nghĩa trong hồ sơ giả lập |
|---|---|
| Tham chiếu chứng từ thu | Nhận diện chứng từ đã có, không thay thế bằng chứng từ mới |
| Tham chiếu dòng phân bổ | Xác định tiền của chứng từ được gán cho dịch vụ nào |
| Mã nhóm phương thức gốc | Dùng để phân nhóm báo cáo; không phải thông tin giao dịch |
| Tham chiếu nguồn thu lịch sử | Mã mờ, chỉ để đối chiếu với dữ liệu giả lập đã có |
| Tham chiếu người nhận lịch sử được phép | Mã mờ trong bản chụp dữ liệu lịch sử được cung cấp |
| Phiên bản căn cứ | Giúp nhận biết hồ sơ hoàn được lập dựa trên dữ kiện nào |

“Giữ phương thức gốc” không có nghĩa là xóa khoản thu cũ hoặc sửa người nộp trong quá khứ. Hệ thống nghiệp vụ cần một chuỗi liên kết mới từ điều chỉnh phí đến hồ sơ hoàn và kết quả đối chiếu, còn chứng từ lịch sử vẫn được giữ nguyên.

Các mã `NGUON-GT-P`, `NGUON-GT-BH`, `NN-GT-01` trong bài là nhãn dữ liệu tự đặt cho bài tập, không phải số tài khoản, thông tin thẻ, thông tin định danh hay đích có thể sử dụng để giao dịch. Không có trường nhập tài khoản, đường dẫn thanh toán hoặc thao tác gửi tiền trong mô hình học tập này.

### 3.1. Nguyên tắc liên kết ở mức nghiệp vụ

1. Một dòng hoàn phải truy được đến dòng phân bổ khoản thu gốc, không chỉ đến người bệnh.
2. Số tiền cần xem xét theo nguồn không vượt phần đã thu của nguồn sau khi trừ những khoản đã hoàn và đang được giữ chỗ.
3. Đề nghị người nhận khác là một đối tượng ngoại lệ riêng, không sửa trực tiếp tham chiếu gốc.
4. Một quyết định ngoại lệ trong lịch sử phải được tham chiếu đúng phạm vi giả lập của nó; không áp dụng rộng sang dịch vụ, nguồn hoặc số tiền khác.
5. Hệ thống phân biệt dữ liệu “đủ tham chiếu để đối chiếu” với dữ liệu “đã có kết quả hoàn được xác nhận”.

Các nguyên tắc trên là yêu cầu đề xuất cho mô hình đào tạo, không được gán thành quy định bắt buộc của HL7 FHIR hay kết luận về quyền lợi bảo hiểm ngoài bài.

## 4. Tách ba lớp điều chỉnh

### 4.1. Lớp dịch vụ và phí

Quyết định hủy xác định phạm vi: toàn bộ dịch vụ, một phần số lượng, hay một dòng phí cụ thể. Một lượt khám còn dịch vụ hợp lệ không bị đóng toàn bộ chỉ vì một chỉ định bị hủy.

Trong bài, mã quyết định `QD-HUY-006` đã xác định `CD-006-B` bị hủy toàn bộ và `PHI-006-B` được điều chỉnh 900.000 đồng. Đây là dữ kiện đầu vào đã có, không phải yêu cầu người học quyết định việc hủy về mặt chuyên môn.

### 4.2. Lớp phân bổ trách nhiệm phí

Sau điều chỉnh, cần biểu diễn phần giảm theo từng bên chịu phí. Phần giảm có thể ảnh hưởng:

- Khoản đã thu: là cơ sở xác định trần tiền hoàn cho nguồn tương ứng.
- Khoản chưa thu: giảm số phải thu, không tạo một khoản tiền hoàn.
- Khoản đang tranh lệch trong dữ liệu giả lập: được giữ trong hàng đợi đối chiếu, không tự cộng sang nguồn khác.

### 4.3. Lớp hồ sơ hoàn và kết quả đối chiếu

Một đề nghị hoàn có thể đủ căn cứ về giá trị nhưng chưa đủ tham chiếu lịch sử của người nhận. Ngược lại, có đủ tham chiếu nguồn và người nhận nhưng dòng phí chưa có quyết định điều chỉnh thì chưa đủ dữ kiện để lập phần giá trị cần hoàn.

Trong cả hai tình huống, trạng thái phải thể hiện đúng chỗ thiếu. Không dùng một trạng thái chung “thất bại” để che đi sự khác nhau giữa thiếu căn cứ phí, lệch nguồn thu và chưa có kết quả đối chiếu.

Sự tách biệt này tương thích về mặt tư duy với việc FHIR R4 phân biệt thông tin phân bổ trách nhiệm của `Account` và thông tin đối chiếu các khoản thanh toán. Tuy nhiên, `Account` không phải một sổ hoàn tiền hoàn chỉnh; các phép tính dưới đây là mô hình nội bộ của bài. Xem [HL7 FHIR R4 — Account](https://hl7.org/fhir/R4/account.html).

## 5. Mô hình trạng thái và hàng đợi ngoại lệ

### 5.1. Trạng thái dùng trong bài

| Trạng thái | Ý nghĩa | Chưa được suy ra |
|---|---|---|
| `TIEP_NHAN` | Đã có yêu cầu nghiệp vụ và mã dịch vụ liên quan | Dịch vụ chắc chắn được hủy |
| `CHO_DU_KIEN_GIA_TRI` | Chưa đủ liên kết quyết định điều chỉnh hoặc phân bổ phí | Có thể lấy tổng chứng từ để hoàn |
| `DU_DU_KIEN_GIA_TRI` | Đã xác định giá trị theo nguồn trong dữ liệu giả lập | Đã hoàn tiền |
| `CHO_XU_LY_NGOAI_LE` | Có lệch tham chiếu hoặc đề nghị người nhận khác chưa được giải quyết trong bộ dữ liệu | Có thể tự thay người nhận |
| `DU_THAM_CHIEU_DOI_CHIEU` | Phạm vi và các tham chiếu lịch sử được cung cấp đã nhất quán | Đã có kết quả hoàn thành |
| `CHO_KET_QUA` | Hồ sơ còn chờ kết quả từ nguồn dữ liệu kết quả giả lập | Không có tiền đang chờ; có thể tạo khoản lặp |
| `DA_DOI_CHIEU` | Đã có kết quả hoàn giả lập và đã khớp về nguồn, số tiền, hồ sơ | Toàn bộ lượt khám đã kết thúc |
| `DONG_KHONG_PHAT_SINH_HOAN` | Hồ sơ được đóng với lý do xác định, không ghi nhận tiền hoàn | Chứng từ thu cũ đã bị xóa |

Đây là trạng thái tùy biến của ứng dụng học tập, không phải bộ mã trạng thái FHIR. Sơ đồ sau chỉ mô tả tiến trình xử lý hồ sơ dữ liệu, không mô tả thao tác giao dịch.

```mermaid
flowchart TD
    A[Tiếp nhận hồ sơ giả lập] --> B{Đủ dữ kiện điều chỉnh phí?}
    B -- Chưa --> C[Chờ dữ kiện giá trị]
    B -- Đủ --> D[Phân bổ theo từng nguồn lịch sử]
    D --> E{Tham chiếu nhất quán?}
    E -- Không hoặc có đề nghị đổi người nhận --> F[Hàng đợi ngoại lệ]
    F --> G{Đã có kết luận giả lập trong dữ liệu?}
    G -- Chưa --> F
    G -- Đóng không phát sinh hoàn --> H[Đóng và giữ lý do]
    G -- Có căn cứ lịch sử phù hợp --> I[Đủ tham chiếu đối chiếu]
    E -- Có --> I
    I --> J[Chờ bản ghi kết quả giả lập]
    J --> K{Kết quả khớp hồ sơ?}
    K -- Chưa rõ hoặc sai lệch --> F
    K -- Khớp --> L[Đã đối chiếu]
```

Một hồ sơ ở hàng đợi ngoại lệ không tự động giữ chỗ toàn bộ số tiền. Nếu quy tắc mô phỏng xác định nó đang chiếm một phần trần hoàn, phần giữ chỗ phải có mã, giá trị và trạng thái riêng. Khi trùng yêu cầu, một mục ngoại lệ có thể chỉ trỏ về hồ sơ đang chờ đã tồn tại, thay vì tạo thêm giữ chỗ lần thứ hai.

### 5.2. Nội dung một mục ngoại lệ

Hàng đợi phục vụ việc nhìn rõ điều chưa được giải quyết, không phải nơi nhập người nhận mới:

- Mã mục ngoại lệ và mã hồ sơ hoàn liên quan.
- Mã dòng phí, dòng phân bổ khoản thu và phiên bản căn cứ.
- Nhóm lý do: thiếu tham chiếu, sai lệch dữ liệu, yêu cầu khác với lịch sử, kết quả chưa xác định, trùng yêu cầu.
- Số tiền liên quan, số tiền đã giữ chỗ và mã giữ chỗ nếu có.
- Mã vai trò phụ trách trong bài, trạng thái, mốc tiếp nhận, mốc cần xem lại theo giả định vận hành của bài.
- Tham chiếu kết luận lịch sử giả lập nếu đã được bộ đề cung cấp.
- Quan hệ với mục ngoại lệ trước đó để không tách một vấn đề thành nhiều khoản độc lập.

Không ghi dữ liệu định danh thật, giấy tờ, thông tin tài khoản, chẩn đoán hoặc bản sao toàn bộ hồ sơ người bệnh vào hàng đợi học tập.

## 6. Trường hợp cần đổi người nhận: phân tích mà không tự thay đích

### 6.1. Phân loại đúng đề nghị

| Dữ kiện quan sát trong bài | Cách biểu diễn nghiệp vụ | Điều không được kết luận |
|---|---|---|
| Người yêu cầu khác người có tham chiếu lịch sử | Tạo lý do ngoại lệ `KHAC_THAM_CHIEU_NGUOI_NHAN` | Người đến yêu cầu mặc nhiên có quyền nhận |
| Nhãn nguồn gốc được báo không còn sử dụng được | Ghi nhận trở ngại cần kết luận trong dữ liệu ngoại lệ | Chuyển sang một nguồn bất kỳ khác |
| Hai hồ sơ người bệnh được hợp nhất | Giữ mã lịch sử và quan hệ hợp nhất có lưu vết | Người nhận lịch sử tự thay đổi theo hồ sơ đích |
| Có một quyết định giả lập cũ nhưng khác phạm vi | Ghi nhận căn cứ không khớp | Có thể dùng quyết định đó cho mọi lần hoàn |
| Đã có tham chiếu kết luận lịch sử phù hợp do bộ đề cung cấp | Gắn quan hệ truy vết trong hồ sơ đối chiếu | Đã thực hiện hoàn hoặc quyết định đó có hiệu lực thực tế |

Không suy ra quyền nhận tiền từ quan hệ gia đình, thông tin liên hệ, người đặt lịch, người ký nhận kết quả hoặc người đang dùng hồ sơ. Bài chỉ xác định chỗ cần một kết luận có thẩm quyền trong quy trình thực tế, không cung cấp thủ tục xác minh hoặc cách tạo kết luận đó.

### 6.2. Hai nhánh dữ liệu giả lập độc lập

**Nhánh A — chưa có căn cứ lịch sử phù hợp:**

Bộ dữ liệu có người nhận lịch sử `NN-GT-01`. Một đề nghị ghi nhãn `NN-DE-NGHI-X` nhưng không có tham chiếu kết luận tương ứng. Hồ sơ nhận lý do ngoại lệ và ở trạng thái `CHO_XU_LY_NGOAI_LE`. `NN-DE-NGHI-X` chỉ là nhãn của đề nghị, không trở thành người nhận được phép trong mô hình. Không có thêm đích hoặc kết quả hoàn nào được tạo ra.

**Nhánh B — bộ đề đã cung cấp một kết luận lịch sử:**

Một ca khác được cung cấp sẵn bản ghi `KL-LS-006-B/v1`, liên kết duy nhất đến dòng phí `PHI-GT-B`, nguồn `NGUON-GT-B`, giới hạn 250.000 đồng và tham chiếu người nhận `NN-LS-B`. Đây là lịch sử giả lập đã được quyết định trước khi bài tập bắt đầu. Người học chỉ ghi nhận sự phù hợp hoặc không phù hợp của các liên kết; không tạo quyền mới, không thêm đích và không hướng dẫn làm thay đổi người nhận.

Nếu hồ sơ trong nhánh B lại có dòng phí khác hoặc giá trị 300.000 đồng, không được dùng kết luận giới hạn 250.000 đồng để coi toàn bộ hồ sơ là đủ tham chiếu. Hồ sơ vẫn cần được phân loại ngoại lệ. Một tài liệu lịch sử có thật trong bộ đề không đồng nghĩa nó áp dụng cho mọi đối tượng.

Hai nhánh này độc lập với ca số liệu ở mục 8; không cộng 250.000 đồng của nhánh B vào tổng của ca đó.

### 6.3. Quyết định và kết quả là hai loại bằng chứng khác nhau

Tham chiếu kết luận lịch sử chỉ giải thích vì sao hồ sơ có một cấu hình dữ liệu nhất định. Kết quả hoàn giả lập là bằng chứng về một sự kiện đã được ghi nhận. Một hệ thống không được đổi trạng thái thành `DA_DOI_CHIEU` chỉ vì đã có mã kết luận.

Tương tự, một thông báo chung “đang xử lý” hoặc việc không thấy phản hồi không chứng minh kết quả không xảy ra. Trong bài, trạng thái chưa xác định tiếp tục chiếm phần giữ chỗ tương ứng cho đến khi dữ liệu kết quả giả lập phân định được; không tạo thêm hồ sơ hoàn trùng để giải quyết việc chờ.

## 7. Mô hình dữ liệu tối thiểu và quy tắc bảo toàn

### 7.1. Các nhóm dữ liệu

| Nhóm | Trường mô tả ở mức nghiệp vụ | Lưu ý |
|---|---|---|
| Phạm vi dịch vụ | Mã hồ sơ, lịch hẹn, lượt khám, chỉ định, dòng phí | Chỉ chứa mã giả lập cần thiết |
| Căn cứ điều chỉnh | Mã quyết định, phiên bản, giá trị giảm, phân bổ từng bên | Không thay cho kết luận chuyên môn y tế |
| Nguồn đã thu | Mã chứng từ, mã dòng phân bổ, số đã thu cho dòng phí, nguồn lịch sử | Không có thông tin thực hiện giao dịch |
| Lịch sử hoàn | Mã hồ sơ hoàn, giá trị đã đối chiếu, nguồn, mã kết quả | Một kết quả không được tính hai lần |
| Giữ chỗ | Mã giữ chỗ, giá trị đang chờ, hồ sơ sở hữu | Không đồng nhất với tiền đã hoàn |
| Tham chiếu người nhận | Mã lịch sử được cung cấp, phiên bản căn cứ, phạm vi áp dụng | Không tự lấy từ hồ sơ hiện tại |
| Ngoại lệ | Mã lý do, trạng thái, vai trò phụ trách, quan hệ với hồ sơ trước | Không chứa trường thêm đích thanh toán |
| Truy vết | Mã sự kiện, vai trò, thời điểm giả lập, bản ghi trước/sau theo phiên bản | Không xóa dấu vết cũ khi sửa dữ liệu |

Ví dụ bản mô tả dùng để thảo luận yêu cầu, không phải cấu trúc gửi đến một dịch vụ thanh toán hoặc tài nguyên FHIR:

```text
HoSoDoiChieuGiaLap: HT-006-P-NEW
DongPhi: PHI-006-B
DongPhanBoThu: PB-006-P-B
NguonLichSu: NGUON-GT-P
NguoiNhanLichSu: NN-GT-P
CanCuDieuChinh: QD-HUY-006/v1
SoTienHoSo: 200000 VND
TrangThai: DU_THAM_CHIEU_DOI_CHIEU
QuanHeHoSoTruoc: HT-006-P-OLD, HT-006-P-WAIT
ChiLaDuLieuHocTap: CO
```

Bản ghi không đủ để thực hiện một khoản hoàn thực tế và không được dùng cho mục đích đó.

### 7.2. Bảo toàn theo từng nguồn, không chỉ theo tổng

Với một nguồn `s` được phân bổ cho dòng phí bị hủy, ký hiệu:

- `C_s`: số tiền đã thu và được phân bổ cho đúng dòng phí.
- `A_s`: tổng giá trị hoàn có thể xem xét cho nguồn, được xác định từ căn cứ điều chỉnh và phân bổ giả lập; trong ca hủy toàn bộ bên dưới, `A_s = C_s`.
- `D_s`: tổng tiền hoàn đã có kết quả đối chiếu cho nguồn và dòng phí đó.
- `H_s`: tổng giá trị giữ chỗ còn hiệu lực cho các hồ sơ đang chờ, không bao gồm đề nghị mới đang xét.
- `N_s`: giá trị đề nghị mới của nguồn trong bài tập.

Ràng buộc dữ liệu của bài:

```text
0 ≤ A_s ≤ C_s
D_s ≥ 0; H_s ≥ 0; N_s ≥ 0
D_s + H_s + N_s ≤ A_s
Phần còn có thể lập hồ sơ mới = A_s - D_s - H_s
```

Nếu phép trừ cho kết quả âm, đó là sai lệch cần điều tra trong dữ liệu mô phỏng. Không thay kết quả âm bằng không rồi coi dữ liệu hợp lệ. Chỉ kiểm tra tổng mọi nguồn là chưa đủ: tổng có thể không vượt nhưng một nguồn đã bị ghi nhận quá phần của nó.

Khi một khoản giữ chỗ chuyển thành kết quả đã đối chiếu, cùng một giá trị phải rời `H_s` và xuất hiện trong `D_s`. Nếu vừa tăng `D_s` vừa giữ nguyên `H_s`, báo cáo sẽ tính đôi. Nếu giảm `H_s` trước khi có dữ kiện kết quả rõ ràng, mô hình có thể mở lại trần cho một đề nghị trùng.

Các phép tính bảo toàn này là yêu cầu phân tích của tình huống, không phải tư vấn về cách hạch toán thực tế. Trường hợp hủy một phần, phí riêng hoặc chính sách phân bổ khác phải được cung cấp thành dữ kiện riêng; không suy đoán từ ví dụ hủy toàn bộ.

## 8. Sản phẩm mẫu: hủy một dịch vụ sau khi đã thu từ hai bên

### 8.1. Dữ kiện độc lập, dùng đơn vị VND

Lượt khám giả lập `LK-006` thuộc hồ sơ `HS-006` có hai dòng dịch vụ. `CD-006-B` bị hủy theo `QD-HUY-006/v1`; dòng A được giữ nguyên. Hai dòng không có phụ phí hoặc chiết khấu trong bài.

| Dòng | Phí ban đầu | Phần người bệnh chịu | Phần bảo trợ mô phỏng chịu | Đã thu người bệnh | Đã thu bảo trợ | Còn phải thu |
|---|---:|---:|---:|---:|---:|---:|
| A — giữ nguyên | 1.200.000 | 500.000 | 700.000 | 500.000 | 700.000 | 0 |
| B — hủy toàn bộ | 900.000 | 300.000 | 600.000 | 300.000 | 400.000 | 200.000 |
| Tổng trước điều chỉnh | 2.100.000 | 800.000 | 1.300.000 | 800.000 | 1.100.000 | 200.000 |

Từ “bảo trợ” chỉ là tên vai trò trả phí giả lập, không mô tả quyền lợi của một hợp đồng bảo hiểm thật. Bên này có thể được ký hiệu `BH-GT` trong mã dữ liệu, nhưng mọi giá trị phân bổ đều đã được đề cho trước.

Các tham chiếu đã có trong lịch sử:

| Phần thu cho dòng B | Mã dòng phân bổ | Nguồn lịch sử | Tham chiếu người nhận lịch sử | Giá trị |
|---|---|---|---|---:|
| Người bệnh | `PB-006-P-B` | `NGUON-GT-P` | `NN-GT-P` | 300.000 |
| Bảo trợ mô phỏng | `PB-006-BH-B` | `NGUON-GT-BH` | `NN-GT-BH` | 400.000 |

Tại thời điểm chụp dữ liệu của ca, phần người bệnh đã có:

- Hồ sơ `HT-006-P-OLD`: 60.000 đồng, đã có kết quả đối chiếu.
- Hồ sơ `HT-006-P-WAIT`: 40.000 đồng, đang chờ kết quả, có giữ chỗ còn hiệu lực.
- Một đề nghị mới cho phần còn lại, chưa có giữ chỗ và chưa có kết quả.

Phần bảo trợ chưa có hồ sơ hoàn hay giữ chỗ nào. Tất cả khoản trên chỉ liên quan dòng B; không được lấy phần tiền của dòng A để mở rộng hạn mức của dòng B.

### 8.2. Xác định tác động điều chỉnh

Dòng B giảm tổng cộng 900.000 đồng, gồm:

| Loại tác động | Người bệnh | Bảo trợ mô phỏng | Tổng |
|---|---:|---:|---:|
| Giá trị tương ứng tiền đã thu, thuộc phạm vi hoàn | 300.000 | 400.000 | 700.000 |
| Giá trị phải thu chưa thu được điều chỉnh giảm | 0 | 200.000 | 200.000 |
| Tổng giá trị phí giảm | 300.000 | 600.000 | 900.000 |

Kiểm tra: `700.000 + 200.000 = 900.000`. Phần 200.000 đồng chưa thu không đi vào một hồ sơ hoàn cho người bệnh hoặc bảo trợ. Giá trị hoàn theo nguồn không được tăng vì bên bảo trợ ban đầu được phân bổ 600.000 đồng.

### 8.3. Tính phần hồ sơ mới không chồng lấn

| Nguồn của dòng B | `A_s` | `D_s` | `H_s` | Phần còn có thể lập hồ sơ mới |
|---|---:|---:|---:|---:|
| `NGUON-GT-P` | 300.000 | 60.000 | 40.000 | 200.000 |
| `NGUON-GT-BH` | 400.000 | 0 | 0 | 400.000 |
| Tổng | 700.000 | 60.000 | 40.000 | 600.000 |

Phần mới 600.000 đồng là hai phần theo nguồn, không phải một khoản có thể tùy chọn người nhận. Tại ảnh chụp này:

```text
Tiền đã có kết quả hoàn: 60000
Tiền đang giữ chỗ: 40000
Tiền còn có thể lập hồ sơ mới: 600000
Tổng phạm vi hoàn: 700000
```

Một yêu cầu “hoàn lại đủ 300.000 cho phần người bệnh” không thể được coi là một đề nghị mới 300.000 đồng, vì đã có 60.000 đồng kết quả và 40.000 đồng giữ chỗ. Bộ dữ liệu không cho phép tạo thêm 300.000 đồng rồi dựa vào người xử lý sau để nhớ trừ đi.

### 8.4. Phát sinh đề nghị người nhận khác

Đề nghị mới cho phần người bệnh ghi nhãn người nhận `NN-DE-NGHI-X`. Bộ dữ liệu chỉ cung cấp tham chiếu lịch sử `NN-GT-P`, không có kết luận lịch sử áp dụng cho nhãn khác. Kết quả mong đợi của phân tích:

1. Phần giá trị mới 200.000 đồng vẫn được tính đúng trong bảng đối chiếu.
2. Đề nghị được liên kết với mục ngoại lệ `NL-006-P`, lý do `KHAC_THAM_CHIEU_NGUOI_NHAN`.
3. Hồ sơ không được coi là đủ tham chiếu và không tạo kết quả hoàn.
4. Tham chiếu nguồn thu gốc và người nhận lịch sử không bị sửa.
5. Phần bảo trợ 400.000 đồng được xem xét độc lập; không biến thành khoản hoàn cho `NN-DE-NGHI-X`.

Trong nhánh này, `NL-006-P` chỉ ghi nhận vấn đề, chưa có giữ chỗ mới. Vì vậy `H_s` vẫn là 40.000 đồng, không phải 240.000 đồng. Một triển khai mô phỏng chọn giữ chỗ cho hồ sơ ngoại lệ phải nêu rõ quy tắc khác đó và kiểm tra không tính hai lần; bài này không dùng giả định ấy.

### 8.5. Kết thúc bằng dữ liệu kết quả được cung cấp sẵn

Để kiểm chứng tổng cuối cùng, xét **nhánh thay thế**: đề nghị khác người nhận đã được ghi kết luận giả lập là đóng không phát sinh hoàn; một hồ sơ mới riêng, vẫn dùng tham chiếu lịch sử `NN-GT-P`, được đưa vào bộ dữ liệu. Không sửa nhãn người nhận của hồ sơ ngoại lệ đã đóng. Các kết quả giả lập sau đó được cung cấp đầy đủ:

- Hồ sơ chờ 40.000 đồng có kết quả đối chiếu: chuyển 40.000 từ giữ chỗ sang đã đối chiếu.
- Hồ sơ mới 200.000 đồng thuộc `NGUON-GT-P` có kết quả khớp.
- Hồ sơ mới 400.000 đồng thuộc `NGUON-GT-BH` có kết quả khớp.
- Không phát sinh kết quả nào cho `NN-DE-NGHI-X`.

Đây là bộ dữ kiện phục vụ tính toán, không phải các thao tác người học phải thực hiện bên ngoài bài.

Tổng đã đối chiếu của dòng B khi kết thúc:

```text
Người bệnh: 60000 + 40000 + 200000 = 300000
Bảo trợ mô phỏng: 400000
Tổng hoàn có kết quả đối chiếu: 700000
Giữ chỗ còn hiệu lực: 0
Công nợ dòng B sau điều chỉnh: 0
Phí dòng B sau điều chỉnh: 0
```

Đối chiếu toàn lượt ở mốc cuối:

```text
Tổng thu ban đầu: 800000 + 1100000 = 1900000
Tổng hoàn đã đối chiếu: 700000
Thu ròng còn lại: 1900000 - 700000 = 1200000
Phí còn lại của dòng A: 1200000
Công nợ còn lại: 0
```

Tại mốc ảnh chụp trước đó chỉ có 60.000 đồng hoàn được đối chiếu, thu ròng là 1.840.000 đồng; không được báo 1.200.000 đồng ngay từ lúc hồ sơ mới đang chờ. Giá trị cuối không được đem gán ngược cho các trạng thái trung gian.

### 8.6. Tiêu chí chấp nhận của ca

- Phân biệt được 700.000 đồng phạm vi hoàn và 200.000 đồng giảm phải thu.
- Đề nghị mới phần người bệnh không vượt 200.000 đồng ở ảnh chụp ban đầu.
- Không có kết quả hoàn cho nhãn đề nghị người nhận khác khi chưa có căn cứ lịch sử phù hợp trong bộ đề.
- Một kết quả đến lặp không làm tăng tổng đã đối chiếu lần thứ hai.
- Sự chuyển của 40.000 đồng từ giữ chỗ sang kết quả không làm mất hoặc nhân đôi giá trị.
- Dòng A vẫn có phí 1.200.000 đồng và không bị hủy theo dòng B.
- Các bảng chi tiết cộng được về số liệu toàn lượt ở đúng cùng một thời điểm.

### 8.7. Vì sao chọn các điểm thiết kế này?

1. **Dùng dòng phân bổ làm đơn vị đối chiếu:** Chứng từ người bệnh có cả dòng A và B. Giới hạn vào `PB-006-P-B` giữ nguyên 500.000 đồng của A, nên hủy B không kéo theo khoản thu của dịch vụ còn hiệu lực.
2. **Tách giá trị, tham chiếu và kết quả:** Bảng tính vẫn xác định được 200.000 đồng còn lại của nguồn người bệnh khi đề nghị khác người nhận bị giữ ở ngoại lệ. Nhờ đó vấn đề tham chiếu không làm mất dấu giá trị, cũng không biến một đề nghị thành kết quả đã hoàn.
3. **Quản lý giữ chỗ riêng và chuyển trạng thái bảo toàn:** 40.000 đồng đang chờ chỉ thuộc `H_s` cho đến khi có dữ liệu kết quả khớp. Khi chuyển sang `D_s`, tổng `D_s + H_s` không đổi, tránh vừa mở lại trần quá sớm vừa đếm đôi khoản đang chờ.
4. **Giữ nguyên lịch sử ở nhánh thay thế:** Hồ sơ ngoại lệ đóng không bị sửa người nhận. Bộ dữ liệu kết thúc cung cấp hồ sơ và kết quả riêng liên kết tham chiếu lịch sử cũ, nhờ vậy vẫn giải thích được đề nghị nào bị đóng, kết quả nào được đối chiếu và vì sao tổng cuối là 700.000 đồng.

Các bảng 8.2–8.3, bản tổng kết 8.5 và tiêu chí 8.6 tạo thành bộ sản phẩm đầu ra của ca. Người học chỉ đối chiếu các dữ kiện giả lập có sẵn, không thực hiện các giao dịch được biểu diễn bởi chúng.

## 9. Quyền xem và phân tách trách nhiệm trong mô hình học tập

Phân quyền cần phản ánh nhiệm vụ, không chỉ chức danh. Các vai trò dưới đây là giả định thiết kế; bài không cấp quyền thực tế cho bất kỳ người nào.

| Vai trò giả lập | Dữ liệu cần xem | Giới hạn cần nêu trong yêu cầu |
|---|---|---|
| Tiếp nhận yêu cầu | Mã lượt, mã dịch vụ, trạng thái hồ sơ, nhãn lý do | Không xem chi tiết nguồn không liên quan; không sửa lịch sử |
| Đối chiếu khoản thu | Dòng phí, dòng phân bổ, số đã thu, đã hoàn, giữ chỗ, mã nguồn mờ | Không cần nội dung kết quả y tế |
| Thụ lý ngoại lệ | Phạm vi ngoại lệ, các mã căn cứ lịch sử được phép xem, lịch sử trạng thái | Không có chức năng nhập thêm đích trong bài |
| Rà soát độc lập | Bảng đối chiếu và quan hệ chứng từ cần kiểm tra | Không tự sửa dữ kiện gốc để làm bảng khớp |
| Kiểm tra truy vết | Dấu vết thay đổi và tham chiếu phiên bản thuộc phạm vi được giao | Không được coi quyền xem nhật ký là quyền xử lý hoàn |
| Người theo dõi tiến độ | Trạng thái và thông báo tối thiểu của hồ sơ được phép theo dõi | Không suy ra được tiền, dữ liệu hoặc danh tính của bên khác |

Một màn hình cần đối chiếu số tiền không mặc nhiên cần hiển thị toàn bộ hồ sơ bệnh án. Một bản xuất hàng đợi ngoại lệ cũng không nên chứa nội dung kết quả dịch vụ chỉ vì các kết quả đó thuộc cùng lượt khám. Khi sửa kết quả nghiệp vụ, phải có bản ghi mới giải thích thay đổi, thay vì sửa mất dấu vết trước đó.

Ở góc độ tham khảo tiêu chuẩn, `AuditEvent` ghi nhận sự kiện phục vụ nhật ký, còn `Provenance` mô tả nguồn gốc và hoạt động tạo hoặc sửa phiên bản dữ liệu. Bài vận dụng sự phân biệt này để tách nhật ký truy cập khỏi lịch sử hình thành hồ sơ hoàn; không coi hai loại bản ghi là thay thế cho chứng từ đối chiếu. Xem [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html) và [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html).

## 10. Những nhánh ngoại lệ cần có trong đặc tả

### 10.1. Chứng từ có nhiều dòng dịch vụ

Một chứng từ 800.000 đồng phần người bệnh trong ca gồm 500.000 đồng cho dòng A và 300.000 đồng cho dòng B. Hủy B không mở phạm vi hoàn 800.000 đồng. Yêu cầu phải bắt đầu từ dòng phân bổ, không chỉ mã chứng từ.

### 10.2. Hồ sơ trùng được hợp nhất sau khi thu

Hai mã hồ sơ `HS-CU-01`, `HS-CU-02` đã được một quyết định hợp nhất giả lập quy về `HS-CHUAN`. Hồ sơ hoàn phải giữ quan hệ với mã lịch sử trên chứng từ và quan hệ hợp nhất có lưu vết. Không sửa tên hoặc mã người nộp quá khứ cho giống hồ sơ chuẩn. Có mâu thuẫn thì đưa vào ngoại lệ dữ liệu, không tự suy ra người nhận theo hồ sơ đích.

### 10.3. Kết quả chờ chưa xác định

Nếu một hồ sơ có giữ chỗ mà nguồn kết quả mô phỏng chưa xác định, trạng thái vẫn chưa xác định. Không coi hết một khoảng chờ tùy ý là bằng chứng hoàn chưa xảy ra. Hàng đợi cần có mốc rà soát và người phụ trách giả lập, nhưng không tự tạo đề nghị hoàn lặp.

### 10.4. Bản ghi kết quả đến hai lần

Hai lần xuất hiện cùng mã kết quả và cùng hồ sơ là hai lần nhận dữ liệu, không phải hai khoản hoàn. Nếu cùng mã nhưng khác số tiền, đó là lệch dữ liệu cần lưu cả dấu vết và chuyển đối chiếu; không chọn tùy tiện một bản để đóng hồ sơ.

### 10.5. Một bên chịu phí thay đổi phân bổ sau ảnh chụp

Bản phân bổ mới là phiên bản mới, không sửa âm thầm ảnh chụp cũ. Hồ sơ đang chờ có căn cứ cũ cần được nhận diện là cần xem lại. Bài không suy ra cách chuyển phần tiền giữa các bên khi chưa được cung cấp dữ kiện phân bổ mới.

### 10.6. Đề nghị hủy hoàn hoặc rút yêu cầu đổi người nhận

Rút đề nghị không xóa lịch sử. Nếu chưa có kết quả và dữ liệu giả lập xác định hồ sơ được đóng, ghi một chuyển trạng thái có lý do. Nếu đã có kết quả, không đổi nhãn thành “chưa từng hoàn”. Việc có cần một nghiệp vụ khác không nằm trong phạm vi ca này.

### 10.7. Kết quả dịch vụ được điều chỉnh

Phiên bản kết quả mới phải giữ được quan hệ với phiên bản trước. Thông tin này có thể liên quan đến hồ sơ phản ánh nghiệp vụ, nhưng không thay thế căn cứ điều chỉnh phí. Người đối chiếu hoàn chỉ cần mã tham chiếu phù hợp, không cần truy cập nội dung chuyên môn để tự đánh giá điều trị hay chẩn đoán.

## Lỗi thường gặp và cách sửa

| Sai sót | Hệ quả trong mô hình | Cách diễn đạt yêu cầu tốt hơn |
|---|---|---|
| “Hoàn cho người bệnh” dùng cho mọi trường hợp | Mất phần nguồn đóng góp của bên khác | “Phân bổ hồ sơ hoàn theo dòng thu và tham chiếu lịch sử của từng nguồn” |
| Chỉ lưu nhãn phương thức | Không phân biệt hai lần thu cùng nhãn | Lưu quan hệ chứng từ, dòng phân bổ và nguồn lịch sử |
| Chỉ kiểm tra số đã hoàn | Bỏ qua hồ sơ đang chờ, gây chồng lấn | Tách đã đối chiếu, giữ chỗ và phần mới |
| Tự thay người nhận khi hồ sơ hợp nhất | Làm sai lịch sử và phạm vi căn cứ | Giữ liên kết cũ; mâu thuẫn vào hàng đợi ngoại lệ |
| Coi kết luận ngoại lệ là kết quả hoàn | Đóng hồ sơ trước khi có kết quả | Có cột căn cứ và cột kết quả riêng |
| Hoàn cả phần chưa thu | Tạo tiền hoàn không có nguồn thu tương ứng | Tách giảm phải thu khỏi phạm vi hoàn |
| Dùng tổng tiền chứng từ cho một dòng bị hủy | Hoàn vượt phạm vi dịch vụ | Đối chiếu theo phân bổ từng dòng |
| Thêm dữ liệu nguồn hoặc người nhận ngay trên hồ sơ ngoại lệ | Trộn phân loại vấn đề với thay đổi đích | Bài chỉ dùng mã lịch sử được cung cấp và ghi nhận chỗ thiếu |
| Ghi đè bản cũ để số liệu khớp | Không giải thích được thay đổi | Lưu phiên bản và quan hệ điều chỉnh |

## Bài thực hành

Các bài dưới đây độc lập với nhau và với sản phẩm mẫu. Chỉ sử dụng dữ kiện giả lập của từng đề, không cộng dồn số liệu giữa các bài.

### Bài tập 1 — Hoàn tiền và giảm phải thu

Một dịch vụ bị hủy có phí 750.000 đồng, trong đó phần người bệnh chịu 250.000 đồng đã thu đủ; phần bảo trợ chịu 500.000 đồng mới thu 300.000 đồng. Không có hoàn trước đó, không có giữ chỗ và không có phí riêng.

Lập bảng tách phạm vi hoàn và giảm phải thu cho từng bên. Giải thích vì sao một hồ sơ hoàn 750.000 đồng không khớp dữ kiện.

### Bài tập 2 — Trần theo nguồn

Một dòng phí giả lập bị hủy có hai nguồn đã thu: nguồn M là 360.000 đồng, nguồn N là 240.000 đồng. Phạm vi hoàn của từng nguồn bằng đúng phần đã thu của nó. M đã có kết quả hoàn 90.000 đồng và giữ chỗ 30.000 đồng. N chưa có kết quả hoàn nhưng giữ chỗ 80.000 đồng. Không có điều chỉnh khác.

1. Tính phần còn có thể lập hồ sơ mới của mỗi nguồn.
2. Nếu một đề nghị mới gộp 400.000 đồng vào nguồn M, tổng mọi nguồn có đủ để kết luận đề nghị hợp lệ không?
3. Nêu dữ liệu còn cần để xác định hồ sơ có đủ tham chiếu lịch sử của người nhận, không đề xuất thu thập danh tính thật.

### Bài tập 3 — Đổi người nhận trong dữ liệu

Một hồ sơ 150.000 đồng liên kết đúng dòng thu và nguồn lịch sử. Người nhận lịch sử là `NN-LS-C`. Đề nghị ghi `NN-DE-NGHI-Y`. Bộ đề không cung cấp kết luận lịch sử cho nhãn đề nghị. Mục ngoại lệ này không tạo giữ chỗ mới theo giả định bài.

Hãy mô tả trạng thái, lý do ngoại lệ, dữ liệu lịch sử phải giữ nguyên và điều kiện dữ liệu cần có trước khi có thể coi hồ sơ đủ tham chiếu. Không mô tả thủ tục xác minh danh tính hoặc thêm người nhận.

### Bài tập 4 — Kết quả lặp, trạng thái chờ và truy vết

Một dòng phí `PHI-GT-04` được điều chỉnh toàn bộ. Bộ đề đã xác định phạm vi hoàn bằng đúng phần đã thu theo từng nguồn; các tham chiếu người nhận lịch sử đã nhất quán. Ảnh chụp T0 có dữ kiện sau, đơn vị VND:

| Nguồn giả lập | `A_s = C_s` | `D_s` | `H_s` | Hồ sơ giữ chỗ |
|---|---:|---:|---:|---|
| Q | 300.000 | 70.000 | 50.000 | `HT-GT-Q-WAIT` |
| R | 200.000 | 0 | 20.000 | `HT-GT-R-WAIT` |

Ở T1, bộ dữ liệu cung cấp hai lần xuất hiện của cùng kết quả `KQHT-GT-Q-01`, cùng hồ sơ `HT-GT-Q-WAIT`, cùng giá trị 50.000 đồng và cùng nguồn Q. Kết quả cho hồ sơ R vẫn chưa xác định. Hồ sơ người bệnh đã có quan hệ hợp nhất được cung cấp sẵn `HS-GT-CU → HS-GT-CHUAN`; kết quả dịch vụ có phiên bản `KQDV-GT/v2`, không có thay đổi căn cứ phí hoặc phân bổ thu.

Yêu cầu đầu ra:

1. Lập bảng `D_s`, `H_s`, phần còn có thể lập hồ sơ mới cho từng nguồn tại T0 và T1; kiểm tra tổng bảo toàn.
2. Viết hai tiêu chí chấp nhận: một cho bản ghi kết quả lặp, một cho trạng thái chưa xác định của R.
3. Nêu ít nhất ba nhóm mã/phiên bản cần giữ để đối chiếu sau hợp nhất và một nhóm dữ liệu không cần mở cho vai trò đối chiếu khoản thu. Không sửa lịch sử, tạo đề nghị mới hoặc thực hiện khoản hoàn nào.

### Gợi ý tự đối chiếu

<details>
<summary>Mở sau khi đã tự lập bảng</summary>

**Bài tập 1:**

| Bên chịu phí | Phạm vi hoàn | Giảm phải thu chưa thu | Tổng giảm phí |
|---|---:|---:|---:|
| Người bệnh | 250.000 | 0 | 250.000 |
| Bảo trợ | 300.000 | 200.000 | 500.000 |
| Tổng | 550.000 | 200.000 | 750.000 |

Tổng giảm phí `550.000 + 200.000 = 750.000` đồng. Hoàn 750.000 đồng sẽ bao gồm 200.000 đồng chưa từng thu trong dữ kiện, nên không thể dùng toàn bộ phí làm giá trị tiền hoàn.

**Bài tập 2:** M còn `360.000 - 90.000 - 30.000 = 240.000` đồng; N còn `240.000 - 0 - 80.000 = 160.000` đồng. Tổng còn lại là 400.000 đồng nhưng một đề nghị 400.000 đồng vào M vượt phần của M 160.000 đồng. Cần các mã tham chiếu người nhận lịch sử, phiên bản căn cứ và phạm vi áp dụng đã được cung cấp trong dữ liệu giả lập; không thay chúng bằng một nhãn mới.

**Bài tập 3:** Trạng thái `CHO_XU_LY_NGOAI_LE`, lý do khác tham chiếu người nhận. Giữ nguyên dòng thu, nguồn, người nhận lịch sử và các phiên bản liên quan. Chưa được coi nhãn đề nghị là người nhận được phép. Muốn kết luận đủ tham chiếu trong bài phải có một căn cứ lịch sử giả lập phù hợp về dòng phí, nguồn, phạm vi và giá trị do bộ đề cung cấp; bản ghi đó vẫn không phải kết quả hoàn. Không có giữ chỗ mới trong nhánh đề đã nêu.

**Bài tập 4:**

| Mốc | Nguồn | `D_s` | `H_s` | Phần còn lại |
|---|---|---:|---:|---:|
| T0 | Q | 70.000 | 50.000 | 180.000 |
| T0 | R | 0 | 20.000 | 180.000 |
| T1 | Q | 120.000 | 0 | 180.000 |
| T1 | R | 0 | 20.000 | 180.000 |

Ở T0, `70.000 + 70.000 + 360.000 = 500.000`; ở T1, `120.000 + 20.000 + 360.000 = 500.000`. Với Q, 50.000 đồng rời giữ chỗ và đi vào kết quả đúng một lần, nên phần còn lại không tăng. R vẫn giữ chỗ vì chưa có kết quả, không vì Q đã khớp mà giải phóng 20.000 đồng của R.

- **Tiêu chí 1:** Cho trước hai bản xuất hiện cùng mã, hồ sơ, nguồn và giá trị của `KQHT-GT-Q-01`, khi đối chiếu T1 thì `D_Q = 120.000`, không phải 170.000 đồng; dấu vết hai lần nhận dữ liệu vẫn được giữ vì sự kiện tiếp nhận khác với giá trị hoàn.
- **Tiêu chí 2:** Cho trước kết quả R chưa xác định, khi lập bảng T1 thì hồ sơ R còn `CHO_KET_QUA`, `H_R = 20.000`, phần còn lại 180.000 đồng; chưa có dữ kiện cho phép coi giữ chỗ đã kết thúc.
- **Truy vết tối thiểu:** Giữ mã hồ sơ cũ và quan hệ hợp nhất được cung cấp; mã dòng phí, dòng phân bổ và nguồn thu lịch sử; mã hồ sơ hoàn, giữ chỗ, kết quả và phiên bản căn cứ. Phiên bản `KQDV-GT/v2` không thay căn cứ phí, nên không cần mở nội dung kết quả chuyên môn cho vai trò đối chiếu khoản thu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao nhãn “điện tử” giống nhau không đủ để gộp hai nguồn thu thành một nguồn hoàn?
2. Một kết luận ngoại lệ lịch sử đã khớp phạm vi có chứng minh hồ sơ đã `DA_DOI_CHIEU` không? Vì sao?
3. Nếu phép tính `A_s - D_s - H_s` âm thì vì sao không được tự đổi kết quả về không để tiếp tục đối chiếu?
4. Khi kết quả dịch vụ được phát hành phiên bản mới, điều gì vẫn còn thiếu để kết luận phí cần điều chỉnh?
5. `AuditEvent` và `Provenance` giúp trả lời hai câu hỏi truy vết khác nhau nào trong mô hình này?
6. Nguyên tắc giữ phương thức gốc của bài có phải quy trình hoàn tiền bắt buộc do FHIR R4 quy định không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Nhãn chỉ mô tả nhóm phương thức. Mỗi chứng từ và dòng phân bổ có phạm vi, nguồn đóng góp và tham chiếu lịch sử riêng; gộp theo nhãn sẽ che việc một nguồn bị vượt trần dù tổng vẫn khớp.
2. Không. Kết luận lịch sử chỉ là căn cứ cho sự nhất quán của tham chiếu; trạng thái `DA_DOI_CHIEU` còn cần bản ghi kết quả giả lập khớp đúng hồ sơ, nguồn và số tiền. Tách hai loại dữ kiện giúp tránh đóng hồ sơ trước kết quả.
3. Số âm cho thấy đã có chồng lấn, sai phạm vi hoặc sai phiên bản dữ kiện. Ép về không làm mất dấu bất nhất và khiến báo cáo trông hợp lệ; cần giữ dấu vết và phân loại ngoại lệ dữ liệu thay vì tự sửa tổng.
4. Vẫn cần căn cứ điều chỉnh phí xác định phạm vi và phân bổ tác động. Phiên bản kết quả chỉ chứng minh có thay đổi trong luồng kết quả; người đối chiếu không được suy từ nội dung chuyên môn sang điều kiện hoàn.
5. Nhật ký theo hướng `AuditEvent` hỗ trợ câu hỏi “sự kiện truy cập hoặc xử lý nào đã được ghi nhận?”. Nguồn gốc theo hướng `Provenance` hỗ trợ câu hỏi “bản ghi/phiên bản này hình thành từ dữ liệu và hoạt động nào?”. Hai góc nhìn bổ sung nhau, không thay thế kết quả đối chiếu hoặc tự cấp quyền xử lý.
6. Không. Đây là giả định thiết kế của tình huống đào tạo. Các tài nguyên FHIR được dẫn giúp tham khảo mô hình thông tin và truy vết, không xác lập người nhận, quyền nhận tiền hay một quy trình giao dịch thực tế.

</details>

## Tổng kết

Một hồ sơ hoàn đáng tin cậy phải trả lời đồng thời: **điều chỉnh dòng nào, giảm trách nhiệm của ai, đã thu từ nguồn nào, dùng căn cứ lịch sử nào và kết quả được đối chiếu đến đâu**. Không thể chỉ có số tiền và tên người bệnh.

## Checklist nghiệm thu

- [ ] Có mã riêng cho hồ sơ, lịch hẹn, lượt khám, chỉ định, dòng phí và hồ sơ hoàn.
- [ ] Giữ được quan hệ khoản thu nhiều dịch vụ với từng dòng phân bổ.
- [ ] Tách phần đã thu thuộc phạm vi hoàn khỏi phần giảm công nợ chưa thu.
- [ ] Tính trần theo từng nguồn, tính cả các khoản đang giữ chỗ.
- [ ] Không suy ra người nhận từ người yêu cầu, quan hệ gia đình hoặc hồ sơ hợp nhất.
- [ ] Đề nghị khác người nhận vào hàng đợi ngoại lệ, không tự thay dữ liệu gốc.
- [ ] Căn cứ lịch sử, trạng thái chờ và kết quả hoàn được lưu thành các khái niệm khác nhau.
- [ ] Kết quả lặp và thay đổi phiên bản không làm tăng tiền đã đối chiếu hai lần.
- [ ] Dữ liệu người bệnh và kết quả chuyên môn không bị mở rộng chỉ để đối chiếu hoàn.
- [ ] Mọi số liệu báo cáo nêu cùng một mốc trạng thái; chưa có kết quả thì chưa coi là đã hoàn.

## Tài liệu tham khảo

1. [HL7 FHIR R4 — Account](https://hl7.org/fhir/R4/account.html): tham khảo cách tách tài khoản nghiệp vụ và trách nhiệm thanh toán. Không dùng tài nguyên này như một quy trình hoàn tiền hoàn chỉnh.
2. [HL7 FHIR R4 — PaymentReconciliation](https://hl7.org/fhir/R4/paymentreconciliation.html): tham khảo quan hệ giữa khoản thanh toán và các mục được phân bổ để đối chiếu. Tài nguyên không tự xác định người có quyền nhận hoàn hoặc cho biết một khoản phân bổ trách nhiệm đã được trả tiền.
3. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham khảo ghi nhận sự kiện phục vụ truy vết, với phạm vi xem nhật ký được phân tách.
4. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): tham khảo việc giữ nguồn gốc và hoạt động tạo, sửa phiên bản dữ liệu.

Các nguồn trên được dùng cho mô hình thông tin và truy vết. Chính sách “giữ tham chiếu phương thức gốc”, trạng thái hàng đợi, số liệu và các nhánh người nhận trong bài là thiết kế giả lập của tình huống học tập, không phải yêu cầu hoàn tiền do FHIR quy định. Việc triển khai thực tế cần một quy trình được tổ chức có thẩm quyền xác lập riêng; bài không cung cấp các bước thực hiện giao dịch hay xác minh.
