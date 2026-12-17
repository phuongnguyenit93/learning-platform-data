# Điểm trung bình tích lũy theo chương trình

> **Trọng tâm bài học:** Xác lập đúng tập kết quả học phần và trọng số để tính điểm trung bình tích lũy cho một hồ sơ theo học chương trình cụ thể. **Nguyên tắc cốt lõi:** Chốt cơ sở đào tạo, khóa tuyển sinh, phiên bản chương trình, chính sách và thời điểm dữ liệu trước khi tính; không đồng nhất tín chỉ hoàn thành với tín chỉ tính điểm.

## Mục tiêu học tập

- Phân biệt điểm trung bình kỳ học, điểm tích lũy theo chương trình và tín chỉ hoàn thành bằng các dòng kết quả cụ thể.
- Xác định kết quả được chọn hoặc bị loại theo chương trình áp dụng cho khóa, trạng thái chính thức và quy tắc học lại.
- Tính đúng tử số, mẫu số và giá trị công bố, kể cả điểm không đạt, tín chỉ công nhận không kèm điểm và mẫu số bằng không.
- Thiết kế bảng giải trình cho mỗi lần tính, truy được đến lần đăng ký, kết quả chính thức và căn cứ công nhận.
- Kiểm chứng tác động của phúc khảo và thay đổi chính sách đối với số hiện hành và ảnh chụp đã dùng ra quyết định.

## 1. Phạm vi nghiệp vụ

Điểm trung bình tích lũy theo chương trình là kết quả tổng hợp các điểm học phần được chấp nhận để tính trung bình cho **một người học trong một chương trình cụ thể**, tại một thời điểm và theo một phiên bản quy định học vụ xác định.

Trong quản lý đào tạo từ tuyển sinh đến xét tốt nghiệp, chỉ số này có thể được dùng để theo dõi tiến độ học tập, đánh giá tình trạng học vụ hoặc làm một đầu vào xét tốt nghiệp. Mỗi mục đích có thể có phạm vi dữ liệu và cách xử lý riêng. Vì vậy, không nên hiểu “điểm trung bình tích lũy của sinh viên” là một con số duy nhất dùng được cho mọi hồ sơ.

Bài học tập trung vào các câu hỏi nghiệp vụ:

- Kết quả học tập nào thuộc phạm vi chương trình đang xét?
- Một học phần có nhiều lần học thì chọn kết quả nào?
- Tín chỉ nào đi vào mẫu số, tín chỉ nào chỉ được công nhận hoàn thành?
- Khi điểm, chương trình hoặc chính sách thay đổi thì kết quả tích lũy được cập nhật ra sao?
- Làm thế nào giải thích lại được con số đã dùng cho một quyết định học vụ?

Các mã chương trình, học phần và chính sách dưới đây là **tình huống minh họa tự xây dựng**, không phải quy định áp dụng chung cho các cơ sở đào tạo. Khi triển khai thực tế, phải đối chiếu quy chế và quyết định đang có hiệu lực của cơ sở đào tạo liên quan.

## 2. Những khái niệm không được gộp chung

| Khái niệm | Ý nghĩa trong bài toán tích lũy | Ví dụ |
|---|---|---|
| Chương trình đào tạo | Phạm vi yêu cầu đào tạo mà người học theo học | CT-A, phiên bản 2026 |
| Hồ sơ theo học chương trình | Quan hệ của một người học với chương trình, khóa tuyển sinh, phiên bản chương trình và chính sách áp dụng | SV-021 theo CT-A/2026 |
| Học phần | Đơn vị kiến thức trong danh mục đào tạo | Cơ sở dữ liệu |
| Lớp học phần | Lần mở giảng dạy cụ thể của học phần | CSDL-L02, học kỳ 1 năm học giả định |
| Kỳ học | Khoảng tổ chức hoạt động đào tạo | Học kỳ 1, học kỳ hè |
| Lần đăng ký | Việc người học đăng ký một lớp học phần, kèm diễn biến rút, hủy hoặc hoàn thành | Đăng ký CSDL-L02 để học cải thiện |
| Lần thi | Một sự kiện đánh giá thuộc một lần học theo quy định | Thi kết thúc học phần lần đầu, thi lại |
| Kết quả học phần chính thức | Kết quả đã được tổng hợp, duyệt và đủ điều kiện sử dụng | Điểm học phần 3,5 trên thang 4 |
| Đơn vị tích lũy trong chương trình | Vị trí được ghi nhận để đáp ứng một yêu cầu của chương trình | Học phần bắt buộc hoặc lựa chọn trong nhóm tự chọn |

Một lần đăng ký có thể có nhiều kết quả thành phần hoặc nhiều lần thi. Các dữ liệu đó phải được xử lý thành kết quả học phần theo quy định trước khi đi vào phép tính tích lũy. Không cộng mỗi lần thi thành một dòng học phần mới.

Một học phần cũng có thể xuất hiện qua nhiều lần đăng ký. Chọn kết quả đại diện là một quyết định nghiệp vụ khác với việc tổng hợp điểm của các lần thi trong cùng một lần học.

### Ba số đo cần phân biệt

1. **Điểm trung bình kỳ học:** tổng hợp kết quả thuộc phạm vi một kỳ học theo quy định tương ứng.
2. **Điểm trung bình tích lũy theo chương trình:** tổng hợp các kết quả được chọn cho chương trình qua nhiều kỳ học.
3. **Số tín chỉ tích lũy hoặc được công nhận:** lượng tín chỉ đáp ứng điều kiện hoàn thành theo quy định.

Tín chỉ của học phần không đạt có thể vẫn nằm trong mẫu số tính trung bình, nhưng không làm tăng tín chỉ đã hoàn thành. Ngược lại, học phần đạt theo hình thức Đạt/Không đạt hoặc kết quả được công nhận không kèm điểm có thể làm tăng tín chỉ hoàn thành mà không tham gia tính trung bình.

## 3. “Theo chương trình” quyết định điều gì?

### 3.1. Không lấy toàn bộ bảng điểm rồi tính chung

Một người học có thể:

- Học một chương trình chính và một chương trình thứ hai.
- Chuyển chương trình hoặc chuyển ngành.
- Học thêm học phần ngoài yêu cầu tốt nghiệp.
- Có kết quả được công nhận từ cơ sở đào tạo khác.
- Theo phiên bản chương trình cũ nhưng học một học phần thay thế thuộc danh mục mới.

Vì vậy, đầu vào của phép tính phải được xác định từ **hồ sơ theo học chương trình**, không chỉ từ mã người học.

Một kết quả có thể được chấp nhận ở CT-A nhưng không thuộc CT-B. Cùng một kết quả cũng có thể được sử dụng cho cả hai chương trình nếu có quy định công nhận phù hợp; mỗi chương trình vẫn phải tính trên phạm vi riêng. Không gộp hai chương trình thành một bảng tích lũy duy nhất.

