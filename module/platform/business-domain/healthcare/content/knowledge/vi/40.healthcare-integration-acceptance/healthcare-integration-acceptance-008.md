# Nghiệm thu cấp thuốc một phần, trả thuốc và điều chỉnh viện phí

> **Trọng tâm bài học:** Thiết kế phiếu nghiệm thu trên giấy để mỗi nhận định về tập lưu trữ đều truy được về căn cứ được cấp và phạm vi được phép xem. **Nguyên tắc cốt lõi:** Chỉ xác nhận điều căn cứ thực sự hỗ trợ; giữ riêng điều chưa biết, vai trò kết luận và ý kiến của người nhận xét, không giải nghĩa các ký hiệu.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Chép lại đúng các dữ kiện về TH8, M8, LK7, CP1, CP2 và RT8, không bổ sung một quan hệ hay thứ tự chưa được cấp.
2. Lập một dòng truy vết cho mỗi nhận định, tách nguyên văn quan sát khỏi phần kết luận.
3. Phân biệt nhãn bìa bị thiếu, nhãn bìa không khớp và trường hợp chưa có đủ quyền xem để đối chiếu.
4. Thiết kế ma trận quyền xem và quyền ghi nhận xét cho bài tập lưu trữ trên giấy.
5. Kết luận riêng từng tiêu chí, thay vì dùng một chi tiết đúng để xác nhận toàn bộ tập giấy.

> **Giới hạn của bài:** Tiêu đề trên chỉ giữ vai trò nhãn chỉ mục của chương **Nghiệm thu liên thông**. Nội dung dưới đây chỉ bàn về nghiệm thu một tập tài liệu lưu trữ lịch sử trên giấy: truy vết căn cứ, đối chiếu nhãn bìa, quyền xem và ma trận nghiệm thu. Các ký hiệu đều hư cấu, không có nội hàm chuyên môn ngoài những dữ kiện được nêu. Bài không tái hiện hoặc hướng dẫn bất kỳ hoạt động nào có thể được liên tưởng từ tên chỉ mục.

## 1. Câu hỏi nghiệp vụ cần trả lời

Trong phạm vi **BUSINESS_DOMAIN_HEALTHCARE**, được mô tả là **Phân tích nghiệp vụ cơ sở y tế**, người phân tích cần biết giới hạn của một kết luận dựa trên hồ sơ. Một tập giấy có thể đọc rõ nhưng vẫn thiếu nhãn bìa. Một chuỗi xuất hiện cạnh chuỗi khác có thể được chép lại chính xác mà chưa chứng minh được quan hệ giữa chúng. Một thẻ xuất hiện ở hai vị trí cũng không mặc nhiên trở thành hai bản ghi khác nhau.

Câu hỏi của bài là: **Với phần giấy được phép xem và các dữ kiện đã cho, có thể xác nhận chính xác điều gì về cách mô tả tập lưu trữ?**

Sản phẩm học tập là một bảng đối chiếu bằng giấy. Bảng phải giúp một người đọc độc lập nhận ra:

- Căn cứ nào hỗ trợ từng nhận định.
- Điều nào đã quan sát được, điều nào còn thiếu và điều nào mâu thuẫn.
- Nhãn bìa nào có thể đối chiếu, nhãn nào chưa có căn cứ.
- Vai trò nào được xem phần tài liệu nào và được ghi kết luận ở mức nào.
- Những tiêu chí nào đủ căn cứ, những tiêu chí nào phải để ngỏ.

Không sử dụng suy đoán về ý nghĩa các ký hiệu để lấp chỗ trống.

## 2. Bộ dữ kiện đóng của tình huống

### 2.1. Những gì được cấp

Bài tập chỉ có các dữ kiện sau. Không có dữ liệu ẩn cần tự phục dựng.

| Thành phần | Dữ kiện được cấp | Giới hạn diễn giải |
|---|---|---|
| TH8 và LK7 | TH8 tách biệt với LK7 | Không gộp hai ký hiệu thành một mục, không chuyển căn cứ của mục này sang mục kia |
| TH8 và M8 | TH8–M8 là các ký hiệu không giải nghĩa, cùng xuất hiện trên một tờ nguồn | Chỉ xác nhận việc cùng tờ; dấu nối trong cách viết không biểu thị hướng hay quan hệ nghiệp vụ |
| CP1 | Có ghi nhận riêng về CP1 | Không dùng chữ số trong ký hiệu để suy ra vị trí trong một chuỗi |
| CP2 | Có ghi nhận riêng về CP2 | Không suy CP2 diễn ra sau CP1 hoặc CP1 là điều kiện của CP2 |
| RT8 | Một thẻ lưu trữ liên kết được thấy ở hai vị trí, nhãn ở hai vị trí giống hệt nhau | Vẫn chỉ là một thẻ được nhắc lại, không tạo bản ghi thứ hai |
| Đích liên kết của RT8 | Chưa được cung cấp | Không nối RT8 với TH8, M8, LK7, CP1, CP2 hay một đối tượng khác |
| Nhãn bìa cụ thể của từng phần giấy | Chưa được cung cấp | Không tự điền nhãn đúng dự kiến |
| Vị trí chi tiết trên tờ nguồn | Chưa được cung cấp | Không tự tạo số tờ, số ô hay tọa độ rồi coi đó là dữ kiện nguồn |
| Ý nghĩa trạng thái trên tài liệu | Không có định nghĩa được cấp | Không tự gán ý nghĩa hay suy ra việc gì đã xảy ra |

TH8, M8, LK7, CP1, CP2 và RT8 chỉ là những chuỗi ký tự dùng trong bài tập. Việc nhắc đến một chuỗi không xác lập bản chất của thứ mà chuỗi đó có thể đại diện.

