# Nghiệm thu đổi lớp khi lớp mới vừa hết chỗ

> **Trọng tâm bài học:** Nghiệm thu kết quả đổi lớp khi nhiều yêu cầu tranh suất cuối, không chỉ kiểm tra thông báo hết chỗ trên màn hình. **Nguyên tắc cốt lõi:** Chỉ giải phóng đăng ký nguồn cùng với việc nhận suất đích thành công; yêu cầu bị từ chối không được làm mất quyền học đang có hoặc ghi đè một lần đổi khác đã thành công.

## Mục tiêu học tập

- Phân biệt học phần, lớp học phần, lần đăng ký, yêu cầu đổi lớp và lần thi khi lập bằng chứng nghiệm thu.
- Xác định người nhận suất cuối bằng thứ tự quyết định có hiệu lực, thay vì thời điểm sinh viên nhìn thấy chỗ trống.
- Viết tiêu chí chấp nhận kiểm được cả đăng ký nguồn, đăng ký đích, sĩ số, tín chỉ và khoản phải thu.
- Kiểm chứng điều kiện đổi lớp theo cơ sở, kỳ học, chương trình theo khóa và phiên bản chính sách áp dụng.
- Thiết kế ca nghiệm thu cho gửi lặp, mất phản hồi, hai yêu cầu chung nguồn và lời mời từ danh sách chờ hết hạn.

## 1. Mục tiêu và tình huống cần nghiệm thu

Sinh viên đang học ở một lớp học phần, thấy lớp khác còn một chỗ và bấm đổi lớp. Trong khoảng từ lúc màn hình hiển thị chỗ trống đến lúc yêu cầu được quyết định, một người khác đã đăng ký thành công vào chỗ cuối cùng.

Câu hỏi nghiệp vụ không chỉ là “hệ thống có báo hết chỗ không?”. Cần xác nhận đồng thời:

- Ai thực sự nhận được suất cuối và căn cứ nào xác định người thắng.
- Đăng ký cũ của người đổi lớp có được giữ nguyên nếu lớp đích không còn chỗ.
- Có xuất hiện đăng ký kép, mất đăng ký, vượt sĩ số hoặc tính học phí sai không.
- Sau mất kết nối, bấm lại hoặc có hai yêu cầu đồng thời, sinh viên có biết kết quả cuối cùng không.
- Nếu có danh sách chờ, việc chờ có bị hiểu nhầm thành đã đổi lớp hay không.

**Nguyên tắc nghiệm thu cốt lõi:** trong chính sách không cho vượt sĩ số, một yêu cầu đổi lớp thất bại vì lớp đích hết chỗ không được làm sinh viên mất đăng ký đang có.

Bài học thuộc nghiệp vụ quản lý đào tạo: dùng quy định học vụ, chương trình theo khóa, dữ liệu đăng ký và các kết quả quan sát được để nghiệm thu. Không thay thế quy chế của một cơ sở đào tạo thật bằng một quy tắc chung cho mọi trường.

## 2. Phân biệt đúng các đối tượng

| Đối tượng | Ý nghĩa trong bài | Không được nhầm với |
|---|---|---|
| Học phần | Đơn vị học thuật trong chương trình, có mã, số tín chỉ và yêu cầu tiên quyết | Một lớp được mở để giảng dạy học phần |
| Lớp học phần | Một lần mở học phần ở kỳ học cụ thể, có lịch, giảng viên và sức chứa | Học phần dùng chung cho nhiều khóa, kỳ |
| Kỳ học | Phạm vi thời gian của đợt học và đăng ký | Khóa tuyển sinh hoặc toàn bộ chương trình |
| Lần đăng ký | Hồ sơ của sinh viên đăng ký một lớp học phần, có định danh và trạng thái riêng | Việc sinh viên đã hoàn thành học phần |
| Yêu cầu đổi lớp | Ý định chuyển từ một đăng ký nguồn sang lớp đích | Đăng ký lớp đích đã có hiệu lực |
| Mục danh sách chờ | Quyền được xét theo thứ tự/chính sách khi có suất | Suất học đã được xác nhận |
| Lần thi | Một sự kiện dự thi được tổ chức và quản lý theo quy định thi | Lần đăng ký hoặc lần bấm đổi lớp |

Trong mô hình minh họa, đổi lớp tạo một lần đăng ký đích mới và chuyển lần đăng ký nguồn sang trạng thái “đã chuyển lớp”, cùng liên kết về một giao dịch đổi lớp. Cơ sở đào tạo có thể dùng mô hình dữ liệu khác, nhưng phải vẫn truy vết được trước/sau và bảo đảm cùng kết quả nghiệp vụ.

Đổi lớp không tạo một học phần mới, không tự làm tăng tín chỉ tích lũy và không tự sinh thêm lần thi. Với học phần gồm nhiều thành phần bắt buộc như lý thuyết và thực hành, phải có quy tắc riêng về gói lớp. Bài này chỉ xét lớp độc lập, không coi việc đổi một thành phần là đã đổi cả gói.

## 3. Bộ dữ kiện và chính sách dùng để nghiệm thu

### 3.1. Hồ sơ chính sách giả định

Toàn bộ quy định dưới đây là **dữ liệu học tập giả định**, không phải quy chế áp dụng chung.

| Thuộc tính | Giá trị |
|---|---|
| Cơ sở đào tạo | Cơ sở đào tạo Minh An |
| Chính sách đăng ký | ĐKHP-MA/2026.2 |
| Hiệu lực trong tình huống | Áp dụng cho đợt điều chỉnh của HK1-2026-2027 |
| Múi giờ nghiệp vụ | UTC+07:00 |
| Cửa sổ đổi lớp | Từ 08:00 ngày 03/09/2026 đến trước 17:00 ngày 10/09/2026 |
| Chương trình áp dụng | CNTT-K2026, phiên bản 1.0, dành cho khóa 2026 |
| Loại điều chỉnh trong bài | Đổi giữa hai lớp của cùng học phần, cùng kỳ học |
| Giới hạn sĩ số | Không được vượt sức chứa đã phê duyệt |
| Quyền thao tác | Sinh viên đổi đăng ký của mình; cán bộ chỉ thao tác trong phạm vi được phân quyền |
| Mốc xét kết quả | Thời điểm quyết định nghiệp vụ có hiệu lực, không phải lúc mở màn hình |
| Mức tín chỉ kỳ học trong ví dụ | Tối đa 20 tín chỉ đang đăng ký |
| Học phí học phần | 3 tín chỉ × 400.000 đồng = 1.200.000 đồng; hai lớp có cùng mức phí |

Nếu triển khai tại trường khác hoặc đợt khác, phải thay đúng mã chính sách, phạm vi áp dụng và các ngưỡng. Không được lấy một trang quy chế hiện hành để suy ngược rằng mọi khóa cũ đều áp dụng giống nhau.

### 3.2. Quy tắc của chính sách ĐKHP-MA/2026.2