### 3.2. Phiên bản chương trình khác phiên bản chính sách

Cần nhận diện riêng:

- **Phiên bản chương trình:** quy định cấu trúc yêu cầu, danh mục học phần, nhóm tự chọn, quan hệ thay thế hoặc tương đương.
- **Phiên bản chính sách học vụ:** quy định thang điểm, lựa chọn lần học, xử lý điểm đặc biệt, công nhận điểm và làm tròn.
- **Quyết định áp dụng cho hồ sơ:** xác định người học thuộc phiên bản nào, có điều khoản chuyển tiếp hoặc ngoại lệ được phê duyệt hay không.

Không mặc định rằng người học vào khóa mới phải dùng mọi chính sách mới nhất đang lưu trên hệ thống. Phạm vi áp dụng có thể phụ thuộc khóa tuyển sinh, thời điểm học, cơ sở trực thuộc hoặc điều khoản chuyển tiếp.

### 3.3. Học phần tự chọn và phần vượt yêu cầu

Nếu chương trình yêu cầu chọn một số học phần trong một nhóm, phải làm rõ:

- Tất cả học phần đã học trong nhóm đều tính trung bình, hay chỉ một tập được chọn?
- Phần vượt yêu cầu có được tính không?
- Ai được phép xác nhận tập học phần đáp ứng yêu cầu?
- Việc thay đổi lựa chọn có ảnh hưởng hồi tố đến kết quả tích lũy không?

Không tự động lấy các học phần có điểm cao nhất để tối ưu điểm trung bình, trừ khi chính sách cho phép cách chọn đó.

### 3.4. Tương đương và thay thế không có nghĩa là cộng thêm

Một học phần cũ và học phần thay thế có thể cùng đáp ứng một yêu cầu chương trình. Nếu coi chúng là hai học phần độc lập để tích lũy, người học có thể bị cộng trùng tín chỉ hoặc tính lặp điểm.

Cần tách hai việc:

- **Phân bổ kết quả vào yêu cầu chương trình:** kết quả dùng để hoàn thành yêu cầu nào.
- **Xác định đơn vị tính trung bình:** kết quả nào được đưa vào tử số, mẫu số và với trọng số bao nhiêu.

Không suy trọng số chỉ từ mã học phần hoặc từ số tín chỉ của lớp mở gần nhất. Trọng số phải theo quy định áp dụng, đặc biệt khi kết quả chuyển đổi có số tín chỉ gốc khác số tín chỉ được công nhận.

## 4. Công thức và điều kiện sử dụng

Giả sử chính sách sử dụng trung bình có trọng số tín chỉ:

```text
Gọi S là tập kết quả được chọn để tính trung bình cho chương trình.

Tổng điểm có trọng số P = Σ(c_i × g_i), với i thuộc S
Tổng tín chỉ tính trung bình C = Σ(c_i), với i thuộc S

Điểm trung bình tích lũy G = P / C, nếu C > 0
```

Trong đó:

- `g_i`: điểm số đã chuyển về đúng thang điểm của phép tính.
- `c_i`: số tín chỉ được phép dùng làm trọng số cho kết quả đó.
- `S`: tập đã qua kiểm tra phạm vi chương trình, trạng thái kết quả, lựa chọn lần học và loại trừ trùng lặp.

Phần khó nhất thường là xác định `S`, `g_i` và `c_i`, không phải phép chia.

### Những điều không nên làm

- Không lấy trung bình cộng đơn giản của các điểm học phần có số tín chỉ khác nhau.
- Không lấy trung bình cộng các điểm trung bình kỳ đã làm tròn.
- Không nhân điểm trung bình kỳ với tín chỉ đã đạt nếu mẫu số của kỳ là tín chỉ được tính điểm.
- Không trộn điểm thang 10 và thang 4 trong cùng một phép cộng.
- Không chuyển thang 10 sang thang 4 bằng phép chia cơ học nếu cơ sở đào tạo dùng bảng quy đổi.
- Không nhập điểm 0 thay cho trạng thái “chưa có điểm”.

Nếu `C = 0`, kết quả là **chưa có điểm trung bình đủ điều kiện tính**, không phải điểm 0. Một người học có thể đã được công nhận tín chỉ nhưng vẫn chưa có học phần nào được đưa vào phép tính điểm.

## 5. Xác lập tập kết quả được tính

Quá trình nên đi theo thứ tự có thể giải thích được:

```mermaid
flowchart TD
    A["Hồ sơ theo học tại cơ sở đào tạo và khóa"] --> B["Chốt phiên bản chương trình và chính sách"]
    B --> C["Lấy kết quả chính thức và quyết định công nhận tại T"]
    C --> D["Ánh xạ kết quả vào yêu cầu chương trình"]
    D --> E["Chọn lần học và loại trùng theo chính sách"]
    E --> F{"Phân loại đóng góp"}
    F -->|Tính điểm| G["Cộng điểm có trọng số P và tín chỉ C"]
    F -->|Chỉ công nhận tín chỉ| H["Cộng tín chỉ hoàn thành, không cộng C"]
    F -->|Chờ hoặc ngoài phạm vi| I["Lưu lý do không tính"]
    G --> J{"C lớn hơn 0?"}
    J -->|Có| K["Tính P chia C và làm tròn công bố"]
    J -->|Không| M["Ghi chưa có điểm trung bình đủ điều kiện tính"]
    K --> L["Lưu ảnh chụp và bảng giải trình"]
    M --> L
    H --> L
    I --> L
```

Các nhánh đều được tổng hợp vào cùng một lần tính sau khi phân loại hết dữ liệu đầu vào; không công bố kết quả chỉ vì vừa xử lý xong một dòng. Tín chỉ hoàn thành của các học phần tính điểm đạt cũng được cộng riêng, không chỉ đến từ nhánh công nhận không kèm điểm.

### 5.1. Chọn kết quả trong nhiều lần đăng ký

Các cơ sở đào tạo có thể sử dụng những cách xử lý khác nhau, chẳng hạn chọn lần học gần nhất, chọn điểm cao nhất, giữ toàn bộ lần học hoặc có quy tắc riêng cho học lại và cải thiện. Không được tự suy cách chọn từ tên “học lại”.

Một quy tắc hoàn chỉnh phải trả lời:

- Chọn theo ngày học, kỳ học, lần đăng ký hay ngày kết quả được chốt?
- Kết quả mới phải ở trạng thái nào mới thay thế kết quả cũ?
- Lần học bị hủy hoặc rút có tham gia chọn không?
- Học cải thiện nhưng điểm thấp hơn có thay điểm trước không?
- Kết quả chưa hoàn tất có làm mất kết quả chính thức trước đó không?
- Học phần tương đương hoặc thay thế có nằm trong cùng nhóm xét lặp không?