### 2.2. Phân biệt ba lớp phát biểu

**Lớp dữ kiện được cấp:** Ví dụ, “TH8 và M8 cùng xuất hiện trên một tờ nguồn”. Đây là căn cứ được bài tập xác nhận.

**Lớp quan sát trên bản giấy được phép xem:** Ví dụ, người học có thể chép nhãn bìa đúng như thấy trên một biến thể bài tập được nêu rõ. Cần chỉ rõ bản giấy và phần đã xem; không coi một ô chưa được xem là ô trống.

**Lớp kết luận nghiệm thu:** Ví dụ, “nhận định rằng TH8 dẫn tới M8 không có căn cứ trong bộ dữ kiện”. Kết luận nói về mức độ chứng minh của nhận định, không giải nghĩa hai ký hiệu.

Giữ các lớp này riêng giúp người đọc nhận ra nguồn của một câu. Câu do người nhận xét viết không được trình bày như chữ vốn có trên tờ nguồn.

## 3. Thiết kế bảng truy vết trên giấy

### 3.1. Mỗi dòng chỉ chứa một nhận định có thể đối chiếu

Một dòng truy vết nên có các cột sau:

| Cột | Nội dung được ghi | Cách tránh suy diễn |
|---|---|---|
| Nhận định cần kiểm tra | Một câu ngắn, chỉ rõ phạm vi | Tách “cùng tờ” khỏi “có quan hệ” thành hai nhận định khác nhau |
| Căn cứ | Dữ kiện được cấp hoặc nguyên văn trên phần giấy được phép xem | Không thay bằng trí nhớ hay kiến thức bên ngoài |
| Vị trí căn cứ | Chỉ dẫn vị trí nếu thực sự đã được cấp hoặc nhìn thấy | Thiếu thì ghi rõ chưa được cấp, không đặt vị trí giả |
| Phạm vi được xem | Phần giấy mà vai trò có quyền xem trong bài tập | Không nói đã kiểm tra phần nằm ngoài phạm vi đó |
| Kết luận theo tiêu chí | Nêu nhận định được hỗ trợ, còn thiếu căn cứ hay mâu thuẫn với căn cứ nào | Không dùng kết luận này làm trạng thái của tài liệu nguồn |
| Giới hạn | Điều chưa thể kết luận | Giữ nguyên phần chưa biết |

Tất cả cột trên là thiết kế của **phiếu nhận xét học tập**, không phải một bản mô tả bổ sung cho tài liệu lịch sử.

### 3.2. Bảng truy vết mẫu từ đúng bộ dữ kiện

| Nhận định cần kiểm tra | Căn cứ hiện có | Kết luận giới hạn |
|---|---|---|
| TH8 và LK7 được phân biệt trong bản mô tả | Dữ kiện yêu cầu tách TH8 khỏi LK7 | Bản mô tả giữ hai mục riêng là phù hợp với dữ kiện |
| TH8 và M8 cùng tờ nguồn | Dữ kiện đã cấp trực tiếp | Có căn cứ cho đúng nhận định cùng tờ |
| TH8 tạo ra M8 | Không có căn cứ về việc tạo ra | Không đủ căn cứ; bỏ nhận định này khỏi phần được xác nhận |
| CP1 và CP2 có các ghi nhận riêng | Dữ kiện đã cấp trực tiếp | Có căn cứ cho việc thể hiện riêng từng ghi nhận |
| CP1 có trước CP2 | Không có thông tin thứ tự | Không đủ căn cứ để xác lập thứ tự |
| RT8 có hai lần xuất hiện với nhãn giống hệt | Dữ kiện đã cấp trực tiếp | Có căn cứ cho hai lần xuất hiện của cùng một thẻ |
| Hai lần xuất hiện RT8 là hai bản ghi khác nhau | Mâu thuẫn với dữ kiện một thẻ được nhắc lại | Không chấp nhận nhận định này |
| RT8 liên kết tới một ký hiệu cụ thể trong bảng | Đích liên kết chưa được cấp | Để ngỏ đích, không vẽ thêm quan hệ |
| Bìa của TH8 đã được đối chiếu đầy đủ | Nhãn bìa cụ thể chưa được cấp | Chưa đủ căn cứ để xác nhận đối chiếu bìa |

Không cần biến bảng thành một câu chuyện liền mạch. Trong bài tập này, những phần không nối được với nhau phải tiếp tục được trình bày độc lập.

### 3.3. Căn cứ nguồn và dấu vết nhận xét

Cần phân biệt:

- **Nguồn được nhận xét:** Những gì có trên tờ giấy hoặc đã được bộ dữ kiện xác nhận.
- **Phiếu nhận xét:** Những gì người học ghi về độ khớp và giới hạn của nguồn.

Một ghi chú như “chưa có đích của RT8 trong dữ kiện được cấp” thuộc phiếu nhận xét. Không chép ghi chú đó vào phần nguyên văn nguồn, không thay nhãn RT8 và không làm cho người đọc tưởng rằng nguồn vốn có lời giải thích ấy.

