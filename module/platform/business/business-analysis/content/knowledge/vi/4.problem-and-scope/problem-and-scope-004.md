# Lượng hóa ảnh hưởng hiện tại của vấn đề bằng dữ liệu

“Quy trình đang chậm và hay giao sai” là tín hiệu cần phân tích, chưa đủ để quyết định mức ưu tiên hoặc phạm vi thay đổi. BA cần xác định vấn đề xuất hiện bao nhiêu lần, ảnh hưởng nhóm nào, tạo thêm thời gian hay công việc gì và phần nào còn chưa đo được.

Lượng hóa không có nghĩa cố đổi mọi tác động thành tiền. Một phép đo có đơn vị, nguồn và giới hạn rõ thường hữu ích hơn một con số tài chính lớn dựa trên nhiều giả định chưa kiểm chứng. Trong module BUSINESS_ANALYSIS, công việc này giúp khảo sát nhu cầu, xác định phạm vi, chuẩn bị căn cứ lựa chọn phương án và thiết lập dữ liệu nền để đánh giá giá trị sau thay đổi.

Sau bài học, bạn có thể:

- Chuyển phát biểu vấn đề thành câu hỏi đo lường và tập dữ liệu phù hợp.
- Xác định đúng đơn vị đếm, mẫu số, thời điểm và trạng thái.
- Lượng hóa tần suất, thời gian chờ, công việc làm lại và chi phí quy đổi mà không cộng trùng.
- Báo cáo phần đang chờ, dữ liệu thiếu, tính đại diện và giới hạn suy rộng.

## 1. Đo ảnh hưởng để hỗ trợ quyết định nào?

Trước khi trích xuất dữ liệu, làm rõ người sử dụng kết quả muốn quyết định gì. Ví dụ:

- Vấn đề giao sai cấp có đáng ưu tiên hơn một điểm khó khác không?
- Cần cải thiện quy tắc giao, chất lượng đầu vào hay khả năng theo dõi?
- Nhóm phiếu hoặc bộ phận nào cần khảo sát trước?
- Cần dữ liệu nền nào để sau này biết thay đổi có tác dụng?

Một câu hỏi đo lường có thể viết như sau:

> Trong **phạm vi và kỳ quan sát**, có bao nhiêu **đối tượng** gặp **hiện tượng đã định nghĩa**, gây **ảnh hưởng đo được nào**, theo **nguồn dữ liệu xác định**?

Ví dụ: “Trong các phiếu hợp lệ, đủ chứng từ được giao lần đầu trong kỳ, bao nhiêu phiếu sai cấp và đã phát sinh bao nhiêu phút công xử lý lại được ghi nhận?”

Câu hỏi này rõ hơn “tính thiệt hại của quy trình”, vì nó nêu đối tượng, hiện tượng và loại bằng chứng cần thu thập.

## 2. Phân biệt các loại đại lượng

| Đại lượng | Câu hỏi | Ví dụ |
|---|---|---|
| Khối lượng | Có bao nhiêu đối tượng hoặc sự kiện? | Số phiếu tiếp nhận, số phiếu đủ điều kiện, số lần giao |
| Tần suất hoặc tỷ lệ | Hiện tượng xảy ra trong bao nhiêu trường hợp liên quan? | Số phiếu giao lần đầu sai cấp trên số phiếu đủ điều kiện đã giao lần đầu |
| Mức độ thời gian | Mỗi đối tượng chịu khoảng chờ hoặc thời gian xử lý bao nhiêu? | Chờ từ khi giao đến khi người được giao bắt đầu xử lý |
| Công sức | Con người đã phải bỏ thêm bao nhiêu thời gian làm việc? | Phút công xác minh và chuyển lại do giao sai |
| Giá trị tiền | Khoản tiền hoặc chi phí nào đã được xác minh? | Phí thực phát sinh hoặc chi phí công quy đổi theo giả định rõ |
| Phạm vi tác động | Những nhóm nào bị ảnh hưởng? | Bộ phận, loại phiếu, ngưỡng tiền hoặc thời điểm cao điểm |

**Thời gian trôi qua khác thời gian làm việc.** Một phiếu chờ 60 phút không có nghĩa nhân viên đã làm thêm 60 phút. Chỉ quy đổi công sức khi có dữ liệu hoặc giả định công việc cụ thể được nêu rõ.