Nếu chính sách giữ toàn bộ lần học trong điểm trung bình, số tín chỉ tính trung bình có thể lớn hơn số tín chỉ hoàn thành chương trình. Đây không nhất thiết là lỗi; phải đối chiếu đúng chính sách.

### 5.2. Phân loại trạng thái kết quả

| Trường hợp | Câu hỏi nghiệp vụ trước khi tính |
|---|---|
| Điểm số chính thức, đạt | Có thuộc chương trình và có được chọn trong nhóm lần học không? |
| Điểm số chính thức, không đạt | Có phải đưa tín chỉ vào mẫu số và điểm vào tử số không? |
| Chưa nhập hoặc chưa chốt điểm | Có được phép dùng hay phải chờ? Không đồng nhất với điểm 0 |
| Điểm tạm do thiếu đánh giá | Giữ trạng thái chờ đến khi nào, có quy định chuyển trạng thái không? |
| Rút học phần | Rút đúng hạn và rút sau hạn có cùng cách xử lý không? |
| Hủy đăng ký | Có làm phát sinh kết quả học tập hay chỉ là lịch sử đăng ký? |
| Đạt/Không đạt | Có công nhận tín chỉ nhưng loại khỏi phép tính trung bình không? |
| Miễn học hoặc công nhận kết quả | Chỉ công nhận tín chỉ hay công nhận cả điểm? |
| Điểm đang phúc khảo | Dùng điểm chính thức hiện hành hay tạm dừng theo quyết định có thẩm quyền? |

Đơn yêu cầu phúc khảo không tự tạo ra một điểm mới. Chỉ thay đổi phép tính khi kết quả hoặc quyết định có hiệu lực theo đúng quy trình.

### 5.3. Công nhận kết quả ngoài cơ sở đào tạo

Một kết quả chuyển đến cần có quyết định công nhận, phạm vi chương trình, đơn vị được công nhận và cách xử lý điểm. Không dùng trực tiếp mọi điểm xuất hiện trên bảng điểm nguồn.

Cần phân biệt:

- **Công nhận tín chỉ không kèm điểm tính trung bình.**
- **Công nhận tín chỉ và điểm sau quy đổi theo chính sách.**
- **Công nhận một phần yêu cầu:** có thể cần học bổ sung, không mặc nhiên coi là hoàn thành toàn bộ học phần đích.

Ví dụ, một học phần nguồn có 4 tín chỉ được công nhận thành một đơn vị 3 tín chỉ ở chương trình đích. Trọng số tính điểm không tự động là 4 hay 3; phải dựa vào quy định và quyết định công nhận. Bài toán cần lưu được căn cứ lựa chọn, thay vì chỉ lưu con số cuối cùng.

## 6. Sản phẩm mẫu: một hồ sơ, nhiều loại tín chỉ

### 6.1. Chính sách giả định

Cơ sở đào tạo giả định E áp dụng chính sách **E-ACAD-2026-v1** cho hồ sơ SV-021, **khóa tuyển sinh 2026**, trong **CT-A/2026** theo quyết định áp dụng của cơ sở E. Tại ngày chốt báo cáo T:

1. Điểm tính trung bình sử dụng thang 4.
2. Với các học phần có điểm số trong ví dụ, điểm từ 1,0 trở lên là đạt.
3. Trong cùng một nhóm học phần xét lặp, chọn lần học gần nhất có kết quả chính thức và được phép thay thế. Lần đăng ký mới chưa có kết quả không thay thế lần chính thức trước đó.
4. Điểm không đạt chính thức vẫn tính vào trung bình; tín chỉ đó chưa được coi là hoàn thành.
5. Học phần Đạt/Không đạt và công nhận tín chỉ không kèm điểm được loại khỏi phép tính trung bình.
6. Học phần ngoài phạm vi CT-A không tham gia tích lũy của CT-A.
7. Các tín chỉ nêu trong bảng đã là trọng số được chấp nhận cho chương trình. Không có chuyển đổi trọng số bổ sung.
8. Lưu tổng điểm và tổng tín chỉ với độ chính xác đầy đủ; hiển thị trung bình bằng hai chữ số thập phân, làm tròn nửa lên. Nếu cần xét ngưỡng trong tình huống này thì dùng tỷ số chưa làm tròn, không dùng số hiển thị.
9. Bảng dưới đây bao quát toàn bộ dữ liệu cần xét tại T; không có lựa chọn tự chọn chưa được giải quyết.

Đây là bộ giả định riêng cho ví dụ, không phải mô tả quy chế của một trường có thật.

### 6.2. Kết quả sau khi áp dụng phạm vi chương trình

| Học phần hoặc đơn vị công nhận | Tín chỉ | Kết quả tại T | Tính trung bình CT-A? | Tín chỉ hoàn thành CT-A |
|---|---:|---|---|---:|
| Toán cơ sở | 3 | Điểm chính thức 3,0 | Có | 3 |
| Cơ sở dữ liệu | 3 | Lần cũ 1,0; lần mới chính thức 3,5 | Có, chỉ chọn 3,5 | 3 |
| Lập trình | 4 | Điểm chính thức 2,5 | Có | 4 |
| Tiếng Anh | 2 | Đạt, không có điểm số | Không | 2 |
| Thống kê | 3 | Điểm chính thức 0,0, không đạt | Có | 0 |
| Kỹ năng giao tiếp | 2 | Điểm chính thức 4,0, ngoài CT-A | Không | 0 |
| Phân tích dữ liệu | 3 | Chưa có kết quả chính thức | Không, đang chờ | 0 |
| Đơn vị công nhận TC-01 | 2 | Được công nhận tín chỉ, không kèm điểm | Không | 2 |

Dòng Cơ sở dữ liệu đại diện cho hai lần đăng ký nhưng chỉ tạo một đóng góp tính trung bình trong chính sách này. Không cộng thêm lần cũ chỉ vì nó còn xuất hiện trong lịch sử bảng điểm.

### 6.3. Tính từng thành phần

| Kết quả được chọn | Tín chỉ tính trung bình | Điểm thang 4 | Điểm có trọng số |
|---|---:|---:|---:|
| Toán cơ sở | 3 | 3,0 | 9,0 |
| Cơ sở dữ liệu, lần mới | 3 | 3,5 | 10,5 |
| Lập trình | 4 | 2,5 | 10,0 |
| Thống kê | 3 | 0,0 | 0,0 |
| **Tổng** | **13** | | **29,5** |

```text
G = 29,5 / 13 ≈ 2,269230769
Giá trị hiển thị: 2,27 / 4
```

Đồng thời:

```text
Tín chỉ hoàn thành CT-A = 3 + 3 + 4 + 2 + 2 = 14
Tín chỉ tính trung bình CT-A = 3 + 3 + 4 + 3 = 13
```

