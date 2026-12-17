# LIS mất kết nối trong khi mẫu vẫn đang được xử lý

> **Phạm vi bắt buộc:** Bài này chỉ nghiên cứu nhãn giấy của **hai tập dữ liệu hành chính giả lập A và B**, cùng **một khoảng trống dòng thời gian tưởng tượng**. Trong toàn bài, “mẫu” chỉ có nghĩa là **thẻ/nhãn mẫu giấy**. Tiêu đề được giữ nguyên như tên đề bài, không phải bằng chứng về một diễn biến thực tế. Mọi nghiệp vụ chuyên môn bên ngoài hai tập dữ liệu là **hộp kín tuyệt đối, không được mô hình hóa**. Nội dung chỉ gồm mã định danh không mang nghĩa, xuất xứ của lời ghi nhận, mức độ chưa chắc chắn và các ảnh chụp tài liệu có phiên bản.

> **Trọng tâm bài học:** Đối chiếu nhãn của A và B bằng tên ảnh chụp, phiên bản và xuất xứ của từng lời ghi để viết một chú giải có thể kiểm chứng trên tài liệu. **Nguyên tắc cốt lõi:** Chỉ gọi là liên hệ tường minh khi B nêu đích danh phiên bản nhãn A; giữ mức “chưa xác định” khi căn cứ thiếu và không biến thứ tự ảnh chụp thành nguyên nhân.

## Mục tiêu học tập

- Phân biệt mã nhãn, mã phiên bản, mã gợi ý liên hệ và mã ảnh chụp tài liệu.
- Chỉ ra xuất xứ của từng nhận định thay vì dựa vào tên sự cố.
- Đối chiếu hai tập nhãn mà không tự gán quan hệ dựa trên sự giống nhau của mã.
- Trình bày khoảng trống dòng thời gian mà không điền thêm sự kiện tưởng tượng.
- Giữ lại phiên bản cũ khi có chú giải tài liệu mới, đồng thời nêu chính xác kết luận nào thay đổi.

## 1. Câu hỏi nghiệp vụ thực sự của bài học

Trong phạm vi **BUSINESS_DOMAIN_HEALTHCARE**, một người phân tích có thể được giao một tiêu đề sự cố khá cụ thể nhưng chỉ có ít tài liệu hành chính. Sai lầm dễ gặp là biến cách gọi của sự cố thành lời giải thích đã được xác nhận.

Ở bài này, câu hỏi cần trả lời là:

**Với đúng các ảnh chụp tài liệu đang có, ta biết gì về quan hệ giữa nhãn của A và nhãn của B, điều gì chưa biết, và kết luận nào phải để ngỏ?**

Không có mục tiêu suy ra hoạt động của miền hộp kín. Không có mục tiêu giải thích hay thay đổi trạng thái của một hệ thống thực tế. Bản phân tích tốt phải giúp người đọc thấy rõ giới hạn của tài liệu, kể cả khi kết luận cuối cùng vẫn là “chưa đủ căn cứ”.

Kiến thức BA cơ bản không được giảng lại ở đây. Trọng tâm là cách đọc một hồ sơ sự cố hành chính có bằng chứng không đầy đủ trong bối cảnh cơ sở y tế.

## 2. Từ vựng và giới hạn định danh

Tất cả mã trong bài đều là mã hư cấu, không chứa tên người, thông tin liên hệ hoặc nội dung chuyên môn.

| Khái niệm | Nghĩa duy nhất trong bài | Không được suy ra |
|---|---|---|
| Tập A, tập B | Hai tập nhãn giấy hành chính giả lập | Cấu trúc hay chức năng của hệ thống thực tế |
| Nhãn | Một mục tài liệu có mã riêng, ví dụ `A-11` | Một đối tượng ngoài tài liệu |
| Phiên bản nhãn | Cách ghi của một nhãn tại một phiên bản, ví dụ `B-21/v2` | Một diễn biến tương ứng bên ngoài tài liệu |
| Ảnh chụp tài liệu | Một phiên bản tài liệu được cố định để đọc, ví dụ `A:a1` | Toàn bộ lịch sử hoặc trạng thái hiện tại của A |
| Mã gợi ý liên hệ | Chuỗi được ghi cạnh nhãn, ví dụ `K-03` | Bằng chứng rằng hai nhãn có cùng đối tượng tham chiếu |
| Tham chiếu tường minh | Lời ghi rõ một nhãn liên hệ với nhãn nào, có nơi xuất hiện và vai trò tác giả | Bảo đảm lời ghi ấy đúng ở mọi bối cảnh |
| Khoảng trống tài liệu | Một đoạn trong dòng thời gian không có lời ghi nhận được cung cấp | Bằng chứng không có sự kiện hoặc có một sự kiện cụ thể |
| Chú giải kết luận | Nhận định của người đọc về một cặp ảnh chụp xác định | Một tập dữ liệu nghiệp vụ thứ ba |

`A-11` không phải mã hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định hay kết quả. Những loại đối tượng đó có ý nghĩa nghiệp vụ khác nhau và không có trong dữ kiện của bài. Không được tự đổi tên một mã nhãn thành một trong các loại mã ấy để lấp chỗ thiếu.

Tương tự, từ “phiên bản” ở đây chỉ nói về tài liệu. Một thay đổi chữ trên nhãn không đủ để chứng minh có thay đổi tương ứng trong miền hộp kín.

## 3. Bộ dữ kiện giả lập duy nhất

### 3.1. Ba ảnh chụp thuộc đúng hai tập dữ liệu

Ta được cung cấp:

| Ảnh chụp | Thuộc tập | Mốc ghi trên tài liệu | Nội dung được cung cấp |
|---|---|---|---|
| `A:a1` | A | `T0` | Bốn nhãn hành chính |
| `B:b1` | B | `T0` | Hai nhãn hành chính |
| `B:b2` | B | `T1` | Ba nhãn hành chính, trong đó một nhãn có phiên bản mới |

`T0` và `T1` chỉ là hai mốc thứ tự tưởng tượng, với `T0` đứng trước `T1`. Không có giờ thực tế, độ dài khoảng cách hay cam kết thời hạn. Không được tự quy đổi khoảng cách giữa chúng thành phút, giờ hoặc mức độ ảnh hưởng.

Không có `A:a2`. Không có tài liệu mô tả đoạn giữa `T0` và `T1`. Việc có `B:b2` không bổ sung một ảnh chụp mới cho A.

### 3.2. Nội dung của `A:a1`

| Nhãn và phiên bản | Mã gợi ý liên hệ | Chữ hành chính trên nhãn | Vai trò tác giả ghi trong ảnh chụp |
|---|---|---|---|
| `A-11/v1` | `K-01` | `Mục A số 11` | `VA` |
| `A-12/v1` | `K-02` | `Mục A số 12` | `VA` |
| `A-13/v1` | `K-03` | `Mục A số 13` | `VA` |
| `A-14/v1` | `K-03` | `Mục A số 14` | `VA` |

`VA` là vai trò hư cấu chịu trách nhiệm về lời ghi trong ảnh chụp A. Đề bài không cung cấp bất kỳ thuộc tính nào khác của vai trò này.

Hai nhãn cuối cùng cùng có chuỗi `K-03`. Dữ kiện này chỉ cho phép nói “hai nhãn có cùng mã gợi ý được ghi trên tài liệu”. Đề bài không tuyên bố mã gợi ý là duy nhất, cũng không cho biết hai nhãn đó có thể thay thế cho nhau.

### 3.3. Nội dung của `B:b1`

| Nhãn và phiên bản | Mã gợi ý liên hệ | Tham chiếu được ghi tường minh | Chữ hành chính | Vai trò tác giả |
|---|---|---|---|---|
| `B-21/v1` | `K-01` | `A-11/v1` | `Mục B số 21` | `VB` |
| `B-22/v1` | `K-02` | `A-12/v1` | `Mục B số 22` | `VB` |

Tham chiếu là lời ghi trong tập B, do vai trò hư cấu `VB` đứng tên. Nó không phải lời xác nhận độc lập từ A và cũng không biến mã gợi ý thành khóa định danh chung.

### 3.4. Nội dung của `B:b2`

| Nhãn và phiên bản | Mã gợi ý liên hệ | Tham chiếu được ghi tường minh | Chữ hành chính | Ghi chú về phiên bản |
|---|---|---|---|---|
| `B-21/v2` | `K-01` | `A-11/v1` | `Mục B số 21, chú giải chữ phiên bản 2` | Ghi tiền nhiệm là `B-21/v1`; vai trò tác giả `VB` |
| `B-22/v1` | `K-02` | `A-12/v1` | `Mục B số 22` | Cùng phiên bản đã xuất hiện trong `B:b1`; vai trò tác giả `VB` |
| `B-23/v1` | `K-03` | Không được cung cấp | `Mục B số 23` | Xuất hiện trong `B:b2`; vai trò tác giả `VB` |

Những mô tả này chỉ là các lời ghi của tài liệu. Cụm “xuất hiện trong `B:b2`” không đồng nghĩa với “được tạo ra đúng tại `T1`”. Tương tự, một phiên bản có mặt ở hai ảnh chụp không trở thành hai phiên bản khác nhau.

## 4. Tách điều quan sát được khỏi điều được khẳng định

Một câu kết luận nên có bốn thành phần:

1. **Nội dung:** đang nói điều gì?
2. **Căn cứ:** ảnh chụp nào, nhãn nào, phiên bản nào chứa thông tin đó?
3. **Tác giả lời ghi:** ai được tài liệu nêu là người hoặc vai trò đứng tên?
4. **Giới hạn:** nhận định chưa chứng minh điều gì?

Trong bài, xuất xứ của lời ghi được gọi là **provenance**. W3C mô tả provenance là thông tin về nguồn gốc hình thành dữ liệu và các chủ thể liên quan, giúp người đọc đánh giá độ tin cậy. Bài chỉ mượn cách đặt câu hỏi về xuất xứ, không triển khai một hệ thống kỹ thuật theo chuẩn này. [W3C PROV-Overview](https://www.w3.org/TR/prov-overview/)

Ví dụ:

| Nhận định | Căn cứ cụ thể | Giới hạn cần đi kèm |
|---|---|---|
| `A:a1` chứa bốn mã nhãn khác nhau | Bốn dòng `A-11` đến `A-14` của `A:a1` | Không khẳng định A ở `T1` vẫn có đúng bốn nhãn |
| B có lời ghi tham chiếu từ `B-21/v2` tới `A-11/v1` | Dòng `B-21/v2` của `B:b2`, tác giả `VB` | Chỉ là quan hệ được tài liệu B khẳng định |
| Chữ của `B-21/v2` khác chữ của `B-21/v1` | Hai phiên bản trong `B:b2` và `B:b1` | Không suy ra thay đổi ngoài tài liệu |
| Hai nhãn A cùng có `K-03` | `A-13/v1` và `A-14/v1` trong `A:a1` | Không đủ căn cứ gộp hai nhãn |
| Chưa có tham chiếu tường minh từ `B-23/v1` tới một nhãn A cụ thể | Dòng `B-23/v1` của `B:b2` không cung cấp tham chiếu | Không khẳng định quan hệ đó không tồn tại ở tài liệu chưa được cung cấp |

Nên dùng ba mức diễn đạt, không tự gán phần trăm xác suất:

- **Quan sát từ ảnh chụp:** nội dung có thể chỉ trực tiếp trên một ảnh chụp đã nêu tên.
- **Lời khẳng định có xuất xứ:** tài liệu nói có một quan hệ hoặc một tiền nhiệm, với vai trò tác giả xác định.
- **Chưa xác định:** dữ kiện không đủ hoặc có nhiều cách hiểu chưa phân biệt được.

Một lời khẳng định có xuất xứ vẫn có thể chưa được xác minh độc lập. Việc ghi rõ xuất xứ làm cho lời khẳng định có thể truy nguyên, không tự biến nó thành sự thật tuyệt đối.

## 5. Đọc khoảng trống dòng thời gian

Đây là sơ đồ quan hệ giữa các ảnh chụp tài liệu, không phải sơ đồ hoạt động của cơ sở y tế hay của một hệ thống:

```mermaid
flowchart LR
    A1["A:a1 tại T0: 4 nhãn giấy"]
    B1["B:b1 tại T0: 2 nhãn giấy"]
    GAP["Khoảng T0 đến T1: không có lời ghi nhận được cung cấp"]
    B2["B:b2 tại T1: 3 nhãn giấy"]
    AU["A tại T1: chưa có ảnh chụp được cung cấp"]
    A1 -. "giới hạn tri thức về A" .-> GAP
    B1 -. "giới hạn tri thức về B" .-> GAP
    GAP -. "ảnh chụp B tiếp theo được cung cấp" .-> B2
    GAP -. "câu hỏi về A còn để ngỏ" .-> AU
```

Các đường nét đứt chỉ thể hiện giới hạn của tập tài liệu. Chúng không biểu diễn một đường truyền, một thao tác hay một quan hệ nhân quả.

### 5.1. Những điều có thể nói

- Có tài liệu A và B được gắn mốc `T0`.
- Có tài liệu B khác được gắn mốc `T1`.
- Bộ dữ kiện không có lời ghi nhận cho khoảng giữa hai mốc.
- Việc đối chiếu `A:a1` với `B:b2` sử dụng hai ảnh chụp khác mốc.

### 5.2. Những điều phải để ngỏ

- Trong khoảng trống đã có hay không có một thay đổi tài liệu nào khác.
- Phiên bản đầu tiên hoặc cuối cùng trong toàn bộ lịch sử là phiên bản nào.
- Tại sao các ảnh chụp có nội dung khác nhau.
- A có nội dung gì tại `T1`.
- Tiêu đề sự cố có mô tả đúng nguyên nhân hay không.

Không được thay câu “không có lời ghi nhận được cung cấp” bằng câu “không có gì xảy ra”. Cũng không được diễn đạt khoảng trống như bằng chứng chắc chắn về thất lạc dữ liệu. Cả hai cách đều vượt quá bộ dữ kiện.

### 5.3. Thứ tự tài liệu khác thời điểm của sự kiện

Trong ví dụ, `B:b2` được gắn mốc sau `B:b1`. Chỉ vậy chưa đủ định vị một thay đổi cụ thể vào giữa hai mốc. Nhãn `B-23/v1` có thể đã được ghi ở một tài liệu không nằm trong đề bài; đề bài cũng không xác nhận giả thuyết đó. Cách diễn đạt đúng là: **“Lần đầu quan sát thấy trong các ảnh chụp được cung cấp là `B:b2`.”**

Khi người đọc đòi một nguyên nhân, câu trả lời hữu ích là nêu rõ điều tài liệu chưa hỗ trợ, không chọn một giả thuyết để làm bản phân tích có vẻ trọn vẹn.

## 6. Đối chiếu hai tập nhãn mà không tự tạo quan hệ

### 6.1. Cặp ảnh chụp phải được ghi ngay trong kết luận

Chọn cặp **`A:a1` và `B:b2`** cho phần phân tích này. Đây là lựa chọn của bài tập, không phải tuyên bố hai ảnh chụp đồng thời hoặc phản ánh hiện tại.

Tiêu chí duy nhất được dùng để gọi là “có liên hệ tường minh trong tài liệu” là: một dòng của B nêu đích danh phiên bản nhãn A. Mã gợi ý giống nhau chỉ hỗ trợ nêu câu hỏi, không đủ đạt tiêu chí này.

| Nhãn A được xem xét | Dữ kiện trong `B:b2` | Kết luận trong phạm vi cặp ảnh chụp |
|---|---|---|
| `A-11/v1` | `B-21/v2` nêu tham chiếu tới `A-11/v1` | Có lời ghi liên hệ tường minh, tác giả `VB` |
| `A-12/v1` | `B-22/v1` nêu tham chiếu tới `A-12/v1` | Có lời ghi liên hệ tường minh, tác giả `VB` |
| `A-13/v1` | `B-23/v1` có cùng `K-03` nhưng không nêu đích danh nhãn A | Chưa xác định liên hệ |
| `A-14/v1` | `B-23/v1` có cùng `K-03` nhưng không nêu đích danh nhãn A | Chưa xác định liên hệ |

Không chọn `A-13` thay cho `A-14` vì số nhỏ hơn, vì thứ tự bảng hoặc vì muốn có một quan hệ một-một. Tất cả các cách đó đều thêm quy tắc không có trong đề bài.

### 6.2. Không suy từ chênh lệch số lượng sang một nhãn cụ thể

`A:a1` có bốn nhãn; `B:b2` có ba nhãn. Chênh lệch số lượng là một, nhưng đề bài không nêu quy tắc “mỗi nhãn A phải có đúng một nhãn B”. Vì vậy, không được viết “thiếu một nhãn B”, “mất một mục” hay “còn một mục chưa xong”.

Nhận định đúng là:

> Trong cặp `A:a1` và `B:b2`, số mã nhãn được trình bày lần lượt là 4 và 3. Hai nhãn A có lời ghi liên hệ tường minh từ B; hai nhãn A chưa xác định được liên hệ. Chưa có căn cứ biến chênh lệch số lượng thành kết luận về một nghĩa vụ tài liệu bị thiếu.

### 6.3. Một tỷ lệ mô tả được phép dùng trong bài

Nếu cần tóm tắt riêng mức đầy đủ của **lời ghi liên hệ**, có thể định nghĩa:

```text
Tỷ lệ nhãn A có lời ghi liên hệ tường minh trong cặp ảnh chụp đã chọn
= 2 nhãn A có tham chiếu được nêu đích danh / 4 nhãn A được xem xét
= 50%
```

Đây là tỷ lệ mô tả tài liệu theo định nghĩa riêng của bài. Nó không phải tỷ lệ hoàn thành nghiệp vụ, mức đúng của dữ liệu, độ sẵn sàng của hệ thống hoặc tỷ lệ ảnh hưởng. Phần “chưa xác định” cũng không được tự đổi thành phần “sai”.

## 7. Theo dõi phiên bản tài liệu và nguồn của quan hệ

`B-21/v2` có ghi tiền nhiệm là `B-21/v1`. Có thể minh họa lời ghi đó như sau:

```mermaid
flowchart LR
    B1["Ảnh chụp B:b1"]
    B2["Ảnh chụp B:b2"]
    VB["Vai trò tác giả hư cấu VB"]
    V1["B-21/v1: có trong B:b1"]
    V2["B-21/v2: có trong B:b2"]
    B1 -. "trình bày dòng" .-> V1
    B2 -. "trình bày dòng" .-> V2
    VB -. "đứng tên lời ghi tại" .-> B2
    V1 -. "B:b2 ghi là tiền nhiệm của" .-> V2
```

Đường nối là **quan hệ phiên bản được `B:b2` khẳng định**, không phải lịch sử đầy đủ đã được xác nhận độc lập.

W3C PROV-DM cung cấp các khái niệm về xuất xứ, quan hệ dẫn xuất và chủ thể chịu trách nhiệm cho dữ liệu. Bài vận dụng ý tưởng truy nguyên ở mức khái niệm để người đọc phân biệt lời ghi gốc và nhận định phát sinh; các mã, bảng và quy tắc đếm trong bài đều do tình huống giả lập quy định. [W3C PROV-DM](https://www.w3.org/TR/prov-dm/)

### 7.1. Ba loại đơn vị đếm không được trộn lẫn

| Phạm vi đếm | Kết quả | Lý do |
|---|---|---|
| Mã nhãn khác nhau thuộc A trong dữ kiện | 4 | `A-11`, `A-12`, `A-13`, `A-14` |
| Mã nhãn khác nhau thuộc B trong dữ kiện | 3 | `B-21`, `B-22`, `B-23` |
| Cặp mã nhãn và phiên bản khác nhau thuộc B trong dữ kiện | 4 | `B-21/v1`, `B-21/v2`, `B-22/v1`, `B-23/v1` |
| Lượt dòng được trình bày trong hai ảnh chụp B | 5 | Hai dòng ở `B:b1`, ba dòng ở `B:b2` |

`B-22/v1` xuất hiện ở cả hai ảnh chụp B. Vì vậy, có năm lượt dòng nhưng chỉ bốn cặp mã nhãn và phiên bản khác nhau. Không cộng các lượt dòng rồi báo thành số nhãn độc lập.

### 7.2. Một chú giải mới không được làm mất căn cứ cũ

Giả sử người học viết chú giải phân tích `N1` cho cặp `A:a1` và `B:b1`, rồi viết `N2` cho cặp `A:a1` và `B:b2`. `N1` và `N2` là hai phiên bản lời bình trên tài liệu học tập, không phải dữ liệu nghiệp vụ mới.

Mỗi chú giải cần giữ tên cặp ảnh chụp mà nó dựa vào. Không thay toàn bộ nhận định của `N1` bằng nhận định của `N2` rồi để người đọc tưởng chúng cùng xuất phát từ một bộ dữ kiện.

Một thay đổi kết luận nên nói rõ:

- Nhận định nào vẫn giữ nguyên.
- Nhận định nào có thêm căn cứ hoặc đổi mức chắc chắn.
- Ảnh chụp và dòng nào tạo ra khác biệt.
- Những câu hỏi nào vẫn chưa có câu trả lời.

Trong ví dụ, `N2` thấy thêm `B-23/v1`, nhưng liên hệ cụ thể tới `A-13/v1` hay `A-14/v1` vẫn chưa được xác định. Sự có mặt của một dòng mới không tự giải quyết mọi câu hỏi cũ.

## 8. Sản phẩm mẫu: Một chú giải phân tích hoàn chỉnh cho tình huống

Đầu vào của ví dụ là đúng ba ảnh chụp ở mục 3: `A:a1` có 4 nhãn, `B:b1` có 2 nhãn và `B:b2` có 3 nhãn. Vai trò hư cấu `VP` được đọc cả ba; yêu cầu đầu ra là chú giải `N2` ghi cặp đối chiếu, số đếm, lời ghi có xuất xứ và câu hỏi còn mở. Mạch lập luận đi từ xác định ảnh chụp, phân loại nhận định, đối chiếu tham chiếu đến giới hạn kết luận, không thêm dữ kiện.

Phần dưới là một chú giải học tập để đọc, không phải quy định vận hành hoặc chỉ dẫn thay đổi một hệ thống:

```text
CHÚ GIẢI TÀI LIỆU N2

Phạm vi:
Hai tập nhãn giấy hành chính giả lập A và B.
Cặp đối chiếu chính: A:a1 tại T0 và B:b2 tại T1.
Tài liệu phiên bản bổ trợ: B:b1 tại T0.

Điều được quan sát:
- A:a1 trình bày 4 mã nhãn khác nhau.
- B:b2 trình bày 3 mã nhãn khác nhau.
- Trong hai ảnh chụp B có 4 cặp mã nhãn/phiên bản khác nhau.
- B:b2 có lời ghi B-21/v2 lấy B-21/v1 làm tiền nhiệm.

Lời ghi quan hệ có xuất xứ:
- B-21/v2 tham chiếu A-11/v1, theo dòng tương ứng của B:b2, vai trò VB.
- B-22/v1 tham chiếu A-12/v1, theo dòng tương ứng của B:b2, vai trò VB.

Điều chưa xác định:
- B-23/v1 có liên hệ cụ thể với nhãn A nào.
- A có nội dung gì tại T1.
- Có những thay đổi tài liệu nào trong khoảng T0 đến T1.
- Tiêu đề sự cố có giải thích đúng nguyên nhân hay không.

Giới hạn kết luận:
- K-03 giống nhau không đủ chứng minh một liên hệ cụ thể.
- Chênh lệch 4 và 3 không chứng minh một nhãn bị thiếu.
- Thay đổi chữ của B-21 chỉ chứng minh khác biệt tài liệu được quan sát.
- Chưa có căn cứ kết luận bất kỳ diễn biến nào của miền hộp kín.

Tác giả chú giải:
Vai trò hư cấu VP, chỉ chịu trách nhiệm về cách diễn giải bộ dữ kiện này.
```

Chú giải đủ tốt khi một người khác có thể chỉ đúng căn cứ cho từng câu mà không phải tin vào trí nhớ hoặc uy tín của người viết. Nếu câu nào không trỏ được tới dữ kiện, câu đó cần được bỏ hoặc ghi rõ là giả thuyết chưa xác nhận.

### 8.1. Vì sao chọn cách trình bày này?

| Điểm thiết kế lời bình | Lý do | Dấu hiệu kiểm chứng ngay trên sản phẩm |
|---|---|---|
| Ghi cặp `A:a1`–`B:b2` và tài liệu bổ trợ riêng | Ngăn người đọc tưởng A và B được ghi ở cùng một mốc hoặc đang phản ánh hiện tại | Phần phạm vi có đủ ba tên ảnh chụp, không tự thêm `A:a2` |
| Tách số mã nhãn, cặp mã/phiên bản và lời ghi quan hệ | Các đơn vị trả lời những câu hỏi khác nhau; một dòng lặp không tạo một mã mới | Số 4 nhãn A, 3 nhãn B ở cặp chính và 4 cặp mã/phiên bản B trong hai ảnh chụp không bị cộng lẫn |
| Đặt tác giả `VB` cạnh mỗi tham chiếu | Người đọc biết ai đứng tên quan hệ, thay vì coi lời ghi B là xác nhận từ A | Hai dòng tham chiếu đều có ảnh chụp nguồn và vai trò tác giả |
| Dành phần riêng cho điều chưa xác định | Một chú giải vẫn có thể đầy đủ về căn cứ dù quan hệ chưa rõ | `B-23/v1` không bị gán cho `A-13/v1` hoặc `A-14/v1` |

### 8.2. Điều kiện chấp nhận chú giải và nhánh biên

Các điều kiện dưới đây chỉ kiểm tra **chất lượng diễn đạt trên thẻ học tập**, không phải quy tắc cho một hệ thống thực tế.

| Mã | Cho trước | Khi đọc chú giải | Điều phải thấy |
|---|---|---|---|
| AC-01 | Cặp chính là `A:a1`–`B:b2` | Có nhận định về quan hệ | Chỉ hai nhãn A được ghi là có lời tham chiếu tường minh từ B, kèm nguồn `B:b2` và tác giả `VB` |
| AC-02 | `A-13/v1` và `A-14/v1` cùng có `K-03` | Xét `B-23/v1` không có tham chiếu cụ thể | Giữ cả hai liên hệ ở mức chưa xác định; không chọn theo thứ tự hay số mã |
| AC-03 | Chỉ có mốc tưởng tượng `T0` và `T1` | Có câu về khoảng giữa hai mốc | Chỉ nói chưa có lời ghi nhận được cung cấp; không điền nguyên nhân hoặc diễn biến vào khoảng trống |
| AC-04 | `B-22/v1` có mặt trong cả hai ảnh chụp B | Có số đếm cho toàn bộ dữ kiện B | Phân biệt 3 mã nhãn, 4 cặp mã/phiên bản và 5 lượt dòng; giải thích dòng lặp |
| AC-05 | Tài liệu bổ trợ `B:b1` và ảnh chụp `B:b2` | Có câu về tiền nhiệm `B-21/v1` | Nêu đây là lời ghi của `B:b2`, không gọi là lịch sử đầy đủ đã được xác nhận |

**Nhánh biên trong ví dụ:** Người đọc đề nghị chọn `A-13/v1` cho `B-23/v1` vì mã đứng trước `A-14/v1`. Chú giải không nhận đề nghị đó làm dữ kiện; đầu ra vẫn ghi “chưa xác định liên hệ cụ thể” và giữ nguyên hai dòng A. Như vậy, bản chú giải kết thúc với một câu hỏi mở có căn cứ thay vì một quan hệ do người đọc tự tạo.

## 9. Quyền xem và trách nhiệm đối với lời ghi

Quyền trong bài chỉ là quyền đọc, viết chú giải và xác nhận cách diễn đạt trên bộ tài liệu giả lập. Không có thiết lập quyền truy cập kỹ thuật.

| Vai trò hư cấu | Phạm vi tài liệu có thể xem trong bài | Trách nhiệm đối với lời ghi | Không được làm trong kết luận |
|---|---|---|---|
| `VA` | `A:a1` | Đứng tên nội dung A đã được cung cấp | Đại diện cho nội dung B hoặc A ở mốc chưa có tài liệu |
| `VB` | `B:b1`, `B:b2` và các tham chiếu được ghi trong B | Đứng tên lời ghi B | Biến tham chiếu từ B thành xác nhận độc lập của A |
| `VP` | Ba ảnh chụp trong đề bài | Viết chú giải có giới hạn, nêu căn cứ | Sửa lời ghi của VA hoặc VB rồi xem là bản gốc |
| `VD` | Chú giải và đúng các ảnh chụp được phép xem của đề bài | Rà soát việc kết luận có vượt căn cứ hay không | Xác nhận thay cho miền hộp kín |

Vai trò `VP` thấy được các ảnh chụp không có nghĩa là `VP` trở thành tác giả của chúng. Tương tự, `VD` đồng ý với cách trình bày không có nghĩa là mọi lời khẳng định trong tài liệu nguồn đã được chứng minh.

Bộ dữ kiện không có số tiền, thỏa thuận thanh toán hoặc quyền lợi bảo hiểm. Do đó, không có căn cứ xác định khoản thu, khoản hoàn hoặc phần viện phí từng bên chịu. Trách nhiệm đứng tên một lời ghi hành chính không tự chuyển thành trách nhiệm tài chính.

## 10. Lỗi thường gặp và cách sửa

| Câu hoặc cách đọc sai | Nguyên nhân / vấn đề | Hệ quả đối với chú giải | Cách diễn đạt bám sát dữ kiện |
|---|---|---|---|
| “Tiêu đề đã nói rõ nguyên nhân” | Dùng nhãn đề bài thay bằng chứng | Biến một nguyên nhân chưa được chứng minh thành kết luận | “Nguyên nhân chưa được xác định từ ba ảnh chụp” |
| “Hai mục có `K-03` nên là một” | Tự coi mã gợi ý là định danh duy nhất | Làm mất sự phân biệt giữa hai nhãn A riêng biệt | “Hai mục có cùng mã gợi ý, quan hệ cụ thể chưa được cung cấp” |
| “A có 4, B có 3, vậy thiếu 1” | Giả định một quan hệ một-một chưa có | Gán một nghĩa vụ tài liệu không được đề bài quy định | “Số mã nhãn khác nhau là 4 và 3; chưa có quy tắc bắt buộc số lượng bằng nhau” |
| “Không có ghi nhận nghĩa là không có sự kiện” | Biến thiếu bằng chứng thành bằng chứng phủ định | Che khuất sự chưa đầy đủ của tập ảnh chụp | “Không có lời ghi nhận được cung cấp cho khoảng này” |
| “`B-23` được tạo đúng tại `T1`” | Nhầm mốc của ảnh chụp với mốc của sự kiện | Gán thời điểm cho điều chưa biết trong toàn bộ lịch sử | “`B-23/v1` lần đầu được thấy trong các ảnh chụp được cung cấp ở `B:b2`” |
| “Có 5 phiên bản B vì tổng số dòng là 5” | Đếm lặp `B-22/v1` | Làm phình số cặp mã/phiên bản độc lập từ 4 thành 5 | “Có 5 lượt dòng, 4 cặp mã nhãn/phiên bản khác nhau” |
| “Đã đọc bản sau nên không cần giữ căn cứ bản trước” | Làm mất khả năng giải thích thay đổi nhận định | Người đọc không biết nhận định khác nhau do ảnh chụp nào | “Mỗi chú giải gắn với cặp ảnh chụp và phiên bản cụ thể” |
| “Tài liệu có tác giả nên chắc chắn đúng” | Nhầm truy nguyên được với đã được xác nhận độc lập | Diễn đạt mức chắc chắn cao hơn căn cứ cho phép | “Đây là lời ghi có xuất xứ của vai trò được nêu trong tài liệu” |
| “Không còn câu hỏi trên chú giải nghĩa là miền hộp kín đã ổn” | Mở rộng kết luận ra ngoài phạm vi | Khiến người đọc tưởng chú giải xác nhận điều ngoài hai tập nhãn | “Việc diễn đạt đã được rà soát; không có kết luận về miền hộp kín” |

Một lỗi diễn đạt nhỏ có thể làm người đọc tưởng một giả thuyết đã trở thành sự thật. Vì vậy, các cụm “theo ảnh chụp nào”, “ai đứng tên lời ghi” và “chưa chứng minh điều gì” cần xuất hiện ngay cạnh nhận định liên quan, không chỉ nằm ở một lời miễn trừ đầu bài.

## 11. Bài thực hành

Bốn bài thực hành dưới đây là các biến thể độc lập, tăng dần từ phát biểu quan sát, đếm phiên bản đến đọc biên thời gian và viết chú giải tổng hợp. Không cộng dữ kiện của chúng với nhau hoặc với tình huống chính. Mỗi bài vẫn chỉ có hai tập nhãn hành chính A và B; không có thông tin về miền hộp kín.

### Bài tập 1: Cùng mã gợi ý nhưng thiếu tham chiếu

Ảnh chụp `A:c1` tại `U0` có `A-51/v1` và `A-52/v1`, cả hai đều có mã gợi ý `Z-07`. Ảnh chụp `B:d1` tại `U1` có `B-61/v1`, cùng mã gợi ý, không có tham chiếu tới một nhãn A cụ thể. `U0` đứng trước `U1`; không có lời ghi nhận giữa hai mốc. Các chuỗi `U0`, `U1` không mang nghĩa thời gian thực tế.

Yêu cầu:

1. Viết hai câu chỉ nêu điều quan sát được.
2. Viết một câu kết luận về liên hệ giữa các nhãn, có giới hạn phù hợp.
3. Nêu vì sao không thể kết luận một nhãn A “thiếu” nhãn B.
4. Chỉ ra một giả định mà người đọc dễ tự thêm vào.

Không chọn nhãn A theo thứ tự bảng hoặc theo độ lớn của số trong mã.

### Bài tập 2: Một nhãn được nhắc lại ở nhiều ảnh chụp

Ảnh chụp `A:e1` có `A-71/v1`. Ảnh chụp `B:f1` có `B-81/v1`, ghi tham chiếu `A-71/v1`. Ảnh chụp `B:f2` có `B-81/v2`, ghi tiền nhiệm `B-81/v1` và vẫn tham chiếu `A-71/v1`. Hai ảnh chụp B đều ghi cùng vai trò tác giả `VX`. Không có dữ kiện nào khác.

Yêu cầu:

1. Đếm riêng mã nhãn B, cặp mã nhãn/phiên bản B và lượt dòng B.
2. Phân biệt điều người đọc quan sát được với lời ghi về quan hệ tiền nhiệm.
3. Viết chú giải ngắn không suy ra bất kỳ thay đổi nào ngoài tài liệu.
4. Nêu những thông tin chưa có nếu ai đó yêu cầu một lịch sử đầy đủ.

### Bài tập 3: Ảnh chụp mới không xác định thời điểm của sự kiện

Đầu vào độc lập: `A:g1` tại `W0` có một nhãn `A-91/v1`. `B:h1` tại `W0` có `B-92/v1` tham chiếu đích danh `A-91/v1`. `B:h2` tại `W1` vẫn có dòng đó và có thêm `B-93/v1` không có tham chiếu. Vai trò `VY` đứng tên hai ảnh chụp B. `W0` đứng trước `W1` trong thứ tự tưởng tượng; không có lời ghi nhận được cung cấp cho khoảng giữa. Không có ảnh chụp A nào khác.

Yêu cầu:

1. Đếm riêng số mã nhãn B, cặp mã/phiên bản B và lượt dòng B trong cả hai ảnh chụp.
2. Viết lại câu “`B-93` được tạo ở `W1`” thành một câu chỉ nói điều quan sát được.
3. Nêu hai điều chưa xác định: một về A và một về khoảng trống.
4. Viết kết luận về tham chiếu từ `B-92/v1`, có nguồn và vai trò tác giả; giải thích vì sao sự xuất hiện của `B-93/v1` không đổi được kết luận ấy.

### Bài tập 4: Chú giải tổng hợp và giới hạn người rà soát

Đầu vào độc lập: `A:j1` tại `T0` có `A-101/v1` và `A-102/v1` cùng mã gợi ý `J-01`, tác giả `VA2`. `B:k1` tại `T0` có `B-111/v1` tham chiếu `A-101/v1`. `B:k2` tại `T1` có `B-111/v2` ghi tiền nhiệm `B-111/v1`, vẫn tham chiếu `A-101/v1`; đồng thời có `B-112/v1` mang `J-01` nhưng không có tham chiếu cụ thể. Vai trò `VK` đứng tên các dòng B. `T0`–`T1` chỉ là khoảng thứ tự tưởng tượng, không có lời ghi nhận ở giữa.

Trong đề bài, `VP2` được đọc cả ba ảnh chụp và viết chú giải; `VD2` chỉ được đọc `A:j1` cùng chú giải, không được đọc hai ảnh chụp B. Đây là quyền đọc tài liệu học tập, không phải một cấu hình kỹ thuật.

Yêu cầu đầu ra:

1. Viết chú giải gồm 5 phần: cặp đối chiếu chính và tài liệu bổ trợ; số đếm B ở toàn bộ dữ kiện; lời ghi quan hệ có xuất xứ; điều chưa xác định; giới hạn của kết luận. Cặp chính phải là `A:j1`–`B:k2`.
2. Nêu một nhận định mà `VD2` có thể đối chiếu trực tiếp, một nhận định chỉ có thể dẫn là “theo chú giải của `VP2`”, và lý do phân biệt.
3. Đặt hai điều kiện chấp nhận cho chú giải: một điều kiện về mã gợi ý trùng, một điều kiện về tiền nhiệm có xuất xứ. Không thêm yêu cầu đối với miền hộp kín.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài tập 1**

1. `A:c1` trình bày hai nhãn `A-51/v1` và `A-52/v1` cùng mã gợi ý `Z-07`. `B:d1` trình bày `B-61/v1` với cùng mã gợi ý nhưng không nêu nhãn A đích danh. Cả hai câu đều trỏ tới dữ kiện có thể đọc trực tiếp.
2. Trong cặp `A:c1`–`B:d1`, liên hệ cụ thể từ `B-61/v1` tới mỗi nhãn A đều chưa xác định, vì thiếu tham chiếu đích danh.
3. Không có quy tắc mỗi nhãn A phải có một nhãn B, nên số lượng 2 và 1 không chứng minh một nhãn B bị thiếu.
4. Một giả định dễ tự thêm là “mã gợi ý là khóa duy nhất”. Đề bài cho thấy mã ấy xuất hiện ở hai nhãn A và không cấp cho nó ý nghĩa định danh duy nhất.

**Bài tập 2**

1. B có **1 mã nhãn**, **2 cặp mã/phiên bản**, **2 lượt dòng**: cùng mã `B-81` nhưng có `v1` và `v2`. Mỗi ảnh chụp B đóng góp một dòng, không phải hai mã nhãn.
2. Quan sát được rằng `B:f1` có dòng `B-81/v1` và `B:f2` có dòng `B-81/v2`. Quan hệ tiền nhiệm là lời ghi trong `B:f2` do `VX` đứng tên, chưa phải xác nhận độc lập về toàn bộ lịch sử.
3. Chú giải có thể viết: “Đối chiếu `A:e1` với `B:f2`, tham chiếu từ `B-81/v2` tới `A-71/v1` được `VX` ghi trong `B:f2`. Ảnh chụp bổ trợ `B:f1` cho thấy phiên bản `B-81/v1`; `B:f2` ghi phiên bản này là tiền nhiệm. Các nhận định chỉ mô tả tài liệu được cung cấp.” Câu cuối ngăn suy ra diễn biến bên ngoài.
4. Chưa có căn cứ về mọi ảnh chụp khác, mọi phiên bản khác hoặc thứ tự đầy đủ của lịch sử. Không được gọi hai dòng đã thấy là toàn bộ lịch sử vì đề bài không xác nhận tính đầy đủ đó.

**Bài tập 3**

1. Có **2 mã nhãn B**, **2 cặp mã/phiên bản B**, **3 lượt dòng B**. `B-92/v1` được nhắc lại ở hai ảnh chụp, còn `B-93/v1` có một lượt dòng.
2. Câu đúng: “Trong các ảnh chụp được cung cấp, lần đầu quan sát thấy `B-93/v1` là ở `B:h2` tại `W1`.” Mốc tài liệu không tự xác định lúc nhãn được ghi lần đầu trong toàn bộ lịch sử.
3. Chưa biết A có nội dung gì ở `W1`; chưa biết có những lời ghi hay thay đổi tài liệu nào trong khoảng `W0`–`W1`. Việc không có ảnh chụp không trả lời được hai câu hỏi này.
4. “`B-92/v1` có lời tham chiếu đích danh `A-91/v1` trong `B:h1` và `B:h2`, do `VY` đứng tên.” Dòng `B-93/v1` không phủ định hoặc bổ sung đích tham chiếu cho dòng `B-92/v1`, nên không có căn cứ thay kết luận ấy.

**Bài tập 4**

1. Một chú giải đạt yêu cầu:
   - **Phạm vi:** cặp chính `A:j1`–`B:k2`; bổ trợ `B:k1`. Các mốc chỉ có nghĩa thứ tự tưởng tượng.
   - **Số đếm B:** 2 mã nhãn, 3 cặp mã/phiên bản và 3 lượt dòng trong hai ảnh chụp, vì `B-111/v1`, `B-111/v2`, `B-112/v1` là ba cặp khác nhau.
   - **Xuất xứ:** `B:k2` do `VK` đứng tên ghi `B-111/v2` tham chiếu `A-101/v1` và ghi tiền nhiệm `B-111/v1`. `B:k1` chứa dòng tiền nhiệm được nêu.
   - **Chưa xác định:** `B-112/v1` liên hệ với nhãn A nào; A có gì ở `T1`; khoảng trống chứa những lời ghi nào khác.
   - **Giới hạn:** không chọn một nhãn A cho `B-112/v1` dựa vào `J-01`; không xác nhận lịch sử đầy đủ hay điều ngoài hai tập nhãn. Lời bình có căn cứ không làm mọi lời ghi nguồn thành sự thật tuyệt đối.
2. `VD2` có thể đối chiếu trực tiếp câu “hai nhãn trong `A:j1` cùng mang `J-01`” vì được xem ảnh chụp A đó. Với câu về tiền nhiệm trong B, `VD2` chỉ có thể nói “theo chú giải của `VP2`”; người rà soát không được xem B nên chưa tự đối chiếu nguồn B. Quyền đọc chú giải không đồng nghĩa quyền đọc nguồn gốc của mọi câu trong đó.
3. Điều kiện thứ nhất: khi hai nhãn A cùng mang `J-01` mà `B-112/v1` không có tham chiếu, chú giải giữ liên hệ ở mức chưa xác định. Điều kiện thứ hai: khi nói về tiền nhiệm, chú giải ghi đủ `B:k2`, `VK`, `B-111/v2` và `B-111/v1`, đồng thời không gọi đó là xác nhận độc lập. Hai điều kiện giữ đúng giới hạn của căn cứ đã cho.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng mã gợi ý không đủ để gộp hai nhãn giấy?
2. Một lời ghi có tác giả và ảnh chụp nguồn đã chắc chắn đúng hay chưa? Vì sao?
3. “Lần đầu quan sát thấy trong bộ tài liệu” khác “được tạo lần đầu” ở điểm nào?
4. Khi so sánh `A:a1` với `B:b2`, vì sao phải ghi cả tên ảnh chụp dù mã nhãn không đổi?
5. Vì sao `N1` và `N2` là hai chú giải chứ không phải tập nhãn thứ ba? Cần giữ gì để giải thích thay đổi nhận định?
6. Khi người rà soát đồng ý cách diễn đạt, điều đó xác nhận điều gì và chưa xác nhận điều gì?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Mã gợi ý không được đề bài định nghĩa là duy nhất hoặc là bằng chứng cùng đối tượng. Hai nhãn có mã riêng vẫn phải được giữ riêng; chỉ tham chiếu đích danh mới đạt tiêu chí liên hệ của bài.
2. Chưa. Xuất xứ giúp truy nguyên ai ghi điều gì ở đâu, nhưng lời ghi ấy vẫn có thể chưa được xác minh độc lập; phải ghi đúng mức chắc chắn.
3. Câu đầu giới hạn trong các ảnh chụp được cung cấp; câu sau khẳng định về toàn bộ lịch sử. Lịch sử không đầy đủ nên không thể chuyển từ câu đầu sang câu sau.
4. Tên ảnh chụp cố định phạm vi của kết luận. Nếu bỏ tên, người đọc dễ tưởng dữ kiện đồng thời hoặc còn đúng ở mốc khác mà đề bài chưa cung cấp.
5. Chú giải là lời bình về A và B, không bổ sung nhãn hành chính nguồn. Phải giữ tên cặp ảnh chụp, phiên bản chú giải và căn cứ cho từng thay đổi để biết nhận định khác nhau do tài liệu nào.
6. Chỉ xác nhận mức diễn đạt được rà soát trong phạm vi tài liệu mà vai trò ấy được xem. Không xác nhận độc lập mọi lời ghi nguồn, cũng không kết luận về miền hộp kín.

</details>

## Checklist trước khi xuất bản

- [ ] Giữ nguyên nghĩa giới hạn: hai tập nhãn giấy A và B, cùng khoảng trống tưởng tượng; không diễn giải tiêu đề thành bằng chứng.
- [ ] Mỗi nhận định quan hệ ghi rõ tên ảnh chụp, nhãn, phiên bản và vai trò đứng tên lời ghi.
- [ ] Cặp đối chiếu chính được nêu là `A:a1`–`B:b2`, tài liệu bổ trợ là `B:b1`; không tự thêm ảnh chụp A.
- [ ] Hai tham chiếu tường minh được phân biệt với hai liên hệ A chưa xác định; không gán `B-23/v1` theo `K-03`.
- [ ] Số đếm B trên toàn bộ dữ kiện ghi đúng 3 mã nhãn, 4 cặp mã/phiên bản, 5 lượt dòng.
- [ ] Tỷ lệ 50% có tử số, mẫu số và phạm vi đúng; không dùng làm chỉ dấu cho điều ngoài tài liệu.
- [ ] Không biến `T0`–`T1` thành thời lượng thực, thời điểm sự kiện hoặc lời giải thích nhân quả.
- [ ] Quan hệ tiền nhiệm của `B-21` được ghi là lời khẳng định từ `B:b2`, không gọi là lịch sử đầy đủ.
- [ ] Phạm vi quyền đọc và tác giả chú giải không bị đánh đồng với tác giả lời ghi nguồn.
- [ ] Mỗi biến thể bài thực hành được giải riêng, không cộng nhãn hoặc ảnh chụp sang tình huống khác.
- [ ] Bốn bài thực hành và sáu câu hỏi có đáp án ẩn khớp số, kèm giải thích và giữ nguyên câu hỏi còn mở.
- [ ] Nguồn tham khảo chỉ được dùng cho khái niệm xuất xứ và phiên bản tài liệu, không viện dẫn để xác nhận tình huống hư cấu.

## 12. Điểm kết thúc của bản phân tích

Một hồ sơ tài liệu có thể được trình bày rõ ràng dù vẫn có câu hỏi mở. Với tình huống chính, kết luận phù hợp dừng ở bốn điểm:

- Hai tập dữ liệu có các nhãn và phiên bản đúng như các ảnh chụp đã nêu tên.
- Có hai lời ghi liên hệ tường minh từ B tới A; các liên hệ liên quan `K-03` chưa xác định.
- Có một quan hệ tiền nhiệm được `B:b2` ghi nhận cho `B-21`, nhưng chưa có lịch sử tài liệu đầy đủ.
- Khoảng trống tưởng tượng vẫn là khoảng chưa có lời ghi nhận được cung cấp; không có kết luận về nguyên nhân hay miền hộp kín.

Giá trị của công việc là giúp người đọc biết chính xác **mình đang dựa vào tài liệu nào và còn chưa biết điều gì**. Không cần làm câu chuyện trông hoàn chỉnh bằng cách thêm diễn biến không có trong dữ kiện.

## Tài liệu tham khảo

- [W3C PROV-Overview](https://www.w3.org/TR/prov-overview/): tổng quan về provenance và vai trò của thông tin xuất xứ đối với việc đánh giá dữ liệu.
- [W3C PROV-DM](https://www.w3.org/TR/prov-dm/): mô hình khái niệm về xuất xứ, quan hệ dẫn xuất và chủ thể chịu trách nhiệm. Chỉ dùng làm điểm tựa khái niệm, không phải tuyên bố bộ nhãn giả lập tuân thủ đầy đủ chuẩn.

- [W3C PROV Model Primer](https://www.w3.org/TR/prov-primer/): phần 2.1, 2.4 và 2.6 giúp phân biệt một tài liệu, phiên bản tài liệu và vai trò đứng tên; chỉ tra cứu ở mức khái niệm, không áp dụng ký pháp hoặc triển khai kỹ thuật.

Ba nguồn được dùng cho khái niệm truy nguyên tài liệu. Toàn bộ mã, mốc thứ tự, vai trò, ảnh chụp và quy tắc diễn giải tình huống trong bài là hư cấu; các nguồn không xác nhận tình huống này.