**Giá trị hồ sơ khác thiệt hại.** Một phiếu 20 triệu đồng bị giao sai cấp không có nghĩa tổ chức mất 20 triệu đồng. Muốn kết luận tổn thất cần bằng chứng về hậu quả thực tế.

## 3. Chốt định nghĩa trước khi tính

### 3.1. Xác định một dòng đại diện cho điều gì

Nguồn có thể ghi một dòng cho một phiếu, một lượt giao, một lần thay đổi trạng thái hoặc một lần nhận bản tin. Phải xác định đơn vị này trước khi đếm và nối bảng.

Một phiếu được giao sai rồi giao lại có thể có nhiều dòng. Nếu câu hỏi là tỷ lệ phiếu giao lần đầu sai cấp, cần nhận diện lượt đầu theo quy tắc nhất quán, không đếm tất cả lượt như nhiều phiếu.

Khi nối bảng giao việc với bảng thao tác, một phiếu có nhiều thao tác có thể làm lặp số tiền hoặc thời gian. Cần tổng hợp ở đúng đơn vị trước khi cộng; truy vấn chạy được chưa chứng minh phép đo đúng.

### 3.2. Ghi thẻ định nghĩa chỉ số

| Thành phần | Điều cần nêu |
|---|---|
| Mục đích | Chỉ số trả lời câu hỏi nào? |
| Đối tượng | Đếm phiếu, lượt giao, sự kiện hay phút công? |
| Điều kiện đưa vào | Trạng thái, loại phiếu, nhóm người dùng và kỳ nào? |
| Công thức | Tử số, mẫu số, đơn vị và cách làm tròn khi báo cáo |
| Mốc thời gian | Bắt đầu, kết thúc, thời điểm chốt và múi giờ |
| Khóa nhận diện | Cách tránh đếm trùng hoặc nhận nhầm cùng một đối tượng |
| Nguồn | Bảng, nhật ký, hồ sơ hoặc quan sát nào? |
| Dữ liệu thiếu | Chưa có kết quả hoặc thiếu mốc được xử lý thế nào? |
| Giới hạn | Chỉ số không đại diện cho điều gì? |

Nếu các bên dùng cùng tên nhưng khác công thức, cần thống nhất hoặc đặt tên riêng. Không gộp dữ liệu chỉ vì cả hai báo cáo cùng có cột “thời gian xử lý”.

## 4. Ví dụ định nghĩa cho phiếu đề nghị chi

### 4.1. Chuẩn nghiệp vụ của tình huống

Dùng các quy tắc giả lập sau:

1. **Trước tiên kiểm tra số tiền là số nguyên dương.** Giá trị thiếu, 0, âm hoặc có phần thập phân chưa đủ điều kiện.
2. Số tiền hợp lệ nhưng **thiếu chứng từ** thì trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ, đủ chứng từ và **dưới 20.000.000 đồng** thuộc trưởng bộ phận.
4. Phiếu hợp lệ, đủ chứng từ và **từ 20.000.000 đồng** thuộc giám đốc.
5. Cần đo **thời gian chờ** và **tỷ lệ sai cấp**.

Phải có cấp chuẩn mới đối chiếu được sai cấp. Đúng 20.000.000 đồng thuộc giám đốc khi đủ điều kiện. Phiếu 25.000.000 đồng thiếu chứng từ chưa được chọn cấp, dù số tiền đã trên ngưỡng.

Không dùng cấp thực tế trong nhật ký làm cấp chuẩn. Nó chính là dữ kiện cần kiểm tra, có thể sai.

### 4.2. Hai chỉ số chính

**Tỷ lệ sai cấp khi giao lần đầu:**

```text
Số phiếu hợp lệ, đủ chứng từ có cấp giao đầu tiên khác cấp chuẩn
────────────────────────────────────────────────────────────── × 100%
Tổng số phiếu hợp lệ, đủ chứng từ đã giao lần đầu trong tập đo
```