Hai con số 14 và 13 khác nhau là đúng theo giả định. Tiếng Anh và TC-01 làm tăng tín chỉ hoàn thành nhưng không tăng mẫu số. Thống kê làm tăng mẫu số nhưng chưa làm tăng tín chỉ hoàn thành.

Con số 14 chỉ mô tả phần tín chỉ được hoàn thành trong hồ sơ ví dụ. Nó không chứng minh người học đủ điều kiện tốt nghiệp vì còn phải xét cấu trúc yêu cầu và các điều kiện khác của chương trình.

### 6.4. Kiểm tra các cách tính sai dễ gặp

| Cách tính | Kết quả | Vì sao sai trong tình huống này? |
|---|---:|---|
| Bỏ Thống kê vì không đạt | 29,5 / 10 = 2,95 | Loại sai 3 tín chỉ phải có trong mẫu số |
| Tính cả lần cũ Cơ sở dữ liệu | 32,5 / 16 = 2,03125 | Cộng lặp kết quả đã bị thay thế |
| Cho Tiếng Anh và TC-01 điểm 0 | 29,5 / 17 ≈ 1,74 | Biến tín chỉ không tính điểm thành điểm không đạt |
| Lấy 14 tín chỉ hoàn thành làm mẫu số | 29,5 / 14 ≈ 2,11 | Dùng sai khái niệm tín chỉ |
| Tính đúng phạm vi và lựa chọn | 29,5 / 13 ≈ 2,27 | Phù hợp bộ giả định |

Việc đưa Kỹ năng giao tiếp vào CT-A cũng sai, dù điểm 4,0 có làm kết quả trông tốt hơn. Phạm vi chương trình phải được xác định trước khi xem tác động lên điểm trung bình.

### 6.5. Nếu người học đồng thời theo CT-B

Giả sử một hồ sơ CT-B riêng có đúng hai kết quả số đủ điều kiện tại T:

- Toán cơ sở: 3 tín chỉ, điểm 3,0, được công nhận cho CT-B.
- Kỹ năng giao tiếp: 2 tín chỉ, điểm 4,0, thuộc CT-B.

Các kết quả khác trong bảng CT-A không được ánh xạ vào CT-B ở tình huống này.

```text
G_CT-B = (3 × 3,0 + 2 × 4,0) / (3 + 2)
       = 17 / 5
       = 3,40
```

SV-021 có thể đồng thời có điểm tích lũy CT-A là 2,27 và CT-B là 3,40. Không có mâu thuẫn vì hai con số trả lời hai phạm vi chương trình khác nhau. Việc một kết quả được sử dụng ở cả hai hồ sơ phải có căn cứ công nhận, không phải hành vi sao chép mặc định.

### 6.6. Bộ quy tắc và biên bản kết quả đầu-cuối

Bảng quyết định sau vận hành cùng quy tắc chọn lần học tại mục 6.1: xét căn cứ phạm vi và hiệu lực trước, rồi mới phân loại điểm. Mỗi kết quả bị thay thế vẫn có dòng giải trình nhưng không đóng góp lần thứ hai.

| Điều kiện sau kiểm tra phạm vi, hiệu lực và lần học | Đóng góp vào P | Đóng góp vào C | Tín chỉ hoàn thành | Lý do cần lưu |
|---|---:|---:|---:|---|
| Ngoài CT-A hoặc bị thay thế | 0 | 0 | 0 | Ngoài phạm vi hoặc mã kết quả được chọn thay thế |
| Trong CT-A nhưng chưa chính thức | 0 | 0 | 0 | Chờ phê duyệt, chưa đủ điều kiện dùng |
| Kết quả số được chọn, đạt | c × g | c | c | Kết quả chính thức và nhóm yêu cầu tương ứng |
| Kết quả số được chọn, không đạt | c × g | c | 0 | Không đạt nhưng vẫn tham gia trung bình theo v1 |
| Đạt/Không đạt đã đạt hoặc công nhận tín chỉ không kèm điểm | 0 | 0 | c | Căn cứ đạt hoặc quyết định công nhận, không gán g = 0 |

Trong bảng này, c là tín chỉ đã được chấp nhận tại mục 6.1; không suy rộng sang trường hợp công nhận có trọng số khác. Đầu ra hoàn chỉnh của lần tính mẫu gồm biên bản dưới đây và bảng chi tiết tại mục 6.2–6.3:

| Thuộc tính biên bản | Giá trị mẫu |
|---|---|
| Mã lần tính | E-SV021-CTA-T-01 |
| Đối tượng và phạm vi | SV-021; cơ sở E; khóa 2026; CT-A/2026 |
| Căn cứ áp dụng | E-ACAD-2026-v1 và quyết định áp dụng cho hồ sơ |
| Mốc dữ liệu | T; ảnh chụp kết quả đã có hiệu lực tại T |
| Kết quả được chọn tính điểm | Toán cơ sở; Cơ sở dữ liệu lần mới; Lập trình; Thống kê |
| Tổng P / tổng C | 29,5 / 13 |
| Giá trị công bố | 2,27 trên thang 4; làm tròn nửa lên hai chữ số |
| Tín chỉ hoàn thành | 14; tách biệt với 13 tín chỉ tính điểm |
| Loại trừ có giải thích | CSDL lần cũ bị thay thế; Tiếng Anh và TC-01 chỉ tính tín chỉ; Kỹ năng giao tiếp ngoài CT-A; Phân tích dữ liệu chưa chính thức |
| Trạng thái nghiệp vụ | Kết quả tại T; chưa kết luận tốt nghiệp hoặc tự ban hành quyết định học vụ |

Các tiêu chí chấp nhận của sản phẩm mẫu:

1. **Given** hồ sơ E/khóa 2026/CT-A/2026 và dữ liệu tại T, **When** tính theo v1, **Then** xuất P = 29,5; C = 13; điểm 2,27; tín chỉ hoàn thành 14, cùng lý do chọn/loại từng kết quả.
2. **Given** đã đăng ký học lại Thống kê nhưng chưa có kết quả mới chính thức, **When** tính lại mà dữ liệu khác không đổi, **Then** vẫn giữ điểm 0,0 hiện hành trong mẫu số; không tăng tín chỉ vì đăng ký hoặc vì phát sinh thêm một lần thi.
3. **Given** SV-021 chỉ nộp đơn phúc khảo, **When** chưa có quyết định điều chỉnh có hiệu lực, **Then** không tự đổi số hiện hành. Khi Thống kê được điều chỉnh chính thức thành 2,0 và được phép cập nhật, đầu ra mới là P = 35,5; C = 13; điểm 2,73; tín chỉ hoàn thành 17, như mục 7.2.
4. **Given** một hồ sơ chỉ có tín chỉ không kèm điểm, **When** C = 0, **Then** công bố trạng thái chưa có điểm trung bình đủ điều kiện tính, không xuất 0,00 và không chia cho 0.