1. Sinh viên phải có đăng ký nguồn đang có hiệu lực tại thời điểm quyết định.
2. Lớp nguồn và lớp đích phải thuộc cùng học phần và cùng kỳ học; không đổi sang chính lớp đang học.
3. Sinh viên đủ điều kiện theo chương trình áp dụng cho khóa của mình, không có khóa đăng ký đang có hiệu lực.
4. Lịch sau khi thay lớp nguồn bằng lớp đích không trùng các đăng ký còn lại.
5. Lớp đích còn suất hợp lệ khi quyết định. Thông tin “còn 1 chỗ” trên màn hình trước đó không phải cam kết giữ chỗ.
6. Việc nhận suất lớp đích và giải phóng suất lớp nguồn là một kết quả nghiệp vụ không tách rời. Không có trạng thái cuối “đã bỏ nguồn nhưng chưa vào đích”.
7. Nếu yêu cầu không được chấp nhận, yêu cầu đó không làm thay đổi đăng ký nguồn, tín chỉ, học phí và danh sách lớp của sinh viên.
8. Nếu đồng thời tranh một suất, chỉ yêu cầu được xác nhận hợp lệ trước trong thứ tự quyết định của hệ thống được nhận suất. Bấm sớm hơn trên thiết bị không bảo đảm thắng.
9. Không ưu tiên yêu cầu đổi lớp hơn đăng ký mới trong tình huống này. Nếu trường có ưu tiên theo khóa, đối tượng hoặc danh sách chờ, phải nghiệm thu theo quy tắc thay thế đã được phê duyệt.
10. Hết chỗ không tự ghi sinh viên vào danh sách chờ và không tự tăng sức chứa.
11. Yêu cầu gửi trước hạn nhưng chỉ được quyết định từ 17:00 ngày 10/09/2026 trở đi bị từ chối theo chính sách minh họa; đăng ký nguồn không bị ảnh hưởng.

Chính sách không cho phép biến “đổi lớp” thành hai hành động độc lập “hủy nguồn” rồi “thử đăng ký đích”. Một lời nhắc “bạn có thể đăng ký lại lớp cũ” không sửa được sai phạm, vì chỗ lớp cũ có thể đã bị người khác lấy.

### 3.3. Dữ liệu gốc cho ca tranh suất cuối

| Dữ kiện | Giá trị |
|---|---|
| Sinh viên A | SV260101, thuộc chương trình CNTT-K2026 v1.0 |
| Sinh viên B | SV260102, đủ điều kiện đăng ký lớp đích |
| Học phần | CSDL201 – Cơ sở dữ liệu, 3 tín chỉ |
| Tiên quyết | Hoàn thành CTDL101 theo chương trình áp dụng |
| Bằng chứng của A | CTDL101 đã đạt, kết quả có hiệu lực trước đợt điều chỉnh |
| Kỳ học | HK1-2026-2027 |
| Lớp nguồn | CSDL201-01, sức chứa 40, có 40 đăng ký hiệu lực, bao gồm A |
| Đăng ký nguồn của A | DK-A-01, trạng thái đang có hiệu lực |
| Lớp đích | CSDL201-02, sức chứa 40, có 39 đăng ký hiệu lực |
| Lịch lớp nguồn | Thứ Hai, 07:00–09:00, các tuần học đã được công bố |
| Lịch lớp đích | Thứ Ba, 13:00–15:00, các tuần học đã được công bố |
| Lịch khác của A | Không trùng lịch lớp đích |
| Tín chỉ hiện tại của A | 17, đã bao gồm 3 tín chỉ CSDL201-01 |
| Điều kiện khác của A, B | Không bị khóa đăng ký; đang trong cửa sổ điều chỉnh |
| Giữ chỗ ban đầu | Không có |
| Danh sách chờ ban đầu | Không có |

Dữ liệu này là một ca độc lập. Khi chạy các ca khác, phải khôi phục dữ liệu gốc hoặc nêu rõ biến thể; không cộng dồn sinh viên và suất học từ các ca đã chạy trước.

## 4. Xác định hợp đồng nghiệp vụ trước khi viết tiêu chí

### 4.1. Đầu vào của một yêu cầu đổi lớp

Tối thiểu cần nhận diện:

- Sinh viên và người thực hiện thao tác.
- Đăng ký nguồn cụ thể, không chỉ mã học phần.
- Lớp đích và kỳ học.
- Mã yêu cầu để tra cứu và chống xử lý lặp.
- Thông tin phiên bản của đăng ký nguồn hoặc căn cứ nhận biết nguồn đã thay đổi.
- Sự đồng ý tham gia danh sách chờ nếu có bước riêng.

Hệ thống xác định chính sách và chương trình áp dụng từ hồ sơ có hiệu lực. Không để sinh viên tự gửi một mã chính sách cũ thuận lợi hơn rồi coi đó là căn cứ được phép.

### 4.2. Các kết quả nghiệp vụ phân biệt được

| Kết quả | Đăng ký nguồn | Đăng ký đích | Ý nghĩa |
|---|---|---|---|
| Đổi thành công | Đã chuyển lớp | Có hiệu lực | Sinh viên thực sự chuyển sang đích |
| Từ chối do hết chỗ | Giữ nguyên nếu chưa bị một giao dịch khác thay đổi | Không có đăng ký hiệu lực do yêu cầu này | Không đổi được lớp |
| Từ chối do nguồn đã thay đổi | Không bị yêu cầu thua ghi đè hoặc khôi phục | Không có đăng ký hiệu lực do yêu cầu thua | Phải hiển thị đăng ký hiện tại |
| Chưa xác định được kết quả trên thiết bị | Chưa được suy đoán | Chưa được suy đoán | Cần tra cứu kết quả theo mã yêu cầu |
| Đã vào danh sách chờ sau khi đồng ý | Giữ nguyên | Chưa có hiệu lực | Chỉ đang chờ, chưa đổi lớp |

Cần đặc biệt phân biệt “không nhận được phản hồi” với “đổi thất bại”. Mất kết nối sau khi giao dịch đã thành công không được dẫn đến thông báo khẳng định rằng nguồn vẫn còn.

### 4.3. Những bất biến phải kiểm được

**Bất biến về suất học**

Trong phạm vi lớp không có giữ chỗ:

```text
Số đăng ký đích có hiệu lực ≤ Sức chứa lớp đích
Số chỗ khả dụng = Sức chứa − Số đăng ký có hiệu lực
```

Nếu dùng cơ chế giữ chỗ ở phần mở rộng:

```text
Số đăng ký có hiệu lực + Số suất giữ chỗ còn hiệu lực ≤ Sức chứa
```

Một mục danh sách chờ thông thường không được trừ chỗ; một suất đã được giữ hợp lệ thì phải được trừ chỗ.

**Bất biến về đăng ký**

- Trong ví dụ lớp độc lập, A chỉ có một lớp có hiệu lực cho CSDL201 trong HK1-2026-2027.
- Đổi thành công: nguồn rời danh sách hiệu lực, đích vào danh sách hiệu lực trong cùng một kết quả.
- Đổi thất bại: không có thay đổi đăng ký do yêu cầu thất bại.
- Một yêu cầu đã có kết quả cuối không được tạo thêm kết quả mới khi gửi lại cùng mã.

**Bất biến về học vụ và tài chính**

- A vẫn có 17 tín chỉ đang đăng ký sau khi đổi thành công hoặc thất bại; không tạm tính thành 20 do cộng cả nguồn và đích.
- Khoản phải thu của CSDL201 vẫn là 1.200.000 đồng trong mô hình cùng mức phí.
- Không tạo khoản thu kép hoặc hoàn tiền chỉ vì yêu cầu đổi bị từ chối.
- Không tạo thêm lần thi, kết quả đạt học phần hay tín chỉ được công nhận từ hành động đổi lớp.

### 4.4. Sơ đồ quyết định đổi lớp

```mermaid
flowchart TD
    A["Nhận yêu cầu đổi có mã định danh"] --> B{"Cùng mã và cùng ý định đã có kết quả cuối?"}
    B -->|Có| C["Trả kết quả cũ và cho tra cứu đăng ký hiện tại"]
    B -->|Chưa| D{"Nguồn còn hiệu lực và điều kiện học vụ hợp lệ?"}
    D -->|Không| E["Từ chối có lý do; không thay đổi đăng ký do yêu cầu này"]
    D -->|Có| F{"Đích còn suất hợp lệ tại quyết định?"}
    F -->|Không| E
    F -->|Có| G["Chốt nhận suất đích và giải phóng nguồn trong cùng kết quả"]
    G --> H["Tra cứu kết quả; đối chiếu lịch, sĩ số, tín chỉ và học phí"]
    E --> I{"Lý do được phép chờ, có chính sách và sinh viên đồng ý?"}
    I -->|Có| J["Tạo mục chờ riêng; chưa đổi lớp và chưa bỏ nguồn"]
    I -->|Không| H
    J --> H
```