Phiếu không hợp lệ hoặc thiếu chứng từ chưa giao không thuộc mẫu số này. Nếu một phiếu chưa đủ điều kiện vẫn bị giao, cần báo riêng hành vi giao khi chưa đủ điều kiện, thay vì âm thầm coi nó là phiếu đủ điều kiện để tính cùng chỉ số.

Mẫu số bằng 0 thì báo chưa có dữ liệu để tính, không mặc định 0%.

**Thời gian chờ lượt giao đầu tiên:**

```text
Thời điểm người được giao bắt đầu xử lý lượt đầu
− Thời điểm được giao lượt đầu
```

Trong bài, đo thời gian trôi qua, chưa loại giờ nghỉ. Để tính trung bình của các lượt đã bắt đầu, lấy tổng thời gian chờ đã quan sát đủ chia số lượt có đủ hai mốc. Kèm theo đó phải báo số lượt còn đang chờ.

Lượt giao sai cấp vẫn có thời gian chờ lượt đầu. Chỉ số này chưa đo thời gian đến khi đúng người có thẩm quyền bắt đầu xử lý. Muốn đo kết quả đó, cần bổ sung lịch sử chuyển lại và mốc đúng cấp.

### 4.3. Phiếu đang chờ không phải dữ liệu bằng 0

Với một lượt chưa bắt đầu xử lý, có thể tính **tuổi chờ tại thời điểm chốt** bằng thời điểm chốt trừ thời điểm giao. Khoảng này còn tiếp tục tăng; nó chưa phải thời gian chờ hoàn tất.

Nếu chỉ báo trung bình các phiếu đã được xử lý, nhóm có thể bỏ qua những phiếu chờ lâu nhất. Cần trình bày số lượng và tuổi chờ của nhóm còn mở bên cạnh số liệu hoàn tất.

Nếu thiếu thời điểm do lỗi ghi nhận, đó lại là vấn đề chất lượng dữ liệu, khác với trạng thái nghiệp vụ còn đang chờ. Không tự điền mốc hoặc dùng 0 để làm phép tính chạy được.

## 5. Lượng hóa công việc làm lại và chi phí

### 5.1. Thu thập công sức có phạm vi rõ

Công việc làm lại do giao sai có thể gồm xác minh cấp đúng, liên hệ chuyển lại, cập nhật thông tin và giải thích trạng thái. Cần biết các thao tác nào được đưa vào và cách ghi nhận thời gian.

Một số nguồn có thể là nhật ký thao tác đủ thông tin, quan sát có cấu trúc hoặc thời gian do người thực hiện ghi lại. Với ước lượng phỏng vấn, cần ghi đây là ước lượng và kiểm tra bằng mẫu nếu quyết định phụ thuộc nhiều vào con số.

Nếu nhiều người tham gia, dùng **phút công**: tổng thời gian làm việc của các người liên quan. Hai người cùng làm 10 phút là 20 phút công, dù thời gian trôi qua chỉ 10 phút. Cần tránh cộng lại cùng thao tác từ hai nguồn.

### 5.2. Quy đổi tiền khi có căn cứ

Có thể tính:

```text
Chi phí công quy đổi = Tổng giờ công làm lại × Đơn giá công phù hợp
```

Phải nêu nguồn đơn giá, phạm vi đã bao gồm và tính chất của kết quả. Một đơn giá giả lập chỉ tạo ra ước lượng cho bài tập, không phải khoản tiền đã chi riêng cho từng sự cố.

Giảm công việc làm lại có thể giải phóng năng lực phục vụ việc khác. Nó không tự tạo khoản tiết kiệm tiền mặt bằng đúng số chi phí công quy đổi. Muốn kết luận giảm chi, cần chứng minh khoản chi thực sự thay đổi và tránh tính hai lần cùng lợi ích.

### 5.3. Không cộng các đại lượng chồng lấn

Không cộng 30 phút chờ với 10 phút công rồi gọi là 40 phút “thiệt hại nhân sự” nếu chưa có mô hình đúng. Không cộng giá trị phiếu với chi phí xử lý lại rồi gọi là tổng tổn thất nếu giá trị phiếu vẫn được xử lý bình thường.

Có thể báo song song: tỷ lệ sai cấp, chờ của nhóm đã bắt đầu, tuổi chờ của nhóm còn mở và phút công làm lại. Các con số phản ánh các chiều tác động khác nhau.