Ba lựa chọn thiết kế quan trọng:

- **Chốt phạm vi trước phép cộng:** cùng SV-021 nhưng CT-A và CT-B khác tập đầu vào; nhờ vậy điểm Kỹ năng giao tiếp không vô tình nâng điểm CT-A.
- **Tách hai sổ tín chỉ:** giữ C để tính điểm và tín chỉ hoàn thành để theo dõi yêu cầu; điểm không đạt và công nhận không kèm điểm không bị diễn giải sai.
- **Lưu nguồn và ảnh chụp thay vì chỉ ghi đè số cuối:** giúp kiểm toán lần chọn CSDL, giải trình phúc khảo và đối chiếu quyết định đã dùng dữ liệu tại T mà không xóa lịch sử.

Điều kiện tiên quyết, trùng lịch, tranh suất cuối và danh sách chờ thuộc quyết định đăng ký lớp học phần theo chương trình áp dụng cho khóa. Dù đã qua các kiểm tra đó, việc có chỗ học hoặc được chuyển từ danh sách chờ không phải kết quả học phần chính thức và không tự tạo đóng góp tính điểm. Phép tính tích lũy tiếp nhận kết quả đã được hợp thức hóa ở nghiệp vụ đào tạo, không thay thế các kiểm tra đăng ký này.

## 7. Thời điểm chốt, thay đổi điểm và tính lại

### 7.1. Một con số cần có mốc thời gian

Câu “điểm tích lũy là 2,27” chưa đủ cho kiểm tra nghiệp vụ. Cần biết:

- Tính cho hồ sơ theo học chương trình nào?
- Dữ liệu được chốt đến thời điểm nào?
- Phiên bản chương trình và chính sách nào được áp dụng?
- Điểm đang hiển thị là số hiện hành hay số đã khóa cho một đợt xét?

Một kết quả được nhập trước T nhưng chỉ được duyệt sau T có thể chưa được dùng trong ảnh chụp tại T, tùy chính sách hiệu lực. Cần phân biệt ngày học, ngày thi, ngày nhập, ngày duyệt và ngày có hiệu lực, thay vì dùng một cột ngày cho mọi mục đích.

### 7.2. Ví dụ điều chỉnh một điểm

Sau T, kết quả Thống kê được điều chỉnh chính thức từ 0,0 thành 2,0. Giả sử quyết định cho phép cập nhật hồ sơ tích lũy hiện hành và không thay đổi các điều kiện khác:

```text
Tổng điểm mới = 29,5 - (3 × 0,0) + (3 × 2,0)
             = 35,5

Tổng tín chỉ tính trung bình vẫn là 13.
G mới = 35,5 / 13 ≈ 2,730769231
Hiển thị: 2,73 / 4

Tín chỉ hoàn thành mới = 14 + 3 = 17.
```

Mẫu số không tăng trong lần điều chỉnh này, vì 3 tín chỉ Thống kê đã có trong phép tính trước. Chỉ tử số và trạng thái hoàn thành thay đổi.

Không sửa trực tiếp số 2,27 thành 2,73 mà bỏ qua căn cứ điều chỉnh. Hệ thống cần giữ liên hệ giữa kết quả nguồn mới, người phê duyệt, phạm vi ảnh hưởng và lần tính mới.

### 7.3. Kết quả hiện hành khác quyết định đã ban hành

Nếu điểm 2,27 đã dùng cho một đợt xét học vụ tại T, điều chỉnh sau T không tự động hủy hoặc sửa quyết định đã ban hành. Cần theo quy trình của cơ sở đào tạo:

1. Cập nhật kết quả học tập có hiệu lực.
2. Xác định những chương trình và lần tính bị ảnh hưởng.
3. Tạo lại kết quả hiện hành.
4. Kiểm tra quyết định đã khóa có cần xem xét lại không.
5. Chỉ ban hành điều chỉnh khi có thẩm quyền và căn cứ.

Giữ được ảnh chụp cũ giúp giải thích vì sao một quyết định từng sử dụng 2,27, trong khi bảng theo dõi hiện tại hiển thị 2,73.

## 8. Độ chính xác và làm tròn

Làm tròn không chỉ là việc hiển thị nếu điểm tích lũy còn được dùng để xét ngưỡng học vụ.

Ví dụ một kết quả nội bộ là 2,495:

- Quy tắc làm tròn nửa lên ở hai chữ số thập phân cho hiển thị 2,50.
- So sánh giá trị chưa làm tròn với ngưỡng 2,50 thì kết quả vẫn dưới ngưỡng.
- So sánh giá trị đã làm tròn với ngưỡng đó có thể cho kết luận khác.

Vì vậy, cần chốt riêng:

- Độ chính xác lưu trữ của điểm học phần và tổng điểm có trọng số.
- Có làm tròn điểm học phần trước khi tổng hợp hay không.
- Số chữ số và phương pháp làm tròn điểm trung bình.
- Dùng giá trị nào khi so sánh điều kiện học vụ.
- Quy tắc công bố trên bảng điểm và quy tắc dùng khi xét.

Không suy một quy tắc chung chỉ từ việc giao diện hiển thị hai chữ số thập phân. Nên lưu tử số và mẫu số để tránh mất khả năng đối chiếu khi chỉ còn một số đã làm tròn.

Nếu thay đổi quy định làm tròn, phải xác định phạm vi hiệu lực. Không âm thầm diễn giải lại toàn bộ kết quả các khóa cũ theo cài đặt mới.

## 9. Thông tin tối thiểu để giải thích kết quả

Một bản kết quả tích lũy nên đủ thông tin để người phụ trách đào tạo tái dựng phép tính.

### 9.1. Cấp tổng hợp

| Nhóm thông tin | Nội dung cần nhận diện |
|---|---|
| Đối tượng | Người học và hồ sơ theo học chương trình |
| Phạm vi đào tạo | Chương trình, phiên bản, khóa tuyển sinh, cơ sở đào tạo liên quan |
| Quy tắc | Phiên bản chính sách và quyết định ngoại lệ nếu có |
| Mốc dữ liệu | Thời điểm chốt, thời điểm tính, trạng thái hiện hành hoặc đã khóa |
| Thành phần tính | Tổng điểm có trọng số, tổng tín chỉ tính trung bình |
| Kết quả | Giá trị đầy đủ, giá trị công bố, quy tắc làm tròn |
| Theo dõi tích lũy | Tín chỉ hoàn thành, tách biệt với tín chỉ tính trung bình |
| Truy vết | Mã lần tính, căn cứ thay đổi và liên hệ với quyết định sử dụng kết quả |