Sơ đồ mô tả quyết định nghiệp vụ, không buộc các kiểm tra và việc nhận suất phải được cài đặt thành những bước tách rời. Nếu có cạnh tranh, tính hợp lệ của nguồn và suất phải vẫn đúng khi chốt kết quả; kiểm tra xong rồi để suất bị người khác lấy không đủ điều kiện báo thành công. Nhánh chờ chỉ mở khi lý do từ chối và chính sách cho phép chờ, không dùng để vượt điều kiện học vụ hoặc hạn điều chỉnh. Cùng mã nhưng khác nguồn/đích phải bị từ chối dùng mã sai như AC-16, không đi vào nhánh trả kết quả cũ.

## Sản phẩm mẫu: Nghiệm thu lớp đích vừa hết chỗ

### 5.1. Diễn tiến có kiểm soát

| Mốc | Sự kiện | Trạng thái cần xác nhận |
|---|---|---|
| T0 | A mở trang đổi lớp | Đích có 39/40, A ở nguồn |
| T1 | A chọn đích; màn hình vẫn báo còn 1 chỗ | Chưa giữ chỗ cho A |
| T2 | B đăng ký mới vào đích và được xác nhận thành công | Đích có 40/40 |
| T3 | Yêu cầu đổi của A được quyết định | Bị từ chối vì hết chỗ |
| T4 | A mở lại lịch học, đăng ký và học phí | A vẫn ở nguồn; không có đăng ký đích; dữ liệu tài chính giữ nguyên |

Không chỉ dùng thao tác “làm mới trang thật nhanh”. Người nghiệm thu phải kiểm soát được thứ tự: B đã có kết quả thành công trước khi yêu cầu A được quyết định.

### 5.2. Tiêu chí chấp nhận

```gherkin
Tình huống: Một người khác nhận suất cuối trước yêu cầu đổi lớp

Cho A có đăng ký DK-A-01 đang có hiệu lực ở CSDL201-01
Và CSDL201-02 có sức chứa 40 với 39 đăng ký hiệu lực
Và A đã thấy CSDL201-02 còn 1 chỗ nhưng chưa được giữ chỗ
Và mọi điều kiện học vụ khác của A đều hợp lệ

Khi B được xác nhận đăng ký thành công vào CSDL201-02
Và sau đó hệ thống quyết định yêu cầu đổi lớp của A

Thì yêu cầu của A bị từ chối với lý do lớp đích đã hết chỗ
Và DK-A-01 của A vẫn có hiệu lực
Và không có đăng ký hiệu lực của A ở CSDL201-02
Và CSDL201-02 có đúng 40 đăng ký hiệu lực
Và tín chỉ và khoản phải thu của A không thay đổi do yêu cầu này
Và A có thể tra cứu kết quả bằng mã yêu cầu
```

Thông báo phù hợp:

> Lớp CSDL201-02 đã hết chỗ trước khi yêu cầu được xác nhận. Bạn vẫn đăng ký lớp CSDL201-01. Yêu cầu: YC-A-001.

Câu “Bạn vẫn đăng ký lớp CSDL201-01” chỉ được hiển thị khi trạng thái hiện tại đã được xác nhận. Nếu A đồng thời đổi thành công sang lớp khác ở một thiết bị khác, thông báo phải phản ánh đăng ký hiện tại, không lặp lại dữ liệu cũ.

Các lựa chọn sau thất bại có thể là “Chọn lớp khác”, “Xem đăng ký hiện tại” và, nếu chính sách hỗ trợ, “Tham gia danh sách chờ”. Không hiển thị nút “Hoàn tất đổi lớp” cho một mục đang chờ.

### 5.3. Phân tích lựa chọn thiết kế của sản phẩm mẫu

Đầu vào là bộ dữ kiện Minh An ở mục 3; chuỗi T0–T4, tiêu chí chấp nhận và thông báo ở trên tạo thành bộ sản phẩm đầu-cuối cho AC-02. Mẫu biên bản mục 11.2 cung cấp trạng thái sau thao tác để người nghiệm thu đối chiếu, không phải kết luận hệ thống thật đã đạt.

| Lựa chọn | Vì sao chọn | Dấu hiệu nghiệm thu được |
|---|---|---|
| Chốt theo thứ tự quyết định, không theo ảnh chụp còn chỗ | Hai sinh viên có thể cùng xem một suất nhưng chỉ một người được nhận | B đã có đăng ký hiệu lực trước quyết định A; đích cuối 40/40 |
| Giữ nguồn khi không nhận được đích | Hủy nguồn trước khiến sinh viên mất quyền học nếu suất đích vừa hết | DK-A-01 vẫn hiệu lực; nguồn vẫn 40/40; A không có đăng ký đích mới |
| Dùng mã yêu cầu ổn định cho cùng ý định | Mất phản hồi hoặc bấm lại không được biến thành lần đổi mới | Gửi lại YC-A-001 trả cùng kết quả, không thêm đăng ký hay khoản thu |
| Đối chiếu học vụ và tài chính cùng kết quả | Thông báo đúng chưa chứng minh dữ liệu đúng | A vẫn 17 tín chỉ, khoản phải thu CSDL201 vẫn 1.200.000 đồng, lịch học khớp nguồn |

**Nhánh biên của sản phẩm:** Nếu A đã đổi sang lớp khác bằng yêu cầu độc lập trước lúc đọc thông báo, YC-A-001 vẫn giữ kết quả từ chối nhưng phần đăng ký hiện tại phải phản ánh lớp mới. Không phục hồi DK-A-01, không nói A chắc chắn còn ở nguồn chỉ vì yêu cầu này thất bại. Nếu bật danh sách chờ, lời mời và giữ chỗ theo mục 9 là nhánh riêng, không sửa AC-02 thành đổi thành công một phần.

## 6. Tranh suất cuối: phải nghiệm thu cả người thắng và người thua

### 6.1. A thắng trước B

Khôi phục dữ liệu gốc, để yêu cầu đổi của A được quyết định thành công trước yêu cầu đăng ký của B:

- A chuyển từ CSDL201-01 sang CSDL201-02.
- Đích tăng từ 39 lên 40 đăng ký hiệu lực.
- Nguồn giảm từ 40 xuống 39.
- B bị từ chối vì đích hết chỗ.
- A có đúng một đăng ký hiệu lực cho học phần trong kỳ.
- Tín chỉ A giữ ở 17 và học phí học phần giữ ở 1.200.000 đồng.

Đây là bằng chứng hệ thống không từ chối tất cả yêu cầu cạnh tranh chỉ để tránh vượt sĩ số.

### 6.2. Hai sinh viên cùng đổi từ hai lớp nguồn

Đặt lớp đích còn đúng một chỗ; A và C có đăng ký nguồn riêng, đều đủ điều kiện:

- Chỉ một yêu cầu được xác nhận thành công.
- Người thắng rời lớp nguồn của mình và vào lớp đích.
- Người thua giữ đăng ký nguồn của mình.
- Lớp nguồn của người thua không bị giảm sĩ số.
- Lớp đích không vượt sức chứa.
- Không có kết quả “cả hai cùng thành công” dù hai màn hình từng báo còn một chỗ.

Không mặc định người thắng phải là A. Nếu thứ tự quyết định không bị cố định bởi ca thử, tiêu chí là **đúng một người thắng**, cùng bằng chứng xác định thứ tự theo chính sách.