## 6. Kiểm tra chất lượng và tính đại diện

Trước khi diễn giải kết quả, cần kiểm tra:

- **Đầy đủ:** có đủ đối tượng trong phạm vi, gồm cả trường hợp chưa kết thúc không?
- **Duy nhất:** bản ghi gửi lại hoặc lịch sử có làm đếm trùng không?
- **Hợp lệ:** kiểu dữ liệu, số tiền và thời gian có phù hợp không?
- **Nhất quán:** các nguồn dùng cùng định danh, đơn vị và trạng thái không?
- **Đúng thời điểm:** dữ liệu đến muộn, múi giờ và thời điểm chốt đã được xử lý chưa?
- **Đại diện:** mẫu được chọn ra sao, có bỏ sót bộ phận, loại phiếu hoặc giai đoạn cao điểm không?

Một mẫu nhỏ có thể đủ để chứng minh một lỗi cụ thể tồn tại, nhưng chưa đủ để ước lượng tỷ lệ toàn tổ chức. Một tập đầy đủ của một ngày cũng chưa chắc đại diện cho cả năm nếu khối lượng và cơ cấu thay đổi.

### Suy rộng cần ghi thành kịch bản

Nếu chỉ có mẫu, có thể xây kịch bản khi người ra quyết định cần hình dung mức độ. Phải nêu giả định tần suất, khối lượng và đơn giá, đồng thời phân biệt số quan sát với số dự báo.

Không lấy chi phí của tám phiếu bất kỳ nhân lên theo số ngày làm việc để gọi là tổn thất năm. Cần cơ sở về cách chọn mẫu, thời gian đại diện và khả năng lặp của điều kiện. Nếu chưa có, ưu tiên bổ sung dữ liệu nền hoặc trình bày khoảng chưa biết.

## 7. Thực hành: lượng hóa ảnh hưởng trong một tập phiếu

### Đề bài

Dùng chuẩn nghiệp vụ và định nghĩa chỉ số ở phần 4. Bảng sau là dữ liệu giả lập của **tám phiếu tiếp nhận lần đầu**. Mỗi mã phiếu có một dòng; nhóm đã kiểm tra không có dòng trùng. Thời điểm cùng một ngày, cùng múi giờ; chốt quan sát lúc **10:30**.

“Bắt đầu” là lúc người được giao lần đầu bắt đầu xử lý lượt đó, kể cả khi cấp giao sai. “Phút công làm lại” là tổng thời gian làm việc bổ sung đã được ghi nhận đến 10:30, chỉ để xác minh và chuyển lại vì sai cấp; các thao tác không bị đếm trùng. Hai trường hợp sai cấp đã hoàn tất phần chuyển lại trước thời điểm chốt.

| Phiếu | Số tiền, đồng | Đủ chứng từ | Cấp giao lần đầu | Giao | Bắt đầu | Phút công làm lại |
|---|---:|---|---|---|---|---:|
| P01 | 19.000.000 | Có | Trưởng bộ phận | 09:00 | 09:10 | 0 |
| P02 | 20.000.000 | Có | Trưởng bộ phận | 09:05 | 09:25 | 12 |
| P03 | 21.000.000 | Có | Giám đốc | 09:10 | 09:40 | 0 |
| P04 | 10.000.000 | Có | Giám đốc | 09:20 | 09:40 | 8 |
| P05 | 18.000.000 | Có | Trưởng bộ phận | 09:30 | Chưa bắt đầu | 0 |
| P06 | 0 | Có | Chưa giao | — | — | 0 |
| P07 | 25.000.000 | Không | Chưa giao | — | — | 0 |
| P08 | 20.000.000,5 | Có | Chưa giao | — | — | 0 |

Dấu phẩy ở P08 là dấu thập phân. P06 và P08 bị chặn ở kiểm tra số tiền; P07 được trả lại để bổ sung chứng từ. Bài chưa có thời gian xử lý phần bổ sung hoặc các công việc khác của ba phiếu này, nên các giá trị 0 ở cột cuối chỉ nói không ghi nhận công làm lại **do sai cấp**.