### 9.2. Cấp chi tiết

Với từng kết quả đã xét, nên giải thích được:

- Học phần nguồn, lần đăng ký và kết quả học phần chính thức nào được sử dụng.
- Yêu cầu chương trình hoặc nhóm xét lặp nào mà kết quả được ánh xạ vào.
- Số tín chỉ nguồn, số tín chỉ công nhận và trọng số thực tế nếu có khác biệt.
- Điểm nguồn, thang điểm nguồn, điểm dùng tính và bảng quy đổi.
- Được chọn hay loại, kèm lý do như “ngoài chương trình”, “bị thay thế”, “chỉ công nhận tín chỉ”, “chưa chốt”.
- Quyết định công nhận hoặc thay thế có liên quan.

Bảng điểm có thể tiếp tục hiển thị các lần học cũ để bảo toàn lịch sử. Việc một dòng vẫn xuất hiện trên bảng điểm không đồng nghĩa nó đang tham gia điểm trung bình.

## 10. Các tình huống nghiệp vụ cần quyết định rõ

### 10.1. Chuyển chương trình

Không mang nguyên điểm tích lũy của chương trình cũ sang chương trình mới. Trước hết cần xác nhận kết quả nào được công nhận cho chương trình mới, cách quy đổi và trọng số, sau đó tính lại trên phạm vi mới.

Giữ kết quả của chương trình cũ theo lịch sử cần thiết. Không đổi liên kết chương trình của tất cả lần học cũ chỉ để làm bảng điểm mới thuận tiện hơn.

### 10.2. Thay đổi chương trình đào tạo

Khi áp dụng phiên bản chương trình mới, cần có bảng chuyển tiếp được phê duyệt: học phần giữ nguyên, thay thế, chuyển nhóm hoặc không còn trong phạm vi. Chỉ thay mã phiên bản mà giữ nguyên tập kết quả tính có thể dẫn đến sai số hoặc thiếu yêu cầu.

### 10.3. Học lại trong lúc chưa có điểm mới

Theo chính sách ví dụ, lần chính thức cũ vẫn được dùng cho đến khi lần mới đủ điều kiện thay thế. Nếu một chính sách khác yêu cầu tạm loại hoặc xử lý riêng, đó phải là quy tắc rõ ràng.

Không xóa điểm cũ ngay khi người học đăng ký lớp học lại; đăng ký là ý định tham gia, chưa phải kết quả hoàn thành.

### 10.4. Học phần mới khác số tín chỉ cũ

Trường hợp học phần thay thế có số tín chỉ khác học phần cũ cần xác định cả cách đáp ứng yêu cầu lẫn cách tính trung bình. Không tự giữ điểm cũ rồi đổi trọng số sang số tín chỉ mới mà không có căn cứ.

### 10.5. Học phần bị hủy sau khi đã có kết quả

Phải xác định hủy lớp, hủy đăng ký hay vô hiệu kết quả. Ba sự kiện này có thể có hậu quả khác nhau đối với học phí, lịch sử học tập, tín chỉ và điểm trung bình. Chỉ cập nhật phép tính khi sự kiện thực sự làm thay đổi điều kiện sử dụng kết quả.

### 10.6. Công nhận kết quả không kèm điểm

Người học có thể tiến gần đến hoàn thành chương trình nhưng điểm trung bình không thay đổi. Không tạo điểm giả để làm cho số tín chỉ hoàn thành và số tín chỉ tính trung bình bằng nhau.

## 11. Kiểm chứng nghiệp vụ bằng những bất biến

Các kiểm tra sau giúp phát hiện lỗi về phạm vi và dữ liệu:

1. Mỗi đóng góp tính điểm truy được về một kết quả có hiệu lực và một căn cứ áp dụng cho chương trình.
2. Không có điểm khác thang đo lọt vào tổng mà chưa qua quy đổi được phê duyệt.
3. Không có nhóm học phần bị tính lặp trái quy tắc chọn lần học hoặc thay thế.
4. Khi chính sách chỉ dùng trọng số dương và điểm trong khoảng 0 đến 4, trung bình phải nằm trong khoảng 0 đến 4 nếu có dữ liệu tính.
5. Với cùng một bộ kết quả, chương trình, chính sách và thời điểm chốt, tính lại phải cho cùng kết quả.
6. Thay đổi điểm ở học phần ngoài CT-A không làm thay đổi điểm CT-A, nếu không có thay đổi ánh xạ hoặc chính sách.
7. Một lần thi mới chưa tạo ra kết quả học phần chính thức không tự làm tăng mẫu số.
8. Khi chưa có đóng góp tính điểm, không công bố 0,00 như thể người học đã không đạt.
9. Bảng chi tiết cộng lại đúng tử số và mẫu số của bảng tổng hợp.
10. Khác biệt giữa hai lần tính có thể giải thích bằng kết quả nguồn, phạm vi, chính sách hoặc mốc hiệu lực đã thay đổi.

Các bất biến phải phù hợp chính sách thực tế. Chẳng hạn, “mỗi học phần chỉ xuất hiện một lần trong mẫu số” chỉ đúng với chính sách chọn một kết quả đại diện; không áp đặt cho chính sách giữ mọi lần học.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Cộng mọi học phần của SV-021 vào CT-A, kể cả Kỹ năng giao tiếp | Chỉ lọc theo mã sinh viên, bỏ qua chương trình; điểm 4,0 ngoài phạm vi làm tăng sai kết quả | Lọc bằng hồ sơ E/khóa 2026/CT-A/2026 và ánh xạ được phê duyệt trước khi chọn kết quả |
| Bỏ Thống kê vì điểm 0,0 không đạt | Nhầm tín chỉ hoàn thành với C; công bố 2,95 thay vì 2,27 | Theo v1 vẫn cộng 3 vào C và 0 vào P; không cộng tín chỉ hoàn thành |
| Cộng hai lần CSDL hoặc mỗi lần thi thành một học phần | Không tách kết quả học phần chính thức, lần đăng ký và lần thi; tăng sai trọng số | Tổng hợp lần thi thành kết quả học phần theo chính sách, rồi chọn một lần đăng ký đủ điều kiện trong nhóm xét lặp của v1 |
| Gán điểm 0 cho Tiếng Anh, TC-01 hoặc Phân tích dữ liệu chưa chốt | Dùng một giá trị số cho cả trạng thái không tính điểm và trạng thái chờ; hạ sai điểm trung bình | Lưu loại đóng góp và trạng thái riêng; chỉ Tiếng Anh và TC-01 tăng tín chỉ hoàn thành tại T, cả ba đều không tăng C |
| Xóa điểm Thống kê cũ ngay khi đăng ký học lại | Nhầm chỗ học mới với kết quả thay thế có hiệu lực; điểm tích lũy tăng dù chưa học xong | Giữ điểm chính thức cũ theo v1 đến khi có kết quả mới được phép thay; lưu liên kết hai lần đăng ký |
| Dùng 2,50 hiển thị để xét ngưỡng cho giá trị thực 2,495 dù chính sách yêu cầu số chưa làm tròn | Lấy định dạng giao diện làm quy tắc học vụ; kết luận đủ ngưỡng sai | So sánh tỷ số chưa làm tròn với ngưỡng trong v1; lưu riêng quy tắc công bố và quy tắc xét |
| Phúc khảo xong thì ghi đè cả số hiện hành lẫn quyết định đã khóa | Không phân biệt lần tính với quyết định ban hành; mất căn cứ lịch sử | Lưu kết quả điều chỉnh, tạo lần tính mới và chuyển quyết định đã khóa sang quy trình xem xét có thẩm quyền, không tự sửa |