### 6.3. Hai yêu cầu đổi của cùng một sinh viên

A mở hai cửa sổ, cùng dùng DK-A-01 để đổi sang hai lớp đích khác nhau, mỗi lớp còn chỗ.

Kết quả hợp lệ:

1. Một yêu cầu đổi thành công.
2. DK-A-01 không còn là đăng ký nguồn có hiệu lực.
3. Yêu cầu còn lại bị từ chối vì nguồn đã thay đổi.
4. Yêu cầu thua không được khôi phục DK-A-01 hoặc giải phóng suất của lớp mà yêu cầu thắng vừa nhận.
5. A chỉ có một đăng ký hiệu lực cho học phần trong kỳ.

Nếu chỉ kiểm tra “lớp đích còn chỗ” mà không kiểm tra lại đăng ký nguồn, cả hai yêu cầu có thể cùng thành công. Đây là lỗi đăng ký kép, không phải lỗi hiển thị.

### 6.4. Một suất vừa được giải phóng

Nếu đích đang đầy nhưng một sinh viên khác hủy đăng ký:

- Nếu suất được giải phóng trước thời điểm quyết định và không bị phân bổ cho người khác, yêu cầu đổi có thể thành công.
- Nếu suất chỉ được giải phóng sau khi yêu cầu đổi đã bị từ chối, kết quả cũ vẫn là từ chối.
- Muốn thử lại sau thất bại đã xác định, A tạo yêu cầu mới; không tái diễn giải mã yêu cầu cũ thành thành công.
- Nếu có danh sách chờ được ưu tiên, suất vừa trống có thể chưa khả dụng cho người ngoài danh sách.

Không nghiệm thu bằng cách chỉ nhìn tổng sĩ số ở cuối rồi suy ra thứ tự sự kiện.

## 7. Ma trận điều kiện và các ca không được bỏ sót

Mỗi hàng dưới đây là một biến thể độc lập của dữ liệu gốc.

| Mã | Biến thể | Kết quả mong đợi | Điểm cần quan sát |
|---|---|---|---|
| AC-01 | Đích còn 1 chỗ tại thời điểm quyết định, mọi điều kiện hợp lệ | Đổi thành công | Nguồn giảm 1, đích tăng 1, không đăng ký kép |
| AC-02 | B đã nhận suất cuối | Từ chối hết chỗ | Nguồn của A giữ nguyên |
| AC-03 | Đích đã đầy trước lúc A mở trang | Không cho xác nhận hoặc từ chối có lý do rõ | Chặn giao diện không thay thế kiểm tra khi quyết định |
| AC-04 | Hai yêu cầu hợp lệ tranh 1 chỗ | Đúng 1 thành công | Người thua không mất nguồn |
| AC-05 | Hai yêu cầu của A cùng dùng một nguồn | Tối đa 1 thành công | Yêu cầu thua không ghi đè kết quả thắng |
| AC-06 | Đích trùng lịch với một lớp khác còn hiệu lực | Từ chối trùng lịch | Không dùng nguồn sắp thay thế để tạo xung đột giả |
| AC-07 | Chỉ lịch nguồn trùng với lịch đích | Có thể đổi nếu lịch sau thay thế hợp lệ | Nguồn không được tính là lớp đồng thời phải học |
| AC-08 | Quyết định đúng 17:00 ngày kết thúc | Từ chối hết hạn | Áp dụng khoảng thời gian “trước 17:00” |
| AC-09 | Đăng ký nguồn đã bị hủy trước đó | Từ chối nguồn không còn hiệu lực | Không tự khôi phục nguồn |
| AC-10 | Đích là chính lớp nguồn | Từ chối không phải điều chỉnh hợp lệ | Không tạo hồ sơ chuyển lớp giả |
| AC-11 | Đích thuộc kỳ khác hoặc học phần khác | Từ chối sai loại điều chỉnh | Chuyển sang quy trình phù hợp, không đổi ngầm |
| AC-12 | Sinh viên không được phép đăng ký đích theo chương trình áp dụng | Từ chối điều kiện học vụ | Ghi rõ chương trình và căn cứ có hiệu lực |
| AC-13 | A đang bị khóa đăng ký có hiệu lực | Từ chối | Không nhầm với lớp còn suất là đủ điều kiện |
| AC-14 | Mất phản hồi sau khi đã đổi thành công | Tra cứu trả lại thành công cũ | Không thực hiện lần đổi thứ hai |
| AC-15 | Gửi lại cùng mã sau khi đã từ chối hết chỗ | Trả lại từ chối cũ | Muốn thử cơ hội mới phải tạo yêu cầu mới |
| AC-16 | Cùng mã yêu cầu nhưng đổi lớp đích khác | Từ chối mã bị dùng sai | Không gán kết quả lớp cũ cho ý định mới |
| AC-17 | Người khác thao tác trên đăng ký của A không có quyền | Từ chối truy cập/thao tác | Không làm lộ hồ sơ học vụ không được phép |
| AC-18 | Lỗi trước khi hoàn thành quyết định đổi | Không có kết quả đăng ký nửa chừng | Nguồn không bị bỏ đơn lẻ, đích không có đăng ký rác |

Nếu nhiều điều kiện đồng thời vi phạm, cần thống nhất cách chọn lý do chính để thông báo nhất quán. Không cần tiết lộ chi tiết nội bộ hoặc dữ liệu của sinh viên đang chiếm suất cuối. Những điều kiện không đạt vẫn phải chặn nghiệp vụ; không chỉ đổi nhãn thông báo.

## 8. Kiểm chứng điều kiện học vụ theo đúng khóa và phiên bản

### 8.1. Lịch sau thay thế, không phải lịch cộng dồn

Tập lớp để xét xung đột là:

```text
Các lớp đang đăng ký của A
− Lớp nguồn được thay thế
+ Lớp đích dự kiến
```

Phải xét ngày, tuần học thực tế và khoảng giờ, không chỉ tên thứ. Hai lớp cùng thứ, cùng giờ nhưng không giao nhau về tuần học chưa chắc trùng. Quy tắc tính thời gian di chuyển giữa cơ sở, nếu có, phải được cơ sở đào tạo xác định riêng.

Dữ liệu gốc không có trùng lịch. Trong ca âm, có thể thêm lớp khác học Thứ Ba 14:00–16:00 ở các tuần giao nhau với lớp đích. Yêu cầu phải bị từ chối dù đích còn chỗ.

### 8.2. Tiên quyết, học lại và công nhận tín chỉ

Trong tình huống chính, A đã đạt CTDL101. Khi tạo biến thể:

- **Học lại:** đánh dấu lần đăng ký CSDL201 trước đây đã kết thúc và chưa đạt. Cần có quyền học lại theo ĐKHP-MA/2026.2; lần học cũ không chiếm một suất ở kỳ hiện tại. Không ghi đè lịch sử để “chuyển lớp”.
- **Công nhận tín chỉ tiên quyết:** có quyết định công nhận CTDL101 đã có hiệu lực và được chấp nhận cho CNTT-K2026 v1.0. Kiểm tra theo quyết định đó, không bắt buộc phải có một lần thi nội bộ giả.
- **Đang phúc khảo:** kết quả CTDL101 chưa được thay thế bằng quyết định có hiệu lực thì dùng kết quả hiện hành theo chính sách. Không coi đơn phúc khảo là đã đạt.
- **Kết quả được điều chỉnh:** nếu quyết định phúc khảo/công nhận đã có hiệu lực trước lúc xét đổi, phải dùng căn cứ cập nhật theo chính sách. Không cho qua chỉ vì màn hình cũ từng báo đủ điều kiện.
- **Đã được công nhận chính CSDL201:** phải xét quy định có được đăng ký học cải thiện hay không. Không suy ra được quyền chiếm suất chỉ từ việc đã có tín chỉ.