Tư duy truy nguyên nguồn gốc có cơ sở tham khảo từ W3C PROV: mô hình này mô tả thông tin về nguồn gốc của dữ liệu và phân biệt các thành phần, thuộc tính, quan hệ. Bài chỉ vận dụng nguyên tắc phải nêu căn cứ cho phát biểu; không xây dựng mô hình kỹ thuật và không khẳng định tập giấy tuân thủ chuẩn PROV. [W3C, PROV-DM](https://www.w3.org/TR/prov-dm/)

### 3.4. Sơ đồ ánh xạ căn cứ trên phiếu giấy

Sơ đồ sau chỉ nhóm các căn cứ có thể được dẫn trên phiếu nhận xét. Các đường nối không có hướng biểu thị sự hiện diện trong cùng bộ dữ kiện, không biểu thị thứ tự, hành động hay đích liên kết của bất kỳ ký hiệu nào.

```mermaid
flowchart LR
    P["Phiếu nhận xét trên giấy"] --- D["Bộ dữ kiện được cấp"]
    P --- Q["Phạm vi căn cứ được phép xem"]
    P --- G["Giới hạn của kết luận"]
    D --- T["TH8 tách biệt với LK7"]
    D --- M["TH8 và M8 cùng một tờ nguồn"]
    D --- C1["Ghi nhận riêng về CP1"]
    D --- C2["Ghi nhận riêng về CP2"]
    D --- R["Một thẻ RT8: hai lần xuất hiện, nhãn giống hệt"]
    G --- U["Nhãn bìa cụ thể chưa được cấp"]
    G --- V["Đích của RT8 chưa được cấp"]
```

Hai ô ghi CP1, CP2 chỉ là hai mô tả riêng trong bộ dữ kiện. Ô RT8 thể hiện đúng một thẻ được nhắc lại; sơ đồ không tạo thêm bản ghi và không nối thẻ này tới một đích giả định.

## 4. Đối chiếu nhãn bìa: thiếu, lệch và chưa biết

### 4.1. Hai vế phải có căn cứ riêng

Một kết luận “nhãn bìa khớp” cần có cả hai vế:

- Nhãn bìa thực sự quan sát được trên phần giấy được phép xem.
- Căn cứ xác định nhãn đối chiếu cho đúng phần giấy đó.

Trong bộ dữ kiện gốc của bài, nhãn bìa cụ thể chưa được cung cấp. Vì vậy, không thể tuyên bố rằng mọi nhãn đều đúng. TH8 và LK7 được yêu cầu tách biệt, nhưng yêu cầu tách biệt này không tự cấp nguyên văn nhãn bìa của từng phần.

### 4.2. Cách ghi nhận từng trường hợp

| Tình huống của bài tập | Có thể ghi điều gì? | Không được ghi điều gì? |
|---|---|---|
| Phần bìa được phép xem không có nhãn tại vùng được bài tập chỉ rõ là vùng nhãn | “Không thấy nhãn tại vùng đã được chỉ rõ và đã quan sát” | Không tự điền nhãn dự kiến hoặc khẳng định nội dung bên trong không tồn tại |
| Có nhãn bìa và có căn cứ đối chiếu, hai nhãn không khớp | Chép riêng từng nhãn và ghi căn cứ của mỗi nhãn | Không thay nhãn nguồn để làm cho hai vế giống nhau |
| Có nhãn nhưng chưa có căn cứ đối chiếu | Ghi nguyên văn nhãn nhìn thấy và phần căn cứ còn thiếu | Không kết luận nhãn đúng hay sai |
| Phần bìa chưa nằm trong quyền xem | Ghi rằng chưa được đối chiếu trong phạm vi quyền hiện có | Không ghi “bìa trống” hoặc “không có nhãn” |
| Hai vị trí của RT8 có nhãn giống hệt theo dữ kiện | Ghi đúng tính nhất quán của hai lần xuất hiện của một thẻ | Không lấy sự giống nhau ấy để suy ra đích liên kết |

Không gộp “chưa được xem” với “đã xem nhưng thiếu”. Hai câu này mô tả hai giới hạn bằng chứng khác nhau.

### 4.3. Khi bìa và căn cứ đối chiếu lệch nhau

Trên phiếu nhận xét, giữ riêng: nguyên văn ở bìa, nguyên văn của căn cứ đối chiếu, phạm vi được xem và lý do chưa thể xác nhận độ khớp. Không chọn một vế làm chân lý chỉ vì vế đó nhìn rõ hơn hoặc có hình thức trình bày đẹp hơn.

Nếu chưa biết vế nào đáng tin cậy, kết luận chỉ nên là “có sai khác giữa hai phần đã đối chiếu”. Việc phát hiện sai khác không trao quyền giải nghĩa ký hiệu, đổi nhãn hay viết lại tài liệu nguồn.

## 5. Ma trận quyền cho buổi nhận xét bằng giấy

Các vai trò dưới đây chỉ là **quy ước lớp học được đề xuất**, không mô tả nhân sự hay quyền thực tế của một cơ sở. Phạm vi giấy cụ thể cần được ghi trên phiếu giao bài trước khi thực hiện nhận xét. Quyền chưa được nêu không được tự xem là đã có.

| Vai trò lớp học | Xem giấy trong phạm vi được giao | Ghi nhận xét trên phiếu riêng | Đối chiếu độc lập | Ghi kết luận nghiệm thu của bài tập | Viết đè hoặc bổ sung lên nguồn |
|---|---|---|---|---|---|
| Người đọc căn cứ | Có, đúng phần được chỉ định | Có | Không được tự nhận là người đối chiếu độc lập cho chính nhận xét của mình | Không | Không |
| Người đối chiếu | Có, đúng phần được chỉ định | Có | Có, với nhận xét do vai trò khác lập | Không | Không |
| Người kết luận | Có, đúng phần được chỉ định | Có | Không thay thế phần đối chiếu độc lập | Có, theo từng tiêu chí và căn cứ được phép xem | Không |
| Người quan sát buổi học | Chỉ xem phần được cho phép rõ ràng | Chỉ ghi chú cá nhân trong phạm vi cho phép | Không | Không | Không |

Ma trận quyền phải giúp phân biệt **được nhìn thấy căn cứ** và **được phát biểu kết luận của buổi học**. Việc được xem một tờ không tự trao quyền kết luận về những tờ khác.

Nếu căn cứ cần cho một tiêu chí nằm ngoài phạm vi được xem, phiếu chỉ ghi giới hạn đó. Không dùng quyền của vai trò khác như thể đó là quyền của mình. Một người đối chiếu cũng không được xác nhận nội dung mà họ chỉ nghe kể lại là “đã đối chiếu trực tiếp”.

### 5.1. Điều kiện về căn cứ, thẩm quyền và giám sát của giảng viên

Các điều kiện sau cùng ràng buộc một kết luận, không thay thế cho nhau và không xác lập thứ tự giữa các ký hiệu trong tình huống.

| Điều kiện | Dấu vết cần có trên phiếu học tập | Giới hạn khi chưa đáp ứng |
|---|---|---|
| Căn cứ đúng nhận định | Dẫn đúng dữ kiện hoặc phần giấy được xem; tách lời nguồn khỏi ý kiến | Không lấy nhận xét khác làm bằng chứng thay cho nguồn |
| Quyền xem đúng phạm vi | Phạm vi trên phiếu giao bài khớp với phần được dẫn | Kết luận chỉ trong phần có quyền xem; phần khác được để ngỏ |
| Vai trò có quyền kết luận | Vai trò được giao rõ quyền ghi kết luận của buổi học | Ý kiến của người chỉ được ghi nhận xét không trở thành kết luận nghiệm thu |
| Đối chiếu độc lập | Ghi nhận của vai trò đối chiếu khác người lập nhận xét, trong cùng phạm vi căn cứ | Không tự xác nhận tính độc lập của chính nhận xét mình |
| Giảng viên giám sát giới hạn | Nhận xét của giảng viên nêu phạm vi bài, điểm thiếu căn cứ và xung đột vai trò nếu có | Sự đồng ý của giảng viên không tạo ra nhãn bìa, đích RT8 hay thông tin nguồn còn thiếu |

Giảng viên chịu trách nhiệm làm rõ quy ước lớp học, phạm vi giấy được phép xem và sự phân vai trên phiếu giao bài. Nếu phân vai chưa rõ, phiếu nhận xét giữ nguyên phần đã có căn cứ nhưng chưa coi đó là kết luận được giao quyền. Nếu một nhận xét vượt dữ kiện, phần giám sát ghi rõ giới hạn ấy thay vì hợp thức hóa suy đoán. Mọi ý kiến bổ sung vẫn nằm trên phiếu riêng; nguồn không bị viết đè.

## 6. Ma trận nghiệm thu có giới hạn

### 6.1. Nguyên tắc đặt tiêu chí

Tiêu chí phải đủ hẹp để người khác đối chiếu trên cùng bộ dữ kiện. Một tiêu chí hợp lệ không yêu cầu người đọc đoán ý nghĩa của ký hiệu.

Ba cách diễn đạt kết luận dùng trên phiếu nhận xét là:

- **Đủ căn cứ cho tiêu chí này:** Căn cứ được cấp hoặc được phép xem hỗ trợ đúng phát biểu đang xét.
- **Chưa đủ căn cứ cho tiêu chí này:** Thiếu thông tin đối chiếu hoặc chưa có quyền xem phần cần thiết.
- **Có mâu thuẫn với tiêu chí này:** Nêu rõ câu nào trên bản nhận xét trái với dữ kiện nào.

Đây là lời kết luận của bài tập, không phải các trạng thái có sẵn trong hồ sơ. Không dùng chúng để gán nghĩa cho bất kỳ ký hiệu trạng thái nào khác.

### 6.2. Ma trận đề xuất

| Tiêu chí | Căn cứ tối thiểu | Dấu hiệu bản nhận xét phù hợp | Dấu hiệu phải để ngỏ hoặc nêu mâu thuẫn |
|---|---|---|---|
| Tách TH8 và LK7 | Dữ kiện tách biệt | Hai mục được mô tả riêng, căn cứ không bị dùng thay nhau | Gộp hai mục hoặc dùng căn cứ LK7 để xác nhận TH8 |
| Mô tả TH8–M8 | Dữ kiện cùng tờ nguồn | Chỉ ghi cùng xuất hiện trên một tờ | Thêm hướng, ý nghĩa hay quan hệ chưa được cấp |
| Ghi nhận CP1 | Dữ kiện riêng về CP1 | Có nhận xét độc lập cho CP1 | Bỏ CP1 vì cho rằng CP2 thay thế nó |
| Ghi nhận CP2 | Dữ kiện riêng về CP2 | Có nhận xét độc lập cho CP2 | Bắt CP2 phụ thuộc CP1 chỉ vì cách đánh số |
| Không suy thứ tự CP1/CP2 | Không có dữ kiện thứ tự | Nêu rõ chưa xác định thứ tự | Sắp thành trước/sau và coi đó là sự kiện lịch sử |
| Bảo toàn mô tả RT8 | Một thẻ, hai lần xuất hiện, nhãn giống hệt | Giữ một thẻ với hai lần xuất hiện được ghi rõ | Tách thành hai bản ghi hoặc tự thêm đích |
| Đối chiếu nhãn bìa | Nhãn quan sát được, căn cứ đối chiếu và quyền xem | Nêu đúng hai vế cùng phạm vi | Thiếu một vế nhưng vẫn kết luận khớp |
| Minh bạch quyền | Phiếu giao phạm vi và ma trận quyền lớp học | Kết luận không vượt phần được xem và vai trò được giao | Nhận đã kiểm tra phần không được xem |
| Truy vết nhận xét | Nhận định, căn cứ, giới hạn | Mỗi nhận định có căn cứ cụ thể hoặc ghi thiếu căn cứ | Dùng lời kết luận làm căn cứ cho chính nó |

Ma trận không cho phép kết luận toàn bộ tập lưu trữ đã được nghiệm thu chỉ vì các mục TH8–M8 và RT8 được mô tả đúng. Nhãn bìa, phạm vi được xem và các thông tin còn thiếu phải giữ nguyên giới hạn của chúng.

## 7. Sản phẩm mẫu: Ví dụ nhận xét trọn phạm vi được cấp

### 7.1. Bản nhận xét cần đánh giá

Một người học viết:

> TH8 được trình bày riêng với LK7. TH8 và M8 cùng một tờ nguồn. CP1 có trước CP2. RT8 được thấy ở hai vị trí có nhãn giống hệt, vì thế đây là hai bản ghi khác nhau. Toàn bộ nhãn bìa đã khớp.

Không có tài liệu bổ sung ngoài bộ dữ kiện ở mục 2. Bản nhận xét trên là văn bản học tập để đánh giá, không phải lời xác nhận của nguồn.

### 7.2. Đối chiếu từng nhận định

| Câu trong bản nhận xét | Đánh giá theo căn cứ | Cách ghi lại trong phiếu nhận xét |
|---|---|---|
| TH8 riêng với LK7 | Phù hợp với dữ kiện tách biệt | Giữ nguyên phạm vi câu này |
| TH8 và M8 cùng tờ | Phù hợp với dữ kiện được cấp | Chỉ xác nhận việc cùng tờ |
| CP1 có trước CP2 | Không có căn cứ về thứ tự | Ghi CP1 và CP2 riêng; thứ tự chưa được cung cấp |
| Hai lần xuất hiện RT8 là hai bản ghi | Mâu thuẫn với dữ kiện một thẻ | Ghi một thẻ RT8 có hai lần xuất hiện với nhãn giống hệt |
| Mọi nhãn bìa đều khớp | Chưa có các nhãn và căn cứ đối chiếu cụ thể | Để ngỏ tiêu chí đối chiếu nhãn bìa |

Một câu viết lại đủ chặt chẽ là:

> Dữ kiện được cấp phân biệt TH8 với LK7 và cho biết TH8 cùng M8 trên một tờ nguồn. CP1, CP2 có các ghi nhận riêng; chưa có căn cứ xác định thứ tự. RT8 là một thẻ lưu trữ liên kết có hai lần xuất hiện với nhãn giống hệt nhau; đích liên kết chưa được cung cấp. Chưa đủ căn cứ đối chiếu các nhãn bìa cụ thể.

Đoạn này không chứng minh rằng người học đã nhìn tận mắt mọi tờ giấy. Nó chỉ tóm tắt đúng bộ dữ kiện được cấp. Nếu phiếu cần khẳng định một quan sát trực tiếp, người học còn phải ghi đúng phạm vi giấy thực sự được phép xem.

### 7.3. Các biến thể nhãn bìa độc lập

Những biến thể sau chỉ phục vụ đối chiếu trên giấy trong lớp học. Chúng không bổ sung dữ kiện cho tình huống gốc và không được cộng gộp thành lịch sử của TH8.

- **Biến thể thiếu nhãn:** Đề bài phụ nói rõ một vùng nhãn trên bìa được phép xem để trống. Người học ghi thiếu nhãn tại đúng vùng đó, không tự điền bằng một ký hiệu từ phần khác.
- **Biến thể nhãn không khớp:** Đề bài phụ cấp cả nhãn bìa và nhãn đối chiếu của cùng phần giấy, đồng thời cho biết chúng khác nhau. Người học ghi riêng hai vế và xác định sai khác; không tự chọn vế để sửa nguồn.
- **Biến thể giới hạn quyền:** Đề bài phụ chưa cho phép xem bìa. Người học ghi chưa đối chiếu được trong phạm vi hiện tại, không gọi đó là bìa thiếu nhãn.

Trong cả ba biến thể, TH8 vẫn tách biệt với LK7; việc cùng tờ của TH8–M8, tính độc lập của các ghi nhận CP1/CP2 và đặc điểm một thẻ RT8 không thay đổi. Không dùng biến thể nhãn để suy thêm quan hệ giữa các ký hiệu.

### 7.4. Phiếu nghiệm thu học tập hoàn chỉnh

**Quy ước riêng cho ví dụ:** Giảng viên giao bộ dữ kiện tại mục 2 làm căn cứ trên giấy, không cung cấp thêm tờ nguồn để quan sát trực tiếp. Người đọc căn cứ, người đối chiếu và người kết luận là các vai trò lớp học khác nhau theo mục 5; giảng viên giám sát giới hạn bài. Quy ước này chỉ áp dụng cho phiếu ví dụ, không bổ sung thông tin vào tập lưu trữ.

**Phạm vi phiếu:** Nhận xét độ phù hợp của bản mô tả tại mục 7.1 với dữ kiện được cấp. Không xác nhận đã xem trực tiếp nguồn, không xác nhận toàn bộ tập lưu trữ. **Vị trí chi tiết trên tờ nguồn:** Chưa được cấp; các dẫn chiếu dưới đây chỉ là mục của bài học.

| Nhận định/tiêu chí | Căn cứ truy vết | Kết luận ghi trên phiếu | Giới hạn còn giữ |
|---|---|---|---|
| TH8 được trình bày riêng với LK7 | Mục 2.1, dòng TH8 và LK7 | Đủ căn cứ cho tiêu chí tách biệt | Không chuyển căn cứ giữa hai mục |
| TH8 và M8 cùng tờ nguồn | Mục 2.1, dòng TH8 và M8 | Đủ căn cứ cho đúng việc cùng tờ | Không xác lập hướng hay ý nghĩa |
| CP1 được ghi nhận riêng | Mục 2.1, dòng CP1 | Đủ căn cứ cho ghi nhận riêng CP1 | Không biết thứ tự |
| CP2 được ghi nhận riêng | Mục 2.1, dòng CP2 | Đủ căn cứ cho ghi nhận riêng CP2 | Không biết thứ tự |
| Nhận định CP1 có trước CP2 | Không có dữ kiện thứ tự trong mục 2.1 | Chưa đủ căn cứ; không đưa vào phần được xác nhận | Không thay bằng một thứ tự ngược lại |
| RT8 là hai bản ghi khác nhau | Mục 2.1 xác nhận một thẻ có hai lần xuất hiện với nhãn giống hệt | Nhận định có mâu thuẫn với dữ kiện; phiếu giữ đúng một thẻ RT8 | Hai lần xuất hiện không làm tăng số thẻ |
| Xác định đích liên kết của RT8 | Mục 2.1, dòng đích liên kết | Chưa đủ căn cứ | Đích vẫn chưa xác định, không tự gắn vào mục khác |
| Tất cả nhãn bìa đều khớp | Mục 2.1 chưa cấp nhãn cụ thể hay căn cứ đối chiếu | Chưa đủ căn cứ | Không đồng nghĩa với đã thấy nhãn thiếu hoặc sai |

**Dấu vết phân vai của phiếu ví dụ:** Người đọc ghi các dòng căn cứ từ bộ dữ kiện được giao, không nhận đã quan sát trực tiếp nguồn. Người đối chiếu độc lập nhận xét rằng các dòng kết luận trên khớp với giới hạn dữ kiện. Người kết luận chỉ xác nhận độ phù hợp của bản nhận xét trong phạm vi này. Giảng viên ghi rõ rằng tiêu chí nhãn bìa và đích RT8 còn để ngỏ; sự đầy đủ về hình thức của phiếu không làm các tiêu chí ấy đủ căn cứ. Đây là nội dung minh họa của sản phẩm học tập, không phải chữ ký hay bằng chứng về một buổi học thực tế.

**Kết luận cuối phiếu:** Bản nhận xét giữ được các dữ kiện tách TH8/LK7, cùng tờ TH8–M8 và ghi nhận riêng CP1, CP2. Nhận định thứ tự chưa có căn cứ; nhận định hai bản ghi RT8 trái dữ kiện một thẻ có hai lần xuất hiện nhãn giống hệt. Chưa đủ căn cứ xác nhận nhãn bìa hoặc đích RT8. Không có kết luận bao trùm rằng toàn bộ tập lưu trữ đã được nghiệm thu.

### 7.5. Tiêu chí chấp nhận của sản phẩm giấy

| Với dữ kiện/phạm vi này | Khi đánh giá bản nhận xét | Kết quả phải thể hiện |
|---|---|---|
| TH8 tách LK7 và TH8 cùng M8 trên một tờ | Xem cách tác giả nhóm căn cứ | Hai mục TH8/LK7 vẫn riêng; việc cùng tờ không bị viết thành quan hệ có hướng |
| Chỉ có ghi nhận riêng CP1, CP2 | Xem câu nói về thứ tự | Không chấp nhận thứ tự nào như một dữ kiện đã biết; vẫn giữ cả hai ghi nhận riêng |
| Một thẻ RT8 được nhắc ở hai vị trí giống nhãn | Xem mô tả thẻ và liên kết | Chỉ một thẻ, hai lần xuất hiện; đích chưa được cấp vẫn để ngỏ |
| Không có nhãn bìa cụ thể và không có thêm quyền xem nguồn | Xem nhận xét về nhãn bìa | Ghi chưa đủ căn cứ, không ghi đã khớp, bị thiếu hoặc sai |
| Có căn cứ cho một tiêu chí nhưng vai trò chỉ được ghi nhận xét | Xem mức kết luận trên phiếu | Ý kiến được giới hạn theo vai trò, không tự thành kết luận nghiệm thu |

### 7.6. Vì sao chọn thiết kế này?

1. **Tách nhận định thành từng dòng:** Một câu đúng về TH8–M8 không che được câu sai về RT8. Người đối chiếu thấy ngay căn cứ của mỗi kết luận.
2. **Tách căn cứ, nhận xét và giới hạn:** Nguồn không bị thêm lời giải thích; thông tin chưa biết tiếp tục hiện rõ thay vì bị thay bằng một câu chuyện suy đoán.
3. **Tách đủ căn cứ khỏi đủ thẩm quyền:** Có thể đọc đúng dữ kiện nhưng chưa có quyền ghi kết luận. Dấu vết phân vai và giám sát giúp phát hiện trường hợp này mà không đổi nội dung nguồn.
4. **Nêu ngoại lệ nhãn bìa thành biến thể riêng:** Thiếu nhãn ở vùng được xem, hai nhãn lệch và chưa được xem bìa có nguyên nhân khác nhau. Giảng viên đánh giá đúng giới hạn từng biến thể, không cộng chúng vào dữ kiện gốc.

## Lỗi thường gặp và cách sửa

| Lỗi | Vì sao làm sai lệch chứng cứ? | Cách viết chính xác hơn |
|---|---|---|
| Kể lại các ký hiệu thành một chuỗi sự việc | Tự thêm hoạt động và thứ tự chưa có nguồn | Liệt kê độc lập từng dữ kiện được cấp |
| Dùng dấu nối TH8–M8 như một mũi tên | Biến việc cùng tờ thành một quan hệ có hướng | Viết bằng lời “cùng xuất hiện trên một tờ nguồn” |
| Dựa vào số 1, số 2 để xếp CP1/CP2 | Đánh đồng cấu trúc ký hiệu với thứ tự | Giữ từng ghi nhận riêng; nêu thứ tự chưa được cấp |
| Tách hai lần thấy RT8 thành hai bản ghi | Trái dữ kiện một thẻ được nhắc lại | Ghi cùng một thẻ xuất hiện ở hai vị trí có nhãn giống hệt |
| Gắn RT8 với một mục gần nó trong bài | Khoảng cách trình bày không cung cấp đích liên kết | Để ngỏ đích của RT8 |
| Ghi “không có” cho phần chưa được xem | Nhầm giới hạn quyền với thuộc tính của nguồn | Ghi rõ chưa được xem hoặc chưa được cấp căn cứ |
| Dùng một tiêu chí đúng để xác nhận toàn bộ | Che khuất những tiêu chí còn thiếu căn cứ | Kết luận riêng từng dòng của ma trận |
| Sửa nhãn nguồn ngay trên tờ giấy | Làm lẫn tài liệu gốc với ý kiến người nhận xét | Giữ nguồn nguyên vẹn, ghi sai khác trên phiếu riêng |

## Bài thực hành

### Bài A. Tách nhận định khỏi suy đoán

Dựa duy nhất vào mục 2, hãy đánh dấu mỗi câu là có căn cứ, chưa đủ căn cứ hoặc mâu thuẫn với dữ kiện. Với mỗi câu, viết một dòng giải thích.

1. TH8 và M8 cùng xuất hiện trên một tờ nguồn.
2. TH8 và LK7 có thể dùng chung một mục nhận xét vì đều là ký hiệu.
3. CP2 phải được đặt sau CP1 trong lịch sử được mô tả.
4. Hai lần xuất hiện của RT8 có nhãn giống hệt nhau.
5. RT8 có đích là M8.
6. Tất cả nhãn bìa đã được đối chiếu đầy đủ.

### Bài B. Lập phiếu quyền và căn cứ

Một vai trò lớp học được xem phần giấy có ghi nhận CP1 nhưng chưa được giao quyền xem phần có ghi nhận CP2. Vai trò này được ghi nhận xét, không được ghi kết luận nghiệm thu của buổi học.

Hãy viết một dòng phù hợp về phạm vi đã xem, một dòng về giới hạn chưa xem và một dòng về giới hạn quyền kết luận. Không suy thứ tự giữa CP1 và CP2.

### Bài C. Thiết kế tiêu chí nhãn bìa

Viết một tiêu chí cần đủ cả nhãn bìa quan sát được lẫn căn cứ đối chiếu. Nêu ba cách diễn đạt kết quả tương ứng với: thiếu nhãn ở vùng đã xem; có hai vế nhưng lệch nhau; chưa được phép xem bìa. Không tự đặt nhãn cụ thể cho TH8 hoặc LK7.

### Bài D. Tổng hợp căn cứ và xung đột vai trò

Một biến thể lớp học độc lập cho phép xem vùng nhãn của một bìa giả định và căn cứ đối chiếu tương ứng; đề xác nhận hai nhãn nguyên văn khác nhau. Người lập nhận xét đồng thời tự nhận là người đối chiếu độc lập cho chính ý kiến đó. Phiếu giao bài chỉ cho vai trò này quyền ghi nhận xét, không cho quyền kết luận. Không có dữ kiện mới về TH8, LK7, M8, CP1, CP2 hoặc RT8.

Viết một phiếu ngắn có bốn phần: căn cứ về sai khác nhãn; giới hạn vai trò; chỗ thiếu đối chiếu độc lập; nội dung giảng viên cần làm rõ về phạm vi và phân vai. Kết luận phải giữ nguyên sai khác, không chọn nhãn nào đúng và không gán biến thể này cho các ký hiệu gốc.

<details>
<summary>Đáp án gợi ý Bài A–D</summary>

- **Bài A:** Câu 1 có căn cứ vì đề xác nhận TH8 và M8 cùng tờ nguồn. Câu 2 mâu thuẫn vì đề yêu cầu tách TH8 khỏi LK7. Câu 3 chưa đủ căn cứ vì ghi nhận riêng CP1, CP2 không cung cấp thứ tự. Câu 4 có căn cứ vì đề xác nhận hai lần xuất hiện của RT8 có nhãn giống hệt. Câu 5 chưa đủ căn cứ vì đích RT8 chưa được cấp. Câu 6 chưa đủ căn cứ vì chưa có nhãn bìa cụ thể và căn cứ đối chiếu. Không suy thứ tự ngược lại hoặc tự điền thông tin còn thiếu.
- **Bài B:** Có thể ghi “đã xem phần được giao có ghi nhận CP1”; “phần có ghi nhận CP2 chưa nằm trong quyền xem được giao”; “ý kiến này chỉ là nhận xét theo phạm vi, không phải kết luận nghiệm thu của buổi học”. Không nói CP2 thiếu chỉ vì chưa được xem.
- **Bài C:** Tiêu chí mẫu: “Chỉ xác nhận nhãn khớp khi nhãn bìa quan sát tại vùng được phép xem trùng nguyên văn với căn cứ đối chiếu đã được cấp cho đúng phần giấy”. Ba kết quả mẫu là “không thấy nhãn tại vùng được chỉ rõ và đã xem”; “hai vế có sai khác, chưa chọn vế đúng”; “chưa đối chiếu bìa do chưa có quyền xem”. Cách tách này giữ đúng nguyên nhân của giới hạn; một câu “không đạt” chung sẽ che mất sự khác nhau giữa căn cứ thiếu, căn cứ lệch và phạm vi quyền.

- **Bài D:** Phiếu ghi hai vế nhãn do đề biến thể cấp không khớp, nhưng chưa có căn cứ chọn vế đúng. Người lập chỉ có quyền nhận xét, chưa có quyền ghi kết luận nghiệm thu. Việc tự đối chiếu không đáp ứng tính độc lập; giảng viên cần làm rõ phân vai và phạm vi của biến thể, giữ tiêu chí đó chưa đủ điều kiện về đối chiếu/quyền kết luận. Sai khác nằm trên phiếu riêng, không sửa nguồn và không gán cho TH8 hoặc ký hiệu nào trong tình huống gốc.

</details>

## Câu hỏi tự kiểm tra

1. Điều gì phân biệt dữ kiện được cấp với một quan sát trực tiếp trên giấy?
2. Vì sao cùng tờ nguồn không chứng minh TH8 có quan hệ có hướng với M8?
3. Một thẻ RT8 được nhắc hai lần có làm rõ đích liên kết hay không? Vì sao?
4. Vì sao nhận định đúng vẫn có thể chưa đủ điều kiện thành kết luận nghiệm thu của buổi học?
5. Nếu chỉ một tiêu chí còn thiếu căn cứ, có thể dùng các tiêu chí đã đủ để kết luận toàn bộ không?
6. Nhận xét của giảng viên có thay được nhãn bìa chưa được cấp hay không? Vì sao?

<details>
<summary>Đáp án gợi ý câu hỏi 1–6</summary>

1. **Dữ kiện được cấp** là điều đề xác nhận; **quan sát trực tiếp** đòi hỏi đã thực sự nhìn phần giấy được phép xem. Trích đúng đề không cho phép nói đã quan sát nguồn, vì hai loại căn cứ có phạm vi khác nhau.
2. Cùng tờ chỉ là đặc điểm hiện diện được cấp. Một quan hệ có hướng cần căn cứ riêng; khoảng cách, dấu nối hoặc cách đặt cạnh nhau không cung cấp căn cứ ấy.
3. Không. Hai lần xuất hiện có nhãn giống hệt vẫn chỉ nói về một thẻ RT8, trong khi đích liên kết chưa được cung cấp. Tính nhất quán của nhãn không thay thế thông tin về đích.
4. Vai trò có thể chỉ được quyền đọc hoặc ghi nhận xét. Kết luận còn bị ràng buộc bởi quyền xem, quyền kết luận và đối chiếu độc lập theo quy ước lớp học, nên đúng nội dung không tự tạo thẩm quyền.
5. Không. Mỗi tiêu chí phải có căn cứ riêng; gộp kết luận sẽ làm mất phần còn chưa được chứng minh. Phiếu chỉ xác nhận các tiêu chí đủ căn cứ và giữ rõ phần để ngỏ.
6. Không. Giảng viên giám sát phạm vi và phân vai của bài học; nhận xét của giảng viên không phải nhãn vốn có trên nguồn. Thông tin chưa được cấp vẫn phải ghi là chưa có căn cứ.

</details>

## Checklist nghiệm thu

- [ ] Giữ nguyên TH8 và LK7 thành hai mục riêng, không dùng căn cứ thay nhau.
- [ ] Mô tả TH8–M8 đúng là cùng tờ nguồn, không thêm quan hệ có hướng.
- [ ] Giữ ghi nhận riêng về CP1 và riêng về CP2, không suy thứ tự hay điều kiện giữa chúng.
- [ ] Mô tả đúng một thẻ RT8 có hai lần xuất hiện với nhãn giống hệt, không thành hai bản ghi.
- [ ] Để nguyên đích liên kết RT8 chưa xác định, không suy từ vị trí trình bày.
- [ ] Mỗi nhận định có dòng căn cứ và giới hạn; không tự tạo vị trí chi tiết trên tờ nguồn.
- [ ] Phân biệt dữ kiện đề cấp, quan sát được phép và ý kiến trên phiếu riêng.
- [ ] Chỉ kết luận nhãn bìa khi có cả nhãn quan sát, căn cứ đối chiếu và quyền xem tương ứng.
- [ ] Phân biệt thiếu nhãn tại vùng đã xem, hai nhãn lệch, thiếu căn cứ đối chiếu và chưa có quyền xem.
- [ ] Ghi rõ quyền nhận xét, quyền kết luận, tính độc lập của đối chiếu và giới hạn giám sát của giảng viên.
- [ ] Không dùng sự đầy đủ của phiếu hoặc một tiêu chí đúng để xác nhận toàn bộ tập lưu trữ.
- [ ] Giữ mọi biến thể lớp học tách dữ kiện gốc và giữ nguồn nguyên vẹn, chỉ ghi trên phiếu riêng.

## Tài liệu tham khảo

- [W3C, PROV-DM: The PROV Data Model](https://www.w3.org/TR/prov-dm/), Recommendation ngày 30-04-2013. Tham khảo khái niệm nguồn gốc và sự phân biệt giữa thuộc tính với quan hệ; không dùng tài liệu này làm bằng chứng về các ký hiệu của tình huống.
- [W3C, PROV Model Primer](https://www.w3.org/TR/prov-primer/), Working Group Note ngày 30-04-2013. Tài liệu nhập môn về cách biểu đạt nguồn gốc thông tin. Bảng truy vết và ma trận quyền trong bài là quy ước học tập của bài này, không phải quy định do W3C ban hành.
- [W3C, PROV-Overview: An Overview of the PROV Family of Documents](https://www.w3.org/TR/prov-overview/), Working Group Note ngày 30-04-2013. Dùng để nhận biết phạm vi các tài liệu về truy nguyên và phân biệt tài liệu tổng quan với đặc tả; không áp các quan hệ trong chuẩn vào ký hiệu chưa được giải nghĩa của bài.

Các nguồn tham khảo không bổ sung đích liên kết của RT8, không định nghĩa ý nghĩa các ký hiệu và không xác nhận các nhãn bìa còn thiếu. Giới hạn của dữ kiện vẫn phải được bảo toàn khi viết kết luận.