## Bài thực hành

Năm bài dưới đây độc lập. Bài 1, 2, 4 và 5 dùng cơ sở E, khóa 2026, CT-A/2026, chính sách E-ACAD-2026-v1 tại mục 6, bắt đầu từ **P = 29,5; C = 13; tín chỉ hoàn thành = 14** tại T, trừ dữ kiện bổ sung ghi rõ. Không cộng dồn kết quả giữa các bài hoặc giữa hai nhánh của bài 1.

1. **Phân loại thay đổi:** Nhánh a: Kỹ năng giao tiếp đổi điểm từ 4,0 thành 3,0, vẫn ngoài CT-A. Nhánh b: SV-021 đăng ký lớp Thống kê học lại nhưng chưa có điểm chính thức mới. Với từng nhánh, lập dòng giải trình gồm kết quả được giữ/loại, lý do, P, C và điểm công bố của CT-A.
2. **Bổ sung kết quả chính thức:** Phân tích dữ liệu có điểm chính thức 3,0, trọng số 3 tín chỉ, đạt và thuộc CT-A tại mốc T2. Các dữ kiện khác giữ nguyên như T. Xuất P, C, điểm chưa làm tròn, điểm công bố và tín chỉ hoàn thành tại T2.
3. **Biên không có mẫu số:** Một hồ sơ riêng tại E chỉ có 6 tín chỉ Đạt/Không đạt đã đạt và 3 tín chỉ được công nhận không kèm điểm, không có kết quả số nào. Chính sách loại cả hai loại khỏi trung bình. Lập bản kết quả gồm P, C, tín chỉ hoàn thành, giá trị hoặc trạng thái điểm và thông báo cho người học; giải thích vì sao không được xuất 0,00.
4. **Học cải thiện và công nhận có điểm:** Một lần CSDL mới hơn có điểm chính thức 2,0, trọng số 3 tín chỉ và được phép thay kết quả 3,5 đang dùng. Đồng thời có một kết quả ngoài trường 4 tín chỉ được quyết định công nhận thành 3 tín chỉ cho một yêu cầu CT-A còn thiếu, không trùng bất kỳ dòng nào; điểm quy đổi 3,0, trọng số tính điểm được duyệt là 3 và đã có hiệu lực. Tính P, C, điểm công bố, tín chỉ hoàn thành; chỉ ra đóng góp bị thay và vì sao không lấy 4 làm trọng số.
5. **Tổng hợp hai chương trình và phúc khảo:** Cùng SV-021 có CT-B với đúng 3 tín chỉ Toán cơ sở điểm 3,0 và 2 tín chỉ Kỹ năng giao tiếp điểm 4,0, đều được công nhận cho CT-B. Sau T, Thống kê của CT-A được phúc khảo thành 2,0, quyết định cho cập nhật số hiện hành; quyết định học vụ tại T đã khóa, không có chỉ thị mở lại. Lập hai dòng kết quả hiện hành tách CT-A/CT-B, một dòng bảo toàn ảnh chụp CT-A tại T, và nêu bước xử lý quyết định cũ. Đánh giá việc lấy trung bình cộng 2,27 và 3,40 để công bố một “điểm chung”.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Nhánh a:** Kỹ năng giao tiếp vẫn bị loại vì ngoài CT-A, nên P = 29,5; C = 13; điểm công bố 2,27. **Nhánh b:** Thống kê 0,0 hiện hành vẫn được dùng, lần đăng ký mới ghi lý do chưa có kết quả thay thế; P = 29,5; C = 13; điểm 2,27. Cả hai giữ 14 tín chỉ hoàn thành vì không phát sinh kết quả đạt được công nhận mới.
2. P = 29,5 + 3 × 3,0 = 38,5; C = 13 + 3 = 16; điểm = 2,40625, công bố 2,41. Tín chỉ hoàn thành = 14 + 3 = 17. Kết quả mới thuộc phạm vi và chính thức nên tăng cả tử số, mẫu số và tín chỉ hoàn thành.
3. P = 0; C = 0; tín chỉ hoàn thành = 9. Giá trị điểm để trống theo trạng thái nghiệp vụ, thông báo “Chưa có điểm trung bình đủ điều kiện tính; đã ghi nhận 9 tín chỉ hoàn thành không kèm điểm”. Không chia 0 cho 0 hoặc gán 0,00 vì hai cách đó biến thiếu dữ liệu tính điểm thành đánh giá không đạt.
4. P = 29,5 − 3 × 3,5 + 3 × 2,0 + 3 × 3,0 = 34,0. C = 13 − 3 + 3 + 3 = 16; điểm = 2,125, công bố **2,13** theo làm tròn nửa lên. Tín chỉ hoàn thành = 14 + 3 = 17 vì hai lần CSDL đều đạt, chỉ đổi kết quả đại diện, còn phần công nhận đáp ứng thêm 3 tín chỉ. Chọn lần CSDL mới hơn theo v1 dù điểm thấp hơn; không mặc định lấy điểm cao nhất. Trọng số công nhận là 3 theo quyết định, còn 4 chỉ là tín chỉ nguồn.
5. CT-A hiện hành: P = 35,5; C = 13; điểm công bố 2,73; tín chỉ hoàn thành 17. CT-B hiện hành: P = 17; C = 5; điểm 3,40; tín chỉ hoàn thành 5; Thống kê không thuộc tập CT-B nên không tác động. Ảnh chụp CT-A tại T giữ P = 29,5; C = 13; điểm 2,27; tín chỉ hoàn thành 14, liên kết quyết định đã dùng nó. Ghi căn cứ phúc khảo và chuyển việc xem xét lại quyết định cũ cho thẩm quyền, không tự sửa quyết định. Không lấy trung bình cộng 2,27 và 3,40: đó là hai phạm vi riêng, có chung kết quả Toán, có mẫu số khác nhau và đã làm tròn; con số gộp không đại diện cho chương trình nào.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao xác định tập S phải thực hiện trước khi cộng điểm có trọng số?
2. Một lần thi bổ sung trong cùng lần đăng ký có tự tạo thêm một đóng góp tín chỉ tính trung bình không? Cần xác định dữ liệu nào trước?
3. Vì sao lấy trung bình cộng điểm trung bình của hai kỳ có thể sai, ngay cả khi cùng thuộc một chương trình?
4. Điểm 0 chính thức và trạng thái chưa chốt điểm khác nhau thế nào trong phép tính tại T?
5. Vì sao cần lưu cả phiên bản chương trình lẫn phiên bản chính sách học vụ và cơ sở đào tạo?
6. Giá trị 2,495 hiển thị 2,50 có chắc đạt ngưỡng 2,50 không? Thông tin nào quyết định kết luận?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. S quyết định kết quả nào được dùng cho hồ sơ, gồm phạm vi chương trình, hiệu lực và cách chọn lần học. Cộng trước rồi mới lọc dễ tính lặp hoặc đưa học phần ngoài chương trình vào số tổng, dù công thức chia đúng.
2. Không tự tạo. Cần tổng hợp điểm các lần thi và thành phần thành kết quả học phần chính thức của lần đăng ký theo quy định, rồi mới xét chọn kết quả vào S. Nếu chỉ phát sinh lần thi mà chưa có kết quả học phần hợp lệ thì chưa có đóng góp mới.
3. Hai kỳ có thể có số tín chỉ tính điểm khác nhau, còn số hiển thị đã mất độ chính xác. Cần tổng hợp lại kết quả nguồn theo chính sách tích lũy, gồm chọn lại các lần học lặp, thay vì bình quân hai số trung bình kỳ.
4. Điểm 0 chính thức là kết quả đánh giá đã có hiệu lực; trong v1 nó tham gia C nhưng không tăng P hay tín chỉ hoàn thành. Chưa chốt là chưa đủ điều kiện dùng tại T, phải giữ trạng thái chờ, không giả làm 0; chính sách khác cần được chỉ rõ.
5. Chương trình xác định yêu cầu và ánh xạ theo khóa; chính sách xác định cách chọn, quy đổi và làm tròn; cơ sở đào tạo xác định thẩm quyền và phạm vi quy định. Chỉ có một mã “2026” không đủ tái dựng phép tính hoặc kiểm tra điều khoản chuyển tiếp.
6. Không chắc. Nếu chính sách dùng số chưa làm tròn để xét, 2,495 vẫn dưới 2,50; nếu chính sách cho xét số đã làm tròn thì có thể đạt. Trong v1 của ví dụ phải dùng giá trị chưa làm tròn nên chưa đạt ngưỡng giả định đó, dù giao diện hiển thị 2,50.