Để luyện quy đổi, dùng đơn giá công giả lập **180.000 đồng/giờ công**. Đây là giả định tính toán, không phải mức lương hay giá thị trường. Dữ liệu tám phiếu chưa được xác nhận đại diện cho một kỳ rộng hơn.

Hãy thực hiện:

1. Phân loại phiếu theo điều kiện và xác định cấp chuẩn hoặc kết quả chưa chuyển duyệt.
2. Tính tỷ lệ sai cấp khi giao lần đầu, nêu số đếm và mẫu số.
3. Tính chờ trung bình, trung vị và lớn nhất của nhóm đã bắt đầu xử lý lượt đầu; nêu số lượng nhóm này.
4. Báo riêng nhóm chưa bắt đầu và tuổi chờ tại 10:30.
5. Tính tổng công làm lại do sai cấp, trung bình trên một phiếu sai cấp và chi phí công quy đổi của mẫu.
6. Viết một đoạn báo cáo ngắn; chỉ ra ít nhất ba điều chưa thể kết luận.
7. Đề xuất dữ liệu cần bổ sung để làm rõ nguyên nhân và đánh giá phạm vi thay đổi.

### Tự đối chiếu: điều kiện và tập đo

| Phiếu | Kết quả chuẩn | Tình trạng giao |
|---|---|---|
| P01 | Hợp lệ, đủ chứng từ; trưởng bộ phận | Đúng cấp |
| P02 | Hợp lệ, đủ chứng từ; giám đốc | Sai cấp |
| P03 | Hợp lệ, đủ chứng từ; giám đốc | Đúng cấp |
| P04 | Hợp lệ, đủ chứng từ; trưởng bộ phận | Sai cấp |
| P05 | Hợp lệ, đủ chứng từ; trưởng bộ phận | Đúng cấp, còn chờ bắt đầu |
| P06 | Số tiền 0 không hợp lệ | Chưa giao |
| P07 | Số tiền hợp lệ nhưng thiếu chứng từ | Trả lại bổ sung, chưa chọn cấp |
| P08 | Số tiền có phần thập phân, không hợp lệ | Chưa giao |

Có năm phiếu đủ điều kiện đã giao lần đầu, gồm P01–P05. Trong đó P02 và P04 sai cấp.

```text
Tỷ lệ sai cấp khi giao lần đầu = 2 / 5 × 100% = 40%
```

P05 thuộc mẫu số dù chưa bắt đầu xử lý, vì đã giao và xác định được đúng/sai cấp. Không dùng số phiếu có thời gian chờ hoàn tất làm mẫu số của chỉ số này.

### Tự đối chiếu: chờ hoàn tất và chờ đang mở

Bốn phiếu P01–P04 đã bắt đầu lượt đầu, có chờ lần lượt **10, 20, 30 và 20 phút**.

```text
Chờ trung bình = (10 + 20 + 30 + 20) / 4 = 20 phút
Dãy đã sắp xếp = 10, 20, 20, 30
Trung vị = (20 + 20) / 2 = 20 phút
Lớn nhất trong nhóm đã bắt đầu = 30 phút
```

P05 còn đang chờ, tuổi chờ lúc 10:30 là **60 phút**, từ 09:30 đến 10:30. Nó chưa có thời gian chờ hoàn tất. Không điền 0, không giả định kết thúc lúc 10:30 và không bỏ qua khi trình bày tình trạng.

Kết quả “lớn nhất 30 phút” chỉ đúng cho nhóm bốn phiếu đã bắt đầu. Gọi đó là chờ lớn nhất của cả tập sẽ gây hiểu sai vì P05 đã chờ ít nhất 60 phút.

Hai phiếu sai cấp vẫn thuộc nhóm tính chờ lượt đầu theo định nghĩa. Chưa có đầy đủ mốc bắt đầu tại cấp đúng, nên không dùng số 20 phút để mô tả thời gian đến đúng người có thẩm quyền.

### Tự đối chiếu: công sức và chi phí quy đổi

```text
Tổng công làm lại do sai cấp = 12 + 8 = 20 phút công
Bình quân trên phiếu sai cấp = 20 / 2 = 10 phút công/phiếu
Chi phí công quy đổi = 20 / 60 × 180.000 = 60.000 đồng
```