Trong mô hình này, điều kiện đăng ký được xét lại khi đổi lớp theo phiên bản áp dụng; các trường cho giữ quyền theo lần đăng ký ban đầu phải có quy tắc riêng và ca nghiệm thu tương ứng. Không lấy điều kiện của chương trình khóa 2027 để áp cho sinh viên khóa 2026.

Bài đang nghiệm thu đổi lớp, không nghiệm thu toàn bộ quy trình phúc khảo hoặc công nhận tín chỉ. Chỉ cần chuẩn bị bằng chứng đầu vào và xác định chính xác ảnh hưởng của chúng đến quyền đổi lớp.

### 8.3. Tín chỉ và học phí

A có 17 tín chỉ, gồm 3 tín chỉ của nguồn. Sau thay thế, tổng vẫn là 17, không phải 20 hoặc 14. Nếu đổi thất bại, tổng cũng vẫn là 17.

Nguồn và đích cùng mức phí nên khoản phải thu vẫn là 1.200.000 đồng. Nếu một cơ sở có lớp chất lượng cao, lớp học lại hoặc biểu phí khác nhau, phải bổ sung quy tắc chênh lệch và thời điểm ghi nhận; không mở rộng kết luận “đổi lớp luôn không đổi học phí” từ ví dụ này.

Một lỗi nghiêm trọng là ghi khoản thu cho lớp đích trước, rồi yêu cầu hết chỗ nhưng không đảo khoản thu. Nghiệm thu phải kiểm tra sổ/khoản phải thu, không chỉ số tiền trên thông báo cuối.

## 9. Danh sách chờ: một nhánh riêng, không phải thành công một phần

### 9.1. Quy tắc mở rộng giả định

Nếu cơ sở Minh An bật danh sách chờ cho lớp đích theo phụ lục ĐKHP-MA/2026.2-WL1, bộ tiêu chí mở rộng dùng quy tắc:

- A chỉ vào danh sách chờ sau khi chủ động đồng ý.
- Thứ tự theo thời điểm hệ thống xác nhận tham gia chờ, không theo lúc từng xem lớp.
- A vẫn giữ đăng ký nguồn trong suốt thời gian chờ.
- Khi có suất, hệ thống tạo một lời mời và giữ một suất trong 10 phút; thời hạn được trả về rõ ràng.
- Trong thời hạn này, người không sở hữu suất giữ chỗ không được lấy suất đó.
- A phải xác nhận đổi; lời mời không tự đổi lớp thay A.
- Khi xác nhận, xét lại đăng ký nguồn, hạn điều chỉnh và các điều kiện học vụ. Chỉ chấp nhận khi lời mời chưa hết hạn.
- Hết hạn hoặc từ chối lời mời: giải phóng suất giữ chỗ; đăng ký nguồn không bị ảnh hưởng.
- Lời mời không kéo dài hạn điều chỉnh của kỳ học.

Nếu phụ lục này chưa được áp dụng, không đưa danh sách chờ vào tiêu chí bắt buộc của luồng chính.

### 9.2. Các ca nghiệm thu bổ sung

| Ca | Kết quả mong đợi |
|---|---|
| A từ chối tham gia chờ sau khi đổi thất bại | Không có mục chờ mới; nguồn giữ nguyên |
| A đồng ý vào chờ | Có mục chờ, chưa có đăng ký đích và chưa phát sinh học phí đích |
| Có suất nhưng người đứng trước đang được giữ chỗ | A không được vượt hàng nếu không có quy tắc ưu tiên khác |
| A nhận lời mời, còn trong hạn và đủ điều kiện | Chuyển nguồn sang đích, chuyển suất giữ chỗ thành đăng ký hiệu lực, không đếm suất hai lần |
| A xác nhận đúng lúc hết hạn | Từ chối theo quy tắc “chưa hết hạn”; không bỏ nguồn |
| A đã đổi sang lớp khác trước khi nhận lời mời | Không dùng nguồn cũ để đổi tiếp; hiển thị nguồn đã thay đổi |
| Lời mời còn thời gian nhưng kỳ điều chỉnh đã đóng | Từ chối vì hết hạn điều chỉnh; không bỏ nguồn |
| Thông báo mời đến chậm sau khi suất đã hết hạn | Tra cứu trạng thái thật; không cho nhận suất chỉ vì còn thấy nút trên thông báo |
| A gửi xác nhận hai lần | Một lần chuyển duy nhất; không có hai suất hoặc hai khoản thu |

Cần kiểm tra khả dụng theo cả đăng ký và giữ chỗ. Ví dụ đích có 39 đăng ký, một suất đang giữ cho A thì người ngoài phải thấy không còn suất tự do, dù sĩ số đã đăng ký mới là 39/40.

## 10. Bấm lại, mất kết nối và thông báo chậm

### 10.1. Gửi lặp cùng ý định

Một lần xác nhận có mã YC-A-001. Nếu thiết bị gửi lại cùng mã, cùng nguồn, cùng đích:

- Nếu lần đầu đã thành công, trả lại thành công đó.
- Nếu lần đầu đã bị từ chối, trả lại kết quả từ chối đó.
- Nếu vẫn đang xử lý, thông báo đang xử lý và cho tra cứu, không tạo giao dịch cạnh tranh mới.
- Không ghi thêm lần đăng ký hoặc khoản thu chỉ vì nhận thêm bản gửi.

Chống xử lý lặp không có nghĩa khóa sinh viên vĩnh viễn vào một kết quả hết chỗ. Sau kết quả từ chối đã xác định, một lần thử mới do sinh viên xác nhận phải có mã yêu cầu mới.

### 10.2. Mất phản hồi sau khi quyết định

Ca quan trọng: hệ thống đã đổi thành công cho A nhưng phản hồi không tới thiết bị.

Kết quả cần nghiệm thu:

1. Màn hình không khẳng định “đổi thất bại, bạn vẫn ở lớp cũ” chỉ từ lỗi mạng.
2. A thấy trạng thái đang kiểm tra hoặc hướng dẫn tra cứu theo mã.
3. Tra cứu YC-A-001 trả về kết quả thành công, với lớp hiện tại là CSDL201-02.
4. Gửi lại cùng yêu cầu không chuyển thêm lần nữa.
5. Mở lại lịch học cho kết quả phù hợp với đăng ký có hiệu lực.

Không hướng dẫn A bấm hủy lớp cũ để “sửa” một kết quả chưa biết. Hành động đó có thể hủy sai đăng ký hiện tại.

### 10.3. Thông báo và danh sách cập nhật chậm

Một email/thông báo đến chậm không quyết định trạng thái đăng ký. Các màn hình phụ có thể cập nhật sau theo một khoảng trễ đã được phê duyệt, nhưng:

- Kênh xác nhận và tra cứu kết quả phải nói đúng kết quả nghiệp vụ.
- Danh sách giảng viên, lịch học, thống kê sĩ số và học phí phải hội tụ về cùng trạng thái.
- Phải có ngưỡng nghiệm thu cho độ trễ của từng kênh trước buổi nghiệm thu; không chấp nhận cụm “sẽ đồng bộ sau” không có giới hạn.
- Thông báo cũ không được biến một đăng ký đã đổi tiếp thành đăng ký đang hiệu lực.

## 11. Bằng chứng cần thu thập trong buổi nghiệm thu

### 11.1. Bộ bằng chứng tối thiểu

| Nhóm bằng chứng | Nội dung |
|---|---|
| Ngữ cảnh | Cơ sở, kỳ học, chương trình theo khóa, mã/phiên bản chính sách |
| Trước thao tác | Đăng ký nguồn, sĩ số hai lớp, giữ chỗ, trạng thái học vụ, lịch và học phí |
| Ý định | Mã yêu cầu, người thao tác, sinh viên, nguồn, đích |
| Thứ tự quyết định | Kết quả xác nhận của từng yêu cầu và căn cứ thứ tự, không chỉ ảnh chụp màn hình |
| Sau thao tác | Đăng ký có hiệu lực của A, sĩ số hai lớp, tín chỉ và khoản phải thu |
| Truy vết | Lý do từ chối hoặc mã giao dịch đổi thành công, phiên bản căn cứ được áp dụng |
| Khôi phục giao diện | Kết quả khi tải lại, tra cứu và gửi lại cùng mã |
| Dữ liệu liên quan | Danh sách lớp của giảng viên, lịch học, trạng thái mục chờ nếu có |

Có thể dùng dữ liệu kiểm thử đã ẩn danh và công cụ được phân quyền. Không cần đưa danh tính sinh viên B vào thông báo cho A; “lớp đã hết chỗ” là đủ.

### 11.2. Ghi nhận một ca nghiệm thu

```text
Mã ca: AC-02
Dữ liệu: Bộ gốc, không có giữ chỗ hoặc danh sách chờ
Chính sách: Minh An / ĐKHP-MA/2026.2
Chương trình của A: CNTT-K2026 v1.0

Thứ tự đã kiểm soát:
1. A nhìn thấy đích còn 1 chỗ.
2. B được xác nhận nhận suất cuối.
3. Yêu cầu YC-A-001 của A được quyết định.

Kết quả cần đối chiếu:
- YC-A-001: từ chối, lý do hết chỗ.
- DK-A-01: vẫn có hiệu lực ở CSDL201-01.
- Đăng ký đích hiệu lực của A: không có.
- Sĩ số nguồn/đích: 40 / 40.
- Tín chỉ của A: 17.
- Khoản phải thu CSDL201 của A: 1.200.000 đồng.
- Tra cứu và gửi lại YC-A-001: cùng kết quả đã chốt.
```

Không đánh dấu đạt nếu chỉ có ảnh chụp “Hết chỗ” mà chưa kiểm đăng ký nguồn. Cũng không kết luận vượt sĩ số từ một bộ đếm giao diện chưa làm mới; phải đối chiếu trạng thái hiệu lực có căn cứ.

### 11.3. Tiêu chuẩn đạt và chưa đạt

**Đạt** khi toàn bộ bất biến được giữ, các ca trong phạm vi có bằng chứng và người dùng nhận biết được trạng thái thực.

**Chưa đạt nghiêm trọng** nếu có bất kỳ hiện tượng nào:

- Vượt sức chứa hoặc cấp cùng một suất cho hai yêu cầu.
- Mất đăng ký nguồn do yêu cầu đổi thất bại.
- Đồng thời có hai đăng ký hiệu lực trái chính sách.
- Khôi phục nguồn cũ làm ghi đè lần đổi đã thành công ở thiết bị khác.
- Thu học phí hai lần hoặc tạo nghĩa vụ thu cho đăng ký đích không có hiệu lực.
- Báo thành công nhưng không có đăng ký đích, hoặc báo thất bại chắc chắn trong khi đã chuyển thành công.
- Dùng sai chương trình, sai phiên bản chính sách hoặc cho đổi sau hạn trái quy định đã chọn.

Vấn đề nội dung thông báo cũng có thể chặn nghiệm thu nếu làm sinh viên hành động sai, chẳng hạn tưởng đã mất lớp và đi đăng ký thêm. Phân loại mức độ theo hậu quả học vụ, không chỉ theo màn hình có bị lỗi hay không.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Hủy lớp nguồn rồi thử thêm lớp đích | Coi đổi lớp là hai thao tác độc lập; A có thể mất cả hai lớp khi đích hết chỗ | Sai: bỏ DK-A-01 ngay lúc bấm. Đúng: chỉ chuyển nguồn khỏi hiệu lực khi nhận được đích trong cùng kết quả; AC-02 phải chứng minh nguồn nguyên vẹn |
| Cho hai sinh viên nhận cùng suất vì cả hai từng thấy 39/40 | Dùng dữ liệu hiển thị cũ làm cam kết; đích vượt sức chứa | Sai: dựa vào thời điểm mở trang. Đúng: nghiệm thu thứ tự quyết định có hiệu lực và đúng một người thắng ở AC-04 |
| Yêu cầu thua khôi phục nguồn dù yêu cầu khác đã đổi thành công | Xem mọi thất bại là phải quay về ảnh chụp ban đầu; ghi đè quyền học hiện tại | Sai: phục hồi DK-A-01 vô điều kiện. Đúng: yêu cầu thua không gây thay đổi; tra cứu đăng ký hiện tại sau lần đổi thắng ở AC-05 |
| Báo đổi thất bại chắc chắn khi mạng mất phản hồi | Nhầm trạng thái trên thiết bị với kết quả học vụ; sinh viên có thể đi hủy nhầm lớp | Sai: thông báo “bạn vẫn ở lớp cũ” từ lỗi mạng. Đúng: hiển thị chưa xác định, cho tra cứu theo mã và trả kết quả đã chốt ở AC-14 |
| Tính cả nguồn và đích thành 20 tín chỉ hoặc thu hai lần | Không mô hình hóa thay thế đăng ký; dữ liệu tài chính tách khỏi kết quả đổi | Sai: cộng thêm 3 tín chỉ đích vào 17. Đúng: đối chiếu 17 − 3 + 3 = 17 và một khoản phải thu 1.200.000 đồng trong ví dụ cùng mức phí |
| Cho đổi vì đã nộp phúc khảo hoặc dùng điều kiện khóa khác | Không kiểm chứng căn cứ có hiệu lực theo chương trình; cấp quyền đăng ký sai | Sai: đơn phúc khảo đồng nghĩa CTDL101 đã đạt. Đúng: dùng kết quả hiện hành hoặc quyết định phúc khảo/công nhận đã có hiệu lực cho CNTT-K2026 v1.0 tại thời điểm quyết định |
| Gọi mục danh sách chờ là đã đổi lớp, hoặc vẫn cho người ngoài lấy suất được giữ | Nhầm thứ tự chờ, giữ chỗ và đăng ký hiệu lực; phá quyền của người đang được mời | Sai: chờ là có đăng ký đích. Đúng: giữ nguồn khi chờ; tính giữ chỗ còn hiệu lực vào khả dụng; chỉ chuyển khi xác nhận hợp lệ theo WL1 |

## Bài thực hành

Các bài dưới đây độc lập; mỗi lần chạy khôi phục dữ kiện đầu vào của bài đó, không lấy sĩ số hoặc kết quả của bài trước sang bài sau. Các quy định Minh An vẫn là giả định học tập.

### Bài 1 — Đối chiếu một lần đổi thành công

Dùng bộ gốc mục 3: nguồn CSDL201-01 có 40/40 gồm A, đích CSDL201-02 có 39/40, không giữ chỗ hoặc danh sách chờ. A có 17 tín chỉ, khoản phải thu CSDL201 là 1.200.000 đồng, mọi điều kiện hợp lệ. Trong cửa sổ điều chỉnh, YC-A-101 của A được quyết định thành công trước yêu cầu đăng ký của B.

**Đầu ra:** Lập bảng sau hai yêu cầu gồm sĩ số nguồn/đích, trạng thái đăng ký của A, kết quả B, tín chỉ và khoản phải thu của A. Nêu hai bằng chứng để bác bỏ tình trạng “báo thành công nhưng A vẫn ở nguồn”.

### Bài 2 — Thua suất cuối và thử lại

Dùng dữ liệu độc lập sau, vẫn áp dụng ĐKHP-MA/2026.2, không dùng danh sách chờ; mọi sự kiện nằm trong cửa sổ điều chỉnh và không có biến động nào khác:

- Lớp đích có sức chứa 35, hiện có 34 đăng ký hiệu lực.
- A đang ở lớp nguồn X có 30/30, C đang ở lớp nguồn Y có 28/30.
- A và C đều đủ điều kiện, mỗi người hiện có 17 tín chỉ đã bao gồm học phần đang đổi.
- C nhận xác nhận đổi thành công trước.
- Yêu cầu đổi của A được quyết định sau khi C đã nhận suất cuối.
- Sau đó A gửi lại đúng mã yêu cầu cũ.
- Cuối cùng, một sinh viên khác rời lớp đích, tạo một suất mới.

Hãy xác định:

1. Sĩ số cuối ngay sau hai yêu cầu đổi của C và A.
2. Đăng ký có hiệu lực và số tín chỉ của A.
3. Kết quả khi A gửi lại đúng mã yêu cầu cũ.
4. A cần làm gì để thử nhận suất vừa trống.
5. Hai bằng chứng quan trọng nhất để kết luận A không bị mất lớp.

**Đầu ra:** Trả lời đủ năm ý trên, kèm lý do phân biệt gửi lặp mã cũ với xác nhận một lần thử mới.

### Bài 3 — Biên thời gian và căn cứ tiên quyết

Dùng ĐKHP-MA/2026.2, CNTT-K2026 v1.0 tại Minh An. Mỗi hàng sau là một ca mới: nguồn 40/40 gồm A, đích 39/40, không giữ chỗ, không cạnh tranh, không trùng lịch, A có 17 tín chỉ và khoản phải thu 1.200.000 đồng. Ngoài biến thể trong bảng, các điều kiện khác hợp lệ; điều kiện tiên quyết được xét lại khi đổi.

| Ca | Dữ kiện riêng |
|---|---|
| 3A | CTDL101 đã đạt; yêu cầu gửi 16:59 ngày 10/09/2026 nhưng quyết định đúng 17:00 cùng ngày, UTC+07:00 |
| 3B | Quyết định 16:00 ngày 09/09/2026; CTDL101 đang chưa đạt, mới nộp đơn phúc khảo, chưa có quyết định thay thế có hiệu lực |
| 3C | Quyết định 16:00 ngày 09/09/2026; không có lần thi CTDL101 nội bộ nhưng có quyết định công nhận tín chỉ tiên quyết được CNTT-K2026 v1.0 chấp nhận, hiệu lực từ 08:00 cùng ngày |

**Đầu ra:** Lập bảng ba ca: chấp nhận/từ chối, căn cứ, sĩ số nguồn/đích sau quyết định và đăng ký hiện tại của A. Giải thích vì sao không dùng thời điểm gửi, đơn phúc khảo hoặc yêu cầu tạo lần thi giả để thay căn cứ có hiệu lực.

### Bài 4 — Bộ tiêu chí cho suất giữ từ danh sách chờ

Áp dụng cả ĐKHP-MA/2026.2 và WL1. Ngày 09/09/2026, A đang ở nguồn CSDL201-01 có 40/40, có 17 tín chỉ, khoản phải thu 1.200.000 đồng và đã đồng ý vào danh sách chờ. Lúc 16:40, A nhận lời mời giữ một suất đích CSDL201-02 đến trước 16:50; đích có 39/40 đăng ký hiệu lực và một suất giữ cho A. A và B đều đủ điều kiện khác. Yêu cầu đăng ký của B được quyết định lúc 16:45 nhưng B không sở hữu suất giữ. Không có biến động nào khác.

Chạy hai biến thể độc lập từ dữ liệu trên: **4A**, A được quyết định xác nhận lời mời lúc 16:49:59; **4B**, A được quyết định xác nhận đúng 16:50, lời mời đã hết hạn và suất giữ được giải phóng. Không tự động thử đăng ký thường thay cho lời mời đã hết hạn. Sau kết quả của A, A gửi lại cùng mã xác nhận.

**Đầu ra:** Viết ít nhất sáu tiêu chí Given–When–Then bao phủ B, A, gửi lặp và học phí; lập bảng sĩ số/giữ chỗ/đăng ký A cho hai biến thể; viết thông báo tương ứng cho A. Phải chứng minh không đếm suất giữ và đăng ký đích của A thành hai suất.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án cho Bài 1–4</summary>

**Bài 1.** Nguồn còn 39/40, đích 40/40. DK-A-01 chuyển trạng thái đã chuyển lớp và A có đúng một đăng ký đích hiệu lực, vì A nhận suất cuối trước B; B bị từ chối hết chỗ. A vẫn 17 tín chỉ và khoản phải thu 1.200.000 đồng do thay hai lớp cùng học phần, cùng mức phí. Hai bằng chứng là hồ sơ đăng ký trước/sau liên kết cùng giao dịch đổi và danh sách lớp/lịch học hiện tại khớp lớp đích; chỉ ảnh thông báo thành công không chứng minh được nguồn đã rời hiệu lực.

**Bài 2.**

1. Đích là 35/35; nguồn X vẫn 30/30 vì A không đổi được; nguồn Y còn 27/30 vì C đã chuyển. Đây là mốc ngay sau hai yêu cầu, chưa tính sinh viên rời đích ở bước cuối.
2. A vẫn có đăng ký ở X và vẫn có 17 tín chỉ. Không có đăng ký đích hiệu lực do yêu cầu thất bại.
3. Trả lại kết quả từ chối cũ; không biến mã cũ thành một lần thử mới, kể cả sau khi có suất trống.
4. A tạo yêu cầu mới sau khi xác nhận lại lựa chọn. Yêu cầu được xét theo số chỗ và điều kiện ở lần quyết định mới; suất vừa trống chưa bảo đảm sẽ thuộc A.
5. Hồ sơ đăng ký nguồn của A vẫn có hiệu lực và danh sách đăng ký hiện tại/lịch học của A khớp với nguồn. Nên đối chiếu thêm sĩ số nguồn, học phí và nhật ký yêu cầu, vì một thông báo hết chỗ đơn lẻ không chứng minh A giữ được quyền học.

**Bài 3.**

| Ca | Kết quả và căn cứ | Sĩ số nguồn/đích | Đăng ký A |
|---|---|---|---|
| 3A | Từ chối hết hạn: thời điểm quyết định phải trước 17:00 ngày 10/09 | 40/40 và 39/40 | Giữ nguồn; gửi trước hạn không giữ quyền được quyết định sau hạn |
| 3B | Từ chối tiên quyết: kết quả đang có hiệu lực vẫn chưa đạt | 40/40 và 39/40 | Giữ nguồn; đơn phúc khảo chưa phải kết quả đạt |
| 3C | Chấp nhận: quyết định công nhận đã hiệu lực và được chương trình chấp nhận | 39/40 và 40/40 | Nguồn đã chuyển, đích hiệu lực; không cần tạo lần thi nội bộ giả |

Cả ba ca giữ tổng 17 tín chỉ và một khoản phải thu 1.200.000 đồng vì hai lớp cùng mức phí. Căn cứ phải gắn đúng chương trình và thời điểm quyết định; không phải mọi tín chỉ được công nhận đều mặc nhiên thay được mọi tiên quyết.

**Bài 4.** Một bộ tiêu chí chấp nhận đủ sáu ca có thể viết:

| Mã | Given | When | Then |
|---|---|---|---|
| WL-01 | Đích 39 đăng ký và một suất giữ còn hiệu lực cho A | Quyết định yêu cầu B lúc 16:45 | B bị từ chối không có suất khả dụng; không chiếm suất của A |
| WL-02 | Lời mời A còn hiệu lực, nguồn và học vụ hợp lệ | Quyết định 4A lúc 16:49:59 | A chuyển thành công, nguồn còn 39 đăng ký và đích có 40 đăng ký |
| WL-03 | A nhận suất theo lời mời | Chốt kết quả thành công 4A | Suất giữ chuyển thành đăng ký hiệu lực; đích có 40 đăng ký và 0 suất giữ, không phải 41 suất |
| WL-04 | Lời mời hết hạn ở 16:50 | Quyết định 4B đúng 16:50 | Từ chối lời mời hết hạn, giải phóng giữ chỗ; nguồn của A không đổi |
| WL-05 | Mã xác nhận đã có kết quả cuối ở 4A hoặc 4B | A gửi lại cùng mã và cùng ý định | Trả kết quả tương ứng đã chốt; không tạo đăng ký hay lần thử mới |
| WL-06 | Hai lớp cùng mức phí và cùng học phần | Đối chiếu sau từng biến thể | A vẫn 17 tín chỉ, khoản phải thu 1.200.000 đồng; không có phí đích phát sinh riêng vì chờ hoặc gửi lặp |

| Biến thể | Nguồn | Đích | Suất giữ cho A | Đăng ký hiện tại A |
|---|---|---|---|---|
| 4A | 39/40 | 40/40 | 0 | Đích; nguồn đã chuyển |
| 4B | 40/40 | 39/40 | 0 | Nguồn; không tự nhận suất vừa giải phóng |

Thông báo 4A: “Bạn đã đổi sang CSDL201-02. Xem kết quả theo mã xác nhận.” Thông báo 4B: “Lời mời đã hết hạn, chưa đổi lớp. Bạn vẫn ở CSDL201-01; hãy xem lựa chọn hiện có.” Cả hai dựa trên trạng thái hiện tại đã xác nhận. Ở 4B, còn chỗ sau giải phóng không làm lời mời cũ sống lại; muốn thử đăng ký thường cần ý định mới và xét lại điều kiện.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “còn một chỗ” lúc mở màn hình không phải bằng chứng sinh viên đã có quyền nhận suất đó?
2. Đổi lớp học phần khác với đăng ký học lại học phần và tạo lần thi ở điểm nào?
3. Khi hai yêu cầu dùng cùng một đăng ký nguồn, vì sao yêu cầu thua không được khôi phục nguồn về ảnh chụp ban đầu?
4. Điều gì cần được xác nhận trước khi thông báo “bạn vẫn ở lớp cũ” sau một yêu cầu bị từ chối?
5. Một mục chờ, một suất giữ chỗ và một đăng ký hiệu lực tác động đến khả dụng lớp như thế nào?
6. Vì sao cùng một sinh viên có thể đủ điều kiện theo chương trình khóa này nhưng không được dùng điều kiện của khóa khác để đổi lớp?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra 1–6</summary>

1. Đó là ảnh chụp khả dụng tại lúc xem, chưa phải cam kết giữ chỗ. Suất có thể được phân bổ hợp lệ cho yêu cầu khác trước quyết định của người xem; bằng chứng phải là kết quả quyết định và đăng ký/giữ chỗ có hiệu lực.
2. Đổi lớp thay nơi học của một học phần trong cùng kỳ theo chính sách, không xóa lịch sử học. Học lại là lần đăng ký học mới theo quyền học lại; lần thi là sự kiện đánh giá, không tự sinh chỉ vì thay lớp.
3. Yêu cầu khác có thể đã chuyển nguồn sang đích hợp lệ. Khôi phục ảnh cũ sẽ ghi đè kết quả thắng hoặc tạo đăng ký kép; yêu cầu thua chỉ được không gây tác động, không được hoàn tác giao dịch khác.
4. Phải tra cứu đăng ký hiện tại và biết chưa có giao dịch khác thay nguồn. Kết quả từ chối của yêu cầu này chỉ chứng minh nó không đổi được lớp, không chứng minh trạng thái cũ còn đúng sau mọi thao tác khác.
5. Mục chờ thông thường không chiếm suất. Suất giữ còn hiệu lực giảm khả dụng nhưng chưa là đăng ký; khi chuyển thành đăng ký phải bỏ giữ chỗ tương ứng để không tính hai lần. Đăng ký hiệu lực chiếm một suất theo mô hình của bài.
6. Điều kiện gắn với cơ sở, chương trình theo khóa, phiên bản chính sách và thời điểm áp dụng. Dùng quy định thuận lợi của khóa khác có thể bỏ qua tiên quyết hoặc quyền học lại đang ràng buộc chính hồ sơ sinh viên đó.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ cơ sở, kỳ học, chương trình theo khóa và phiên bản chính sách.
- [ ] Phân biệt học phần, lớp học phần, đăng ký nguồn, yêu cầu đổi và lần thi.
- [ ] Quy định rõ thời điểm quyết định, cửa sổ điều chỉnh và cách xác định người nhận suất cuối.
- [ ] Chạy cả ca người đổi thắng, người đổi thua và hai người cùng tranh một suất.
- [ ] Kiểm tra thất bại không làm mất đăng ký nguồn.
- [ ] Kiểm tra hai yêu cầu cùng dùng một nguồn không tạo hai đăng ký hiệu lực.
- [ ] Kiểm tra lịch sau thay thế, tiên quyết, học lại và bằng chứng có hiệu lực theo đúng chương trình.
- [ ] Đối chiếu sĩ số, giữ chỗ nếu có, tín chỉ, học phí và lịch học.
- [ ] Phân biệt hết chỗ, đang xử lý, mất phản hồi và kết quả cuối.
- [ ] Gửi lại cùng mã không tạo tác dụng mới; lần thử mới có định danh mới.
- [ ] Danh sách chờ chỉ hoạt động theo chính sách đã phê duyệt và sự đồng ý của sinh viên.
- [ ] Thu đủ bằng chứng trước/sau và thứ tự quyết định; không chỉ nghiệm thu thông báo giao diện.

Một luồng đổi lớp an toàn không hứa rằng sinh viên luôn giành được lớp mong muốn. Nó bảo đảm rằng **khi không giành được suất mới, sinh viên không mất quyền học đang có vì chính yêu cầu đổi thất bại đó**, và mọi bên đều tra cứu được kết quả có căn cứ.

## Tài liệu tham khảo

1. **Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học.** Tra cứu khung tổ chức đào tạo, đăng ký học tập và trách nhiệm ban hành quy định chi tiết của cơ sở đào tạo; khi áp dụng cần kiểm tra văn bản sửa đổi và quy chế đúng khóa. Cổng chính thức: [Bộ Giáo dục và Đào tạo](https://moet.gov.vn/).
2. **University of California, Berkeley, Office of the Registrar — Enrollment và Waitlists.** Tra cứu hướng dẫn chính thức về đăng ký lớp và danh sách chờ để đối chiếu cách phân biệt trạng thái chờ với đã ghi danh; không lấy thứ tự ưu tiên của trường này áp vào Minh An. Cổng chính thức: [Berkeley Registrar](https://registrar.berkeley.edu/).
3. **University of Wisconsin–Madison, Office of the Registrar — Course Search & Enroll, hướng dẫn Swap a class.** Tra cứu chức năng đổi lớp và hướng dẫn liên quan đến đăng ký/chờ để xây dựng câu hỏi nghiệm thu về điều kiện rời lớp cũ khi vào lớp mới. Cổng chính thức: [UW–Madison Registrar](https://registrar.wisc.edu/).

Các nguồn trên dùng để tra cứu và đối chiếu thuật ngữ, không phải căn cứ xác nhận ĐKHP-MA/2026.2 hoặc WL1 là quy định thật. Các ngưỡng, thứ tự nhận suất, thời hạn và mức phí trong bài chỉ thuộc tình huống giả định đã khai báo.