</details>

## Checklist nghiệm thu

- [ ] Xác nhận cơ sở đào tạo, người học, khóa tuyển sinh, hồ sơ theo học và phiên bản chương trình trong từng kết quả tổng hợp.
- [ ] Ghi phiên bản chính sách, phạm vi hiệu lực và quyết định ngoại lệ áp dụng, không tự lấy chính sách mới nhất cho mọi khóa.
- [ ] Mỗi đóng góp tính điểm truy được đến kết quả học phần chính thức, lần đăng ký và thời điểm hiệu lực; không cộng từng lần thi.
- [ ] Tập S loại đúng học phần ngoài chương trình, dòng bị thay thế và kết quả chưa chính thức, có lý do cho từng dòng loại.
- [ ] Kiểm thử học lại chưa có điểm và học cải thiện có điểm thấp hơn bằng quy tắc chọn lần của đúng chính sách.
- [ ] Tách C khỏi tín chỉ hoàn thành; kiểm thử đồng thời điểm không đạt, Đạt/Không đạt và công nhận không kèm điểm.
- [ ] Mọi kết quả công nhận có căn cứ ánh xạ, thang điểm quy đổi và trọng số được duyệt, không lấy tín chỉ nguồn theo mặc định.
- [ ] Cộng bảng chi tiết khớp P và C trên biên bản; kiểm tra C = 0 không tạo phép chia hoặc công bố điểm 0,00.
- [ ] Quy tắc làm tròn hiển thị và quy tắc so ngưỡng được ghi riêng, thử được ca sát ngưỡng như 2,495.
- [ ] Điều chỉnh phúc khảo sinh lần tính có căn cứ mới, giữ được ảnh chụp và không âm thầm sửa quyết định học vụ đã khóa.
- [ ] Hồ sơ hai chương trình tạo hai kết quả riêng, không gộp trung bình và không suy đủ tốt nghiệp chỉ từ tổng tín chỉ.

## Tổng kết

Điểm trung bình tích lũy theo chương trình phải gắn với **hồ sơ theo học, phạm vi yêu cầu, kết quả được chọn, trọng số, chính sách và thời điểm chốt**.

Cách xử lý đáng tin cậy là xác lập đúng tập kết quả trước, tính toán sau, rồi giữ lại đủ chi tiết để giải thích. Luôn tách tín chỉ tính trung bình khỏi tín chỉ hoàn thành, lần đăng ký khỏi lần thi, và số hiện hành khỏi ảnh chụp đã dùng cho quyết định học vụ.

Điểm tích lũy là một đầu vào quan trọng của quản lý đào tạo. Nó không thay thế việc kiểm tra đầy đủ các điều kiện của chương trình khi xét tiến độ hoặc tốt nghiệp.

## Tài liệu tham khảo

1. [Bộ Giáo dục và Đào tạo – Thông tư 08/2021/TT-BGDĐT, bản ban hành năm 2021 trên Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/?docid=203159&pageid=27160). Tra cứu bản quy chế để đối chiếu cách đánh giá kết quả, điểm tích lũy và công nhận kết quả; đây là tài liệu theo phiên bản, không phải khẳng định quy định hiện hành cho mọi khóa. Khi áp dụng phải kiểm tra văn bản sửa đổi/thay thế, điều khoản chuyển tiếp và quy chế cơ sở đào tạo.
2. [European Commission – ECTS Users’ Guide 2015](https://education.ec.europa.eu/document/ects-users-guide-2015). Tra cứu phần tích lũy/công nhận tín chỉ, minh bạch thang điểm và chuyển đổi kết quả; không dùng ECTS để suy một công thức GPA hoặc tỷ lệ quy đổi tín chỉ chung cho Việt Nam.
3. [UC Berkeley Office of the Registrar – Grades & Grading](https://registrar.berkeley.edu/academic-records/grades-grading/). Đối chiếu ví dụ chính thức của một cơ sở về điểm không tính GPA, điểm chưa hoàn tất và học lại; các quy tắc này có phạm vi riêng, không phải chính sách E-ACAD-2026-v1 của tình huống minh họa.