Con số 60.000 đồng là chi phí công quy đổi của phần làm lại được ghi nhận trong mẫu. Nó không phải tiền chuyển thừa, khoản phí thực trả thêm hoặc khoản chắc chắn tiết kiệm nếu sửa giải pháp.

P07 có thể tạo công việc bổ sung hồ sơ nhưng phần đó chưa được đo. Không diễn giải cột 0 là mọi công việc của phiếu đều bằng 0. Cũng không cộng 20 phút công làm lại với tổng thời gian chờ để tạo một chỉ số “tổn thất” chung.

### Tự đối chiếu: báo cáo có giới hạn

Một đoạn báo cáo phù hợp:

> Trong tám phiếu của tập mẫu chốt lúc 10:30, có năm phiếu đủ điều kiện đã giao lần đầu; hai phiếu sai cấp, tỷ lệ 40%. Bốn lượt đã bắt đầu có chờ trung bình 20 phút; một lượt còn mở đã chờ 60 phút. Hai trường hợp sai cấp phát sinh 20 phút công làm lại, tương đương 60.000 đồng theo đơn giá giả lập. Chưa có bằng chứng mẫu đại diện toàn kỳ hoặc đủ dữ liệu để đo toàn hành trình và xác định nguyên nhân giao sai.

Ít nhất các kết luận sau chưa có căn cứ:

- 40% là tỷ lệ sai cấp của toàn tổ chức hoặc cả năm.
- Mọi phiếu đều chờ không quá 30 phút.
- Giao sai là nguyên nhân duy nhất gây chờ.
- Tổ chức sẽ tiết kiệm tiền mặt 60.000 đồng cho mỗi tám phiếu sau thay đổi.
- Giá trị tiền của hai phiếu sai cấp là tổn thất tài chính.
- Phiếu thiếu chứng từ không tạo công sức vì cột làm lại do sai cấp bằng 0.

### Tự đối chiếu: dữ liệu bổ sung

Để làm rõ nguyên nhân, cần đi qua P02 và P04 với người giao, người duyệt và nguồn quy tắc đã áp dụng. Có thể cần lịch sử phân cấp, cách xác định người giữ vai trò, thao tác giao và dấu vết sửa lại. Dữ liệu sai cấp chứng minh hiện tượng, chưa tự giải thích cơ chế tạo sai.

Để đánh giá ảnh hưởng rộng hơn, cần kỳ đủ dài và cách chọn tập phù hợp; cơ cấu theo bộ phận, số tiền và loại phiếu; lịch sử phiếu còn chờ; thời điểm bổ sung hồ sơ, giao lại và bắt đầu ở đúng cấp; công sức các phần việc chưa đo; nguồn đơn giá nếu thực hiện quy đổi thật.

Không nhất thiết thu thập tất cả trước mọi quyết định. Ưu tiên thông tin có khả năng làm thay đổi lựa chọn phạm vi hoặc phương án, đồng thời nêu rõ phần chưa biết.

## 8. Trình bày kết quả để người ra quyết định đánh giá được

Một gói kết quả gọn nên có:

- Phát biểu vấn đề và quyết định được hỗ trợ.
- Kỳ quan sát, phạm vi, nguồn và chất lượng dữ liệu.
- Định nghĩa chỉ số cùng số đếm gốc, mẫu số và kết quả.
- Phân bố hoặc nhóm bất thường khi cần; không chỉ số trung bình.
- Tác động đã đo, tác động quy đổi và phần chưa đo được tách rõ.
- Giả định, giới hạn suy rộng, câu hỏi nguyên nhân và việc tiếp theo.

Khi so sánh các vấn đề, giữ cùng cách đo hoặc giải thích khác biệt. Khi dùng làm dữ liệu nền, lưu định nghĩa và thời điểm chốt để kỳ sau có thể tính lại theo cùng nguyên tắc. Nếu đổi công thức, phải xem lại khả năng so sánh trước–sau.

Lượng hóa hữu ích khi biến nhận định chung thành bằng chứng đủ rõ cho một quyết định. Kết quả tốt cho biết không chỉ vấn đề lớn đến đâu trong dữ liệu đã có, mà còn chỉ ra điều gì cần kiểm chứng trước khi chọn cách xử lý.