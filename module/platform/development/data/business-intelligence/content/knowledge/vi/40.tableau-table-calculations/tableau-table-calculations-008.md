# Phân tích kết quả thay đổi khi sắp xếp hoặc ẩn một phần dữ liệu

## 1. Vì sao sắp xếp và ẩn dữ liệu có thể làm thay đổi Table Calculation?

Trong Tableau, table calculation được tính trên các mark đang có trong view. Thứ tự mark và tập mark thuộc cùng một partition quyết định kết quả của các phép tính như running total, rank, moving average và percent of total.

Khi người xem sắp xếp sản phẩm theo doanh thu, thứ tự cộng dồn thay đổi. Khi họ ẩn một mark, mark đó có thể không còn nhìn thấy nhưng dữ liệu vẫn tham gia table calculation. Nếu họ loại sản phẩm bằng Exclude hoặc dimension filter, dữ liệu bị loại khỏi view trước khi table calculation chạy; tổng và tỷ lệ có thể thay đổi. Ba thao tác nhìn khá giống nhau trên màn hình nhưng có ý nghĩa khác nhau.

Trong chương **Table Calculation trong Tableau** của module **BUSINESS_INTELLIGENCE**, bài này dùng dữ liệu doanh số sản phẩm để phân tích tác động của sort, Hide, Exclude, filter và table calculation filter. Bạn sẽ cấu hình addressing/partitioning, so sánh running total và percent of total, rồi kiểm thử để bảo đảm người đọc hiểu đúng kết quả.

Sau bài học, bạn có thể:

- Giải thích table calculation chạy trên các mark trong view.
- Phân biệt addressing, partitioning và thứ tự sắp xếp.
- Nhận biết phép tính nào thay đổi khi đổi sort order.
- Phân biệt Hide với Exclude và dimension filter.
- Giải thích vì sao mark bị ẩn vẫn có thể tham gia table calculation.
- Dự đoán tác động tới running total, rank và percent of total.
- Cấu hình và kiểm tra table calculation theo đúng câu hỏi phân tích.

## 2. Bộ dữ liệu thực hành

Tạo một nguồn dữ liệu có một dòng cho mỗi sản phẩm trong một kỳ:

| Product | Category | Sales (nghìn VND) |
|---|---|---:|
| A | Accessories | 400 |
| B | Accessories | 300 |
| C | Displays | 200 |
| D | Displays | 80 |
| E | Computers | 20 |
| **Tổng** | | **1.000** |

Các giá trị 400, 300, 200, 80 và 20 là đơn vị doanh thu giả định (nghìn VND) để phép tính dễ theo dõi. Mỗi sản phẩm xuất hiện một lần trong fixture. Trong dữ liệu thật, fact có thể có nhiều giao dịch cho cùng một sản phẩm; Tableau sẽ tổng hợp Sales theo Product trong view trước khi table calculation được tính.

### 2.1. Tạo calculated fields

Trong thực tế, có thể dùng trực tiếp SUM([Sales]) trong công thức. Tạo calculated field tên **Running Sales**:

~~~tableau
RUNNING_SUM(SUM([Sales]))
~~~

Tạo calculated field tên **Sales % of Total**:

~~~tableau
SUM([Sales]) / WINDOW_SUM(SUM([Sales]))
~~~

Tạo calculated field tên **Sales Rank** để xếp hạng doanh thu giảm dần:

~~~tableau
RANK(SUM([Sales]), 'desc')
~~~

Các trường này là table calculations. Chúng được tính sau khi Tableau tổng hợp dữ liệu thành các mark trong view. Kết quả phụ thuộc cách cấu hình Compute Using và partition.

## 3. Hiểu addressing và partitioning

Hai khái niệm này quyết định table calculation đi qua dữ liệu như thế nào:

- **Addressing:** dimension mà table calculation đi dọc theo. Đây là thứ tự các mark được tính lần lượt.
- **Partitioning:** nhóm mark mà trong đó phép tính được thực hiện; khi sang partition khác, table calculation thường bắt đầu lại.

Ví dụ, trong view có Category và Product:

- Nếu Product là addressing và Category là partitioning, running total bắt đầu lại từ đầu trong mỗi Category.
- Nếu cả Category và Product đều là addressing, phép tính có thể chạy xuyên qua các Category tùy thứ tự sắp xếp.

~~~mermaid
flowchart TD
    A["Các mark trong view"] --> B["Chia thành partition"]
    B --> C["Sắp xếp mark trong partition"]
    C --> D["Addressing: đi qua từng mark"]
    D --> E["Table calculation"]
    E --> F["Hiển thị kết quả trên view"]
~~~

### 3.1. Cấu hình Compute Using

Trong worksheet:

1. Kéo Product vào Rows.
2. Kéo SUM(Sales) vào Columns hoặc Text.
3. Kéo RUNNING_SUM(SUM(Sales)) vào Text.
4. Nhấp phải pill table calculation và chọn **Edit Table Calculation**.
5. Chọn **Specific Dimensions**.
6. Đánh dấu Product là addressing.
7. Nếu view có Category, bỏ chọn Category để Category là partitioning (phép tính khởi động lại theo từng nhóm).

Có thể chọn Table (Down), Table (Across), Pane (Down), Pane (Across) hoặc Specific Dimensions. Đừng chỉ chọn theo thói quen; hãy kiểm tra các mark thực sự được tính trong từng partition.

## 4. Kết quả ban đầu khi sắp xếp doanh thu giảm dần

Đặt Product trên Rows, SUM(Sales), Running Sales, Sales % of Total và Sales Rank trong view. Sort Product theo SUM(Sales) giảm dần.

| Thứ tự | Product | Sales | Running Sales | Sales % of Total | Sales Rank |
|---:|---|---:|---:|---:|---:|
| 1 | A | 400 | 400 | 40% | 1 |
| 2 | B | 300 | 700 | 30% | 2 |
| 3 | C | 200 | 900 | 20% | 3 |
| 4 | D | 80 | 980 | 8% | 4 |
| 5 | E | 20 | 1.000 | 2% | 5 |

Running Sales cộng doanh thu theo thứ tự mark. Sales % of Total chia doanh thu của từng sản phẩm cho tổng doanh thu trong partition. Sales Rank xếp hạng giá trị doanh thu giảm dần.

## 5. Thay đổi sort order

Sort order có thể ảnh hưởng trực tiếp đến các phép tính phụ thuộc thứ tự, chẳng hạn running total, running average, moving calculation hoặc FIRST/LAST/INDEX. Khi thứ tự mark đổi, chuỗi tích lũy cũng đổi.

### 5.1. Sắp xếp tăng dần theo doanh thu

Đổi sort Product theo SUM(Sales) tăng dần:

| Thứ tự | Product | Sales | Running Sales | Sales % of Total | Sales Rank |
|---:|---|---:|---:|---:|---:|
| 1 | E | 20 | 20 | 2% | 5 |
| 2 | D | 80 | 100 | 8% | 4 |
| 3 | C | 200 | 300 | 20% | 3 |
| 4 | B | 300 | 600 | 30% | 2 |
| 5 | A | 400 | 1.000 | 40% | 1 |

Nhận xét:

- Running Sales thay đổi vì thứ tự cộng dồn thay đổi.
- Sales % of Total không đổi vì tổng doanh thu và doanh thu từng sản phẩm vẫn như cũ.
- Sales Rank không đổi theo từng sản phẩm vì biểu thức RANK vẫn xếp hạng giá trị Sales giảm dần; chỉ vị trí hiển thị của mark thay đổi.

Nếu rank được cấu hình trên dimension/partition khác, hoặc dữ liệu có ties, hãy kiểm tra cách xử lý tie và Compute Using. Không suy luận rank chỉ từ thứ tự hiển thị.

### 5.2. Sắp xếp theo Category rồi Product

Sắp xếp Category theo alphabet và Product theo alphabet trong từng Category. Thứ tự mark lúc này là A, B, E, C, D:

| Product | Sales | Running Sales | Sales % of Total | Sales Rank |
|---|---:|---:|---:|---:|
| A | 400 | 400 | 40% | 1 |
| B | 300 | 700 | 30% | 2 |
| E | 20 | 720 | 2% | 5 |
| C | 200 | 920 | 20% | 3 |
| D | 80 | 1.000 | 8% | 4 |

Trong ví dụ này, cấu hình table calculation dùng cả Category và Product làm addressing để running total đi xuyên qua các nhóm theo thứ tự Category rồi Product. Vì vậy E được cộng trước C và D, làm Running Sales thay đổi. Sales % of Total vẫn không đổi vì tập mark và tổng doanh thu không đổi. Sales Rank vẫn phản ánh doanh thu, không phải vị trí Category/Product trên màn hình. Nếu để Category là partitioning, running total sẽ bắt đầu lại ở mỗi Category và kết quả sẽ khác.

### 5.3. Sort không luôn làm mọi table calculation thay đổi

| Table calculation | Tác động thường gặp khi đổi thứ tự mark |
|---|---|
| RUNNING_SUM | Thay đổi giá trị cộng dồn theo từng mark |
| RUNNING_AVG | Thay đổi trung bình tích lũy theo thứ tự |
| INDEX | Thay đổi chỉ số vị trí |
| FIRST / LAST | Thay đổi vị trí tương đối đầu/cuối |
| RANK(SUM(Sales)) | Thứ hạng theo giá trị Sales thường giữ nguyên; vị trí hiển thị đổi |
| Percent of total | Không đổi nếu partition và tập mark không đổi |
| WINDOW_SUM | Tổng cửa sổ không đổi nếu tập mark trong cửa sổ không đổi |

Kết quả chính xác phụ thuộc addressing, partitioning và phạm vi window. Khi đổi sort, hãy kiểm tra cả thứ tự hiển thị lẫn cấu hình table calculation.

### 5.4. Thao tác sort trong Tableau

Để sắp xếp Product theo doanh thu:

1. Nhấp phải Product trên Rows.
2. Chọn **Sort**.
3. Ở Sort By, chọn **Field**.
4. Chọn Field = Sales, Aggregation = SUM.
5. Chọn Order = Descending hoặc Ascending.
6. Kiểm tra thứ tự mark trong view và Running Sales sau khi sort.

Để sắp xếp theo Category rồi Product, đưa Category lên trước Product trong Rows và cấu hình sort cho từng dimension. Nếu muốn running total đi xuyên qua Category, đặt cả Category và Product làm addressing. Nếu muốn running total bắt đầu lại ở từng Category, đặt Product làm addressing và Category làm partitioning. Sort một dimension không tự quyết định dimension đó là addressing hay partitioning.

## 6. Ẩn một mark bằng Hide

Giả sử người xem không muốn nhìn thấy Product B nhưng vẫn muốn phép tính dựa trên toàn bộ dữ liệu trong partition. Chọn mark B, nhấp phải và chọn **Hide**.

Hide làm mark không còn hiển thị trong view. Dữ liệu của mark bị ẩn vẫn có thể được giữ trong phép tính trên partition; thao tác này khác với việc loại dữ liệu khỏi tập tính toán. Có thể dùng **Show Hidden Data** để xem lại dữ liệu đã ẩn.

Nếu sort giảm dần và ẩn B, kết quả của các mark còn hiển thị:

| Product hiển thị | Sales | Running Sales | Sales % of Total | Sales Rank |
|---|---:|---:|---:|---:|
| A | 400 | 400 | 40% | 1 |
| C | 200 | 900 | 20% | 3 |
| D | 80 | 980 | 8% | 4 |
| E | 20 | 1.000 | 2% | 5 |

B không hiện trên bảng, nhưng vẫn được tính trong running total, percent of total và rank:

- Running Sales tại C là 900, vì 400 của A cộng 300 của B (đang ẩn) rồi mới cộng 200 của C.
- Sales % of Total của A, C, D, E cộng lại bằng 70%, vì 30% của B vẫn nằm trong mẫu số nhưng mark B không hiển thị.
- Rank của C vẫn là 3 vì B vẫn đứng trước C theo doanh thu.

Đây là hành vi hữu ích khi muốn tạm làm gọn màn hình mà vẫn giữ bối cảnh tính toán đầy đủ.

## 7. Loại một mark bằng Exclude hoặc dimension filter

Nếu mục tiêu là phân tích doanh thu **không bao gồm Product B**, cần loại B khỏi dữ liệu của view. Nhấp phải mark B và chọn **Exclude**, hoặc dùng dimension filter để loại B.

Dimension filter được áp dụng trước table calculations. Khi B bị loại, partition chỉ còn A, C, D và E. Kết quả:

| Product | Sales | Running Sales | Sales % of Total | Sales Rank |
|---|---:|---:|---:|---:|
| A | 400 | 400 | 57,14% | 1 |
| C | 200 | 600 | 28,57% | 2 |
| D | 80 | 680 | 11,43% | 3 |
| E | 20 | 700 | 2,86% | 4 |
| **Tổng còn lại** | **700** | | **100%** | |

Khác với Hide:

- Tổng Sales giảm từ 1.000 xuống 700.
- Running Sales được tính lại chỉ trên A, C, D và E.
- Percent of Total dùng mẫu số 700.
- Rank được tính lại trên bốn sản phẩm còn lại.

Chọn Hide khi muốn tạm ẩn mark nhưng giữ dữ liệu trong bối cảnh tính toán. Chọn Exclude/filter khi muốn loại dữ liệu khỏi phạm vi phân tích.

## 8. Phân biệt Hide, Exclude và table calculation filter

Ba cách có thể làm mark biến mất khỏi màn hình nhưng thứ tự thực thi khác nhau:

| Thao tác | Mark có hiển thị? | Dữ liệu có tham gia table calculation? | Tác động tới tổng |
|---|---|---|---|
| Hide | Không | Thường vẫn có | Tổng/partition vẫn tính cả mark bị ẩn |
| Exclude hoặc dimension filter | Không | Không, nếu bị loại trước table calculation | Tổng và phép tính được tính lại trên tập còn lại |
| Table calculation filter | Không nếu không thỏa điều kiện | Có; filter chạy sau table calculation | Giá trị đã tính không đổi chỉ vì mark bị ẩn bởi table calc filter |

Ví dụ, tạo table calculation filter để chỉ hiển thị bốn sản phẩm có rank tốt nhất:

~~~tableau
RANK(SUM([Sales]), 'desc') <= 4
~~~

Đưa trường này vào Filters và giữ True. Table calculation được tính trên partition trước, sau đó mark có rank 5 bị ẩn khỏi view. Với fixture này, nếu E bị ẩn bằng table calculation filter:

- Sales % of Total của A, B, C, D vẫn là 40%, 30%, 20%, 8%.
- Tổng tỷ lệ đang hiển thị là 98%, vì E chiếm 2% nhưng bị ẩn sau khi tính.
- Running Sales của D vẫn là 980; phép tính đã bao gồm E ở vị trí sau trong thứ tự mark, dù mark E không được hiển thị.

Table calculation filter hữu ích khi muốn hiển thị Top N mà vẫn tính tỷ lệ trên toàn bộ partition. Nếu muốn tỷ lệ chỉ tính trên Top N, cần dùng dimension filter hoặc một phép tính được thiết kế rõ ràng cho mẫu số Top N.

## 9. Thứ tự lọc và table calculations

Tableau có thứ tự thực thi các loại filter. Ở mức khái quát, extract/data source/context/dimension/measure filters được áp dụng trước table calculation; table calculation filter được áp dụng sau khi table calculation đã được tính.

~~~mermaid
flowchart TD
    A["Nguồn dữ liệu"] --> B["Extract / Data Source filters"]
    B --> C["Context filters"]
    C --> D["Dimension filters"]
    D --> E["Tạo marks và aggregate trong view"]
    E --> F["Table calculations"]
    F --> G["Table calculation filters"]
    G --> H["Hiển thị marks"]
~~~

Sơ đồ rút gọn để giải thích tình huống trong bài; thứ tự đầy đủ của Tableau còn có các bước như FIXED LOD, INCLUDE/EXCLUDE LOD, measure filters và sorting. Khi dùng LOD hoặc nhiều loại filter cùng lúc, cần đối chiếu đúng order of operations thay vì chỉ dựa vào sơ đồ tổng quát này.

### 9.1. Ví dụ về mẫu số

Với dữ liệu ban đầu:

\[
\text{A percent} = 400/1000 = 40\%
\]

Nếu B bị Hide hoặc E bị ẩn bởi table calculation filter, mẫu số vẫn là 1.000. Nếu B bị Exclude/dimension filter, mẫu số còn 700:

\[
\text{A percent after Exclude B} = 400/700 = 57,14\%
\]

Sự thay đổi không đến từ phép chia mà đến từ tập dữ liệu được đưa vào mẫu số.

## 10. Cấu hình table calculation khi có nhiều dimension

Giả sử view có Category và Product. Muốn running total khởi động lại trong từng Category:

1. Đặt Category trên Rows trước Product.
2. Đặt Product bên dưới Category.
3. Thêm RUNNING_SUM(SUM([Sales])).
4. Chọn Edit Table Calculation → Specific Dimensions.
5. Đánh dấu Product là addressing.
6. Để Category không được đánh dấu, nghĩa là Category là partition.
7. Chọn sort trong từng Category theo Sales tăng/giảm tùy câu hỏi.

Nếu đánh dấu cả Category và Product làm addressing, phép tính có thể chạy xuyên qua các Category thay vì reset tại từng nhóm. Hãy xem preview kết quả và xác nhận giá trị đầu tiên của mỗi partition có bắt đầu lại đúng hay không.

Với dữ liệu mẫu và Category là partition, kết quả sort Category/Product tăng theo alphabet sẽ là:

| Category | Product | Sales | Running Sales trong Category |
|---|---|---:|---:|
| Accessories | A | 400 | 400 |
| Accessories | B | 300 | 700 |
| Computers | E | 20 | 20 |
| Displays | C | 200 | 200 |
| Displays | D | 80 | 280 |

Khi chuyển Category từ partitioning sang addressing, Running Sales trở thành chuỗi liên tục 400, 700, 720, 920, 1.000 như ví dụ ở mục 5.2.

### 10.1. Table Down và Table Across

| Cấu hình | Hướng tính |
|---|---|
| Table (Down) | Đi dọc theo các mark trong bảng |
| Table (Across) | Đi ngang theo các mark trong bảng |
| Pane (Down) | Đi dọc trong từng pane |
| Pane (Across) | Đi ngang trong từng pane |
| Specific Dimensions | Chọn rõ dimension dùng làm addressing và partitioning |

Thay đổi layout từ Rows sang Columns có thể khiến Table Down/Across đi theo hướng khác. Specific Dimensions thường dễ kiểm soát hơn trong view phức tạp.

## 11. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Running total đổi khi sort | Thứ tự addressing thay đổi | Xác nhận sort order là thứ tự mong muốn cho tích lũy |
| Percent of total không đổi khi sort | Tổng và tập mark không đổi | Đây thường là kết quả đúng |
| Hide mark nhưng tổng vẫn tính mark đó | Hide giữ dữ liệu cho phép tính | Dùng Exclude/filter nếu cần loại khỏi phạm vi |
| Exclude làm tỷ lệ tăng | Mẫu số giảm sau khi loại dữ liệu | Kiểm tra lại câu hỏi có muốn tính trên tập còn lại không |
| Top N filter làm tổng tỷ lệ nhỏ hơn 100% | Table calc filter ẩn mark sau khi tính | Nếu cần tỷ lệ Top N, dùng filter trước table calculation hoặc tính mẫu số riêng |
| Running total không reset theo Category | Category đang là addressing thay vì partitioning | Chọn Specific Dimensions và bỏ đánh dấu Category |
| Rank đổi bất ngờ | Compute Using/partition hoặc tie handling không đúng | Kiểm tra expression, direction và addressing |
| Running total bị lặp | Table calc đang tính theo nhiều dimension không mong muốn | Kiểm tra mark level và addressing |
| Kết quả khác sau khi thêm field vào view | Grain của mark và partition thay đổi | Xác định lại mỗi mark đại diện cho nhóm nào |

## 12. Ma trận kiểm thử

Dùng dữ liệu năm sản phẩm ở mục 2, sort doanh thu giảm dần và Compute Using = Product:

| Test | Thao tác | Kết quả mong đợi |
|---|---|---|
| T01 — Baseline | Hiển thị toàn bộ sản phẩm | Total Sales 1.000; percent total = 100% |
| T02 — Sort descending | Sort Sales giảm dần | Running Sales 400, 700, 900, 980, 1.000 |
| T03 — Sort ascending | Sort Sales tăng dần | Running Sales 20, 100, 300, 600, 1.000 |
| T04 — Percent after sort | Đổi sort tăng/giảm | Percent theo từng sản phẩm không đổi |
| T05 — Rank after sort | Đổi sort alphabet | Rank theo Sales vẫn A=1, B=2, C=3, D=4, E=5 |
| T06 — Hide B | Chọn B → Hide | B không hiển thị; C vẫn có Running Sales 900 và Percent 20% |
| T07 — Exclude B | Chọn B → Exclude | Total còn 700; A có Percent 57,14%; C có Running Sales 600 |
| T08 — Table calc filter | Lọc RANK <= 4 | E ẩn; percent A–D cộng 98%; Running Sales D = 980 |
| T09 — Partition by Category | Category partition, Product addressing | Running total reset trong từng Category |
| T10 — Add dimension | Thêm Month vào view | Xác nhận lại mark level và partition |
| T11 — Restore hidden data | Show Hidden Data | Mark đã Hide có thể được hiển thị lại |
| T12 — Filter scope | Thay dimension/context filter | Xác nhận tập mark trước table calculation và mẫu số |

## 13. Bài tập thực hành

Một báo cáo doanh thu có năm sản phẩm:

| Product | Sales |
|---|---:|
| Alpha | 500 |
| Beta | 250 |
| Gamma | 150 |
| Delta | 70 |
| Epsilon | 30 |

**Yêu cầu:**

1. Tính Running Sales và Sales % of Total khi sort giảm dần.
2. Tính Running Sales khi sort tăng dần.
3. Ẩn Beta bằng Hide. Tính Running Sales tại Gamma và tổng percent đang hiển thị.
4. Exclude Beta. Tính lại tổng Sales, percent của Alpha và Running Sales tại Gamma.
5. Tạo table calculation filter chỉ hiển thị rank từ 1 đến 3. Giải thích vì sao percent hiển thị không nhất thiết cộng thành 100%.
6. Giải thích addressing và partitioning nếu có thêm Category.
7. Nêu khi nào nên dùng Hide và khi nào nên dùng Exclude.

### Đáp án tự đối chiếu

**Sort giảm dần:** Alpha 500, Beta 250, Gamma 150, Delta 70, Epsilon 30; tổng 1.000.

| Product | Running Sales giảm dần | Percent of Total |
|---|---:|---:|
| Alpha | 500 | 50% |
| Beta | 750 | 25% |
| Gamma | 900 | 15% |
| Delta | 970 | 7% |
| Epsilon | 1.000 | 3% |

**Sort tăng dần:** Epsilon 30, Delta 100, Gamma 250, Beta 500, Alpha 1.000.

**Hide Beta:** Gamma có Running Sales 900; percent các mark còn nhìn thấy cộng 75% (50% + 15% + 7% + 3%), vì 25% của Beta vẫn ở mẫu số.

**Exclude Beta:** Tổng còn 750; Alpha có percent 500/750 = 66,67%; Running Sales tại Gamma = 500 + 150 = 650.

**Table calculation filter Rank <= 3:** chỉ Alpha, Beta và Gamma hiển thị; percent vẫn là 50%, 25%, 15%, tổng 90% vì Delta và Epsilon vẫn thuộc partition khi tính.

Addressing là Product; Category là partition nếu muốn phép tính bắt đầu lại trong từng nhóm. Dùng Hide khi chỉ muốn tạm ẩn mark mà vẫn giữ nó trong ngữ cảnh tính toán; dùng Exclude khi muốn loại dữ liệu khỏi phạm vi phân tích.

## 14. Checklist và ghi nhớ

- [ ] Đã xác định mỗi mark trong view đại diện cho grain nào.
- [ ] Đã cấu hình addressing và partitioning rõ ràng.
- [ ] Đã kiểm tra sort order trước khi dùng running calculation.
- [ ] Đã xác nhận rank dựa trên đúng measure và chiều tăng/giảm.
- [ ] Đã phân biệt Hide với Exclude và dimension filter.
- [ ] Đã kiểm tra mẫu số của percent of total khi mark bị ẩn hoặc bị loại.
- [ ] Đã hiểu table calculation filter chạy sau phép tính.
- [ ] Đã kiểm tra partition có reset đúng theo Category/Region hay không.
- [ ] Đã thử Show Hidden Data để khôi phục mark bị ẩn.
- [ ] Đã kiểm tra kết quả sau khi thêm/bớt dimension hoặc thay layout.
- [ ] Đã đối chiếu tổng doanh thu và các phép tính với dữ liệu gốc.

Sort order quyết định thứ tự mà các table calculation phụ thuộc vị trí đi qua các mark; vì vậy running total, running average, INDEX và FIRST/LAST có thể đổi khi sắp xếp. Hide làm mark biến mất khỏi màn hình nhưng thường vẫn giữ dữ liệu trong phép tính; Exclude và dimension filter loại dữ liệu trước table calculation nên có thể thay đổi tổng, mẫu số và rank. Table calculation filter ẩn mark sau khi phép tính đã chạy. Hãy kiểm tra addressing, partitioning, loại filter và mẫu số trước khi diễn giải mọi thay đổi trên dashboard.
