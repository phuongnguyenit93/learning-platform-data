# Dùng phản hồi coverage để hướng việc tìm đầu vào mới

Fuzzing tạo ra nhiều đầu vào để khám phá cách chương trình xử lý dữ liệu. Nếu chỉ sinh dữ liệu ngẫu nhiên thuần túy, phần lớn đầu vào có thể bị từ chối rất sớm và không đi tới các nhánh xử lý sâu. Coverage-guided fuzzing giải quyết vấn đề này bằng cách quan sát mã nào được thực thi sau mỗi lần chạy, rồi dùng phản hồi đó để chọn và biến đổi đầu vào có khả năng khám phá hành vi mới.

Ý tưởng cốt lõi là một đầu vào được giữ lại khi nó giúp mở rộng phạm vi thực thi hoặc tạo ra một phát hiện đáng chú ý. Các đầu vào đó trở thành hạt giống cho những lần biến đổi tiếp theo. Qua nhiều vòng, bộ fuzzing có thể tiến sâu hơn vào parser, bộ giải mã, bộ xác thực, xử lý giao thức và các nhánh logic phức tạp.

Coverage là tín hiệu hướng dẫn việc tìm kiếm, không phải bằng chứng rằng chương trình đúng. Một đầu vào có thể mở thêm nhánh nhưng không phát hiện lỗi; một lỗi nghiêm trọng cũng có thể xảy ra trên nhánh đã được bao phủ từ trước. Vì vậy, cần kết hợp phản hồi coverage với oracle, kiểm tra lỗi runtime, quản lý corpus, khả năng tái hiện và phân tích rủi ro.

Bài học này giải thích cách đọc phản hồi coverage, cách lựa chọn đầu vào mới, cách xây dựng và giảm gọn corpus, cách xử lý lỗi tìm được và cách duy trì một vòng fuzzing có thể đo lường, tái hiện và truy vết.

## 1. Coverage-guided fuzzing là gì?

Coverage-guided fuzzing là cách fuzzing sử dụng thông tin về đường thực thi của chương trình để điều khiển quá trình sinh đầu vào. Công cụ thường chạy chương trình với một đầu vào, thu thập dấu vết coverage, so sánh với những gì đã thấy và quyết định có giữ đầu vào đó trong corpus hay không.

Một vòng cơ bản gồm:

1. Chọn một đầu vào từ corpus hiện có.
2. Biến đổi đầu vào để tạo candidate mới.
3. Chạy candidate qua target trong môi trường có kiểm soát.
4. Thu thập coverage và kết quả thực thi.
5. Kiểm tra candidate có tạo ra coverage mới hoặc phát hiện đáng chú ý không.
6. Giữ candidate phù hợp làm hạt giống cho vòng sau.
7. Ghi nhận crash, timeout hoặc vi phạm oracle để điều tra.

Corpus là tập đầu vào được lưu để công cụ tiếp tục chọn và biến đổi. Corpus ban đầu thường được gọi là seed corpus. Candidate mới không nhất thiết phải được giữ lại; nó chỉ được thêm khi đóng góp thông tin có giá trị theo chính sách của công cụ hoặc chiến dịch.

### 1.1. Vì sao phản hồi coverage giúp tìm đầu vào tốt hơn?

Giả sử một bộ phân tích JSON có các nhánh:

- Kiểm tra đầu vào có rỗng không.
- Phân tích cú pháp.
- Kiểm tra kiểu dữ liệu của trường name.
- Kiểm tra trường age.
- Xử lý mảng courses.
- Xử lý trường optional.
- Kiểm tra giới hạn độ dài.
- Xử lý dữ liệu không hợp lệ.

Một chuỗi ngẫu nhiên thường bị từ chối ngay ở bước phân tích cú pháp. Nó không đi tới các nhánh kiểm tra trường hoặc xử lý mảng.

Nếu một seed hợp lệ đã đi qua parser và tới nhánh kiểm tra name, công cụ có thể biến đổi seed đó để thử:

- Bỏ trường name.
- Đổi name từ chuỗi sang số.
- Thêm trường age.
- Đổi age sang giá trị biên.
- Thay mảng courses bằng mảng rỗng.
- Thêm trường không được định nghĩa.

Nếu một biến đổi mở thêm nhánh mới, candidate đó có thể được giữ lại. Những vòng sau tiếp tục khám phá từ candidate này, giúp đi sâu dần vào xử lý dữ liệu.

### 1.2. Coverage-guided khác random fuzzing thế nào?

| Cách tiếp cận | Cách chọn đầu vào tiếp theo | Điểm mạnh | Giới hạn |
|---|---|---|---|
| Random fuzzing | Sinh ngẫu nhiên theo phân phối hoặc quy tắc đã chọn | Đơn giản, dễ tạo nhiều biến thể | Có thể lặp lại vùng đã khám phá và khó vượt qua cấu trúc đầu vào |
| Coverage-guided fuzzing | Ưu tiên đầu vào tạo coverage mới hoặc tín hiệu mới | Dùng phản hồi thực thi để hướng việc tìm kiếm | Cần instrumentation hoặc cơ chế thu thập coverage; có thể bị giới hạn bởi harness và corpus |
| Mutation-based fuzzing không có coverage | Biến đổi các seed theo chiến lược định trước | Giữ được cấu trúc đầu vào từ seed | Không biết biến đổi nào mở rộng phạm vi thực thi |
| Generation-based fuzzing | Sinh dữ liệu theo grammar hoặc schema | Có thể tạo đầu vào có cấu trúc và hợp lệ | Cần mô hình dữ liệu; có thể bỏ sót cấu trúc không được mô tả |

Các cách này có thể kết hợp. Ví dụ, một chiến dịch có thể dùng grammar để tạo JSON hợp lệ, mutation để làm sai lệch có chủ đích và coverage feedback để chọn candidate có giá trị.

## 2. Coverage được thu thập như thế nào?

Để dùng coverage làm phản hồi, target cần được chạy trong cấu hình có khả năng ghi nhận những phần mã đã thực thi. Công cụ có thể chèn instrumentation vào chương trình lúc biên dịch, dùng runtime instrumentation hoặc quan sát thực thi bằng cơ chế khác.

Các đơn vị coverage thường gặp:

| Tín hiệu | Ý nghĩa | Điều cần lưu ý |
|---|---|---|
| Line coverage | Dòng mã được thực thi | Một dòng có thể chứa nhiều hành vi hoặc điều kiện |
| Statement coverage | Câu lệnh được thực thi | Không chứng minh mọi nhánh đã chạy |
| Branch coverage | Kết quả của điểm rẽ nhánh | Thường hữu ích hơn line coverage để khám phá điều kiện |
| Edge coverage | Chuyển tiếp giữa các khối cơ bản được thực thi | Thường được dùng làm tín hiệu trong coverage-guided fuzzing |
| Path coverage | Chuỗi đường đi thực thi | Số đường đi có thể bùng nổ, đặc biệt khi có vòng lặp |
| Hit count | Số lần một điểm hoặc cạnh được thực thi | Công cụ có thể gom số lần thực thi thành các bucket thay vì lưu mọi giá trị |

Trong fuzzing, edge coverage hoặc một dạng feature coverage thường được dùng vì có thể biểu diễn gọn và giúp nhận diện đường thực thi mới. Công cụ có thể dùng bitmap hoặc cấu trúc dữ liệu tương tự để lưu những feature đã quan sát.

### 2.1. Edge coverage

Một chương trình có thể được biểu diễn thành các khối cơ bản (basic blocks) nối với nhau bằng cạnh. Khi chạy, chương trình đi qua một số cạnh nhất định.

Ví dụ:

~~~text
             [Bắt đầu]
                 |
             [Kiểm tra rỗng]
               /     \
           rỗng       có dữ liệu
             |            |
          [Từ chối]    [Parse JSON]
                           |
                     [Kiểm tra schema]
                       /         \
                   hợp lệ       không hợp lệ
                     |              |
                 [Xử lý]         [Từ chối]
~~~

Một đầu vào chỉ đi qua cạnh từ Bắt đầu đến Kiểm tra rỗng rồi bị từ chối. Một đầu vào hợp lệ có thể đi sâu qua Parse JSON, Kiểm tra schema và Xử lý.

Nếu candidate mới đi qua một cạnh chưa từng thấy, nó có thể được xem là có novelty về coverage. Công cụ có thể giữ candidate để tiếp tục biến đổi.

### 2.2. Hit-count buckets

Chỉ biết một cạnh đã chạy hay chưa đôi khi chưa đủ. Số lần một cạnh được thực thi có thể tiết lộ hành vi vòng lặp hoặc xử lý lặp. Một số công cụ gom số lần thực thi vào các nhóm (bucket), ví dụ: 1 lần, 2 lần, 3–4 lần, 5–8 lần và nhiều hơn.

Nếu một đầu vào mới làm thay đổi bucket của một feature, công cụ có thể coi đó là tín hiệu mới dù cạnh đã từng xuất hiện. Cách này giúp khám phá trường hợp dữ liệu làm chương trình đi qua vòng lặp nhiều hơn hoặc xử lý nhiều phần tử hơn.

Không nên diễn giải hit count như số lần thực hiện chính xác nếu công cụ chỉ lưu bucket. Hãy đọc tài liệu của công cụ để hiểu feature được mã hóa và so sánh thế nào.

### 2.3. Coverage có thể bị giới hạn bởi cách instrument

Phản hồi chỉ phản ánh mã nằm trong phạm vi được đo. Một số nguyên nhân khiến coverage không đại diện đầy đủ:

- Chỉ instrument harness mà không instrument thư viện mục tiêu.
- Một dependency được biên dịch ở chế độ không có coverage.
- Mã chạy trong process hoặc service khác không được thu thập.
- Một số nhánh bị tối ưu hóa hoặc loại khỏi bản build.
- Harness không gọi tới chức năng cần kiểm tra.
- Target chỉ nhận được một phần dữ liệu do wrapper xử lý trước.

Trước khi chạy chiến dịch dài, hãy xác minh coverage có thay đổi khi đưa vào các seed được thiết kế để đi qua những hành vi khác nhau. Nếu mọi seed đều tạo cùng một tín hiệu, có thể instrumentation hoặc harness chưa đúng.

## 3. Vòng phản hồi coverage

Một chiến dịch coverage-guided fuzzing có thể mô tả như sau:

~~~text
        Seed corpus
             |
             v
      Chọn seed phù hợp
             |
             v
      Biến đổi đầu vào
             |
             v
       Chạy target
             |
             v
    Thu coverage + kết quả
             |
        +----+-----+
        |          |
   Có novelty?   Có lỗi?
        |          |
       Có          Có
        |          |
   Giữ candidate  Lưu crash/
   vào corpus     vi phạm oracle
        |
        v
   Tiếp tục chọn
   và biến đổi
~~~

Quyết định giữ candidate có thể dựa trên:

- Cạnh hoặc feature coverage mới.
- Bucket hit count mới.
- Trạng thái mới trong một target có mô hình trạng thái.
- Crash hoặc lỗi runtime chưa biết.
- Vi phạm invariant hoặc metamorphic relation.
- Tín hiệu phụ do công cụ hỗ trợ, như so sánh dữ liệu hoặc taint.

Không phải mọi công cụ đều dùng tất cả tín hiệu này. Cần phân biệt feature được dùng để điều khiển corpus với kết quả được dùng để báo lỗi.

### 3.1. Pseudocode minh họa

~~~text
corpus = load_seed_inputs()
known_features = empty_set()

while budget_remaining:
    seed = choose_seed(corpus)
    candidate = mutate(seed)

    reset_target_if_needed()
    result = execute(candidate, timeout)

    features = collect_coverage(result)

    if features contain unseen_features:
        corpus.add(candidate)
        known_features.add(features)

    if result.crashed or result.timed_out:
        save_interesting_input(candidate, result)

    if oracle_violation(candidate, result):
        save_failure(candidate, result)
~~~

Đây là mô hình khái niệm. Công cụ thực tế có thể dùng cách chọn seed, tính novelty, quản lý corpus và lưu lỗi phức tạp hơn. Ví dụ, nó có thể chỉ lưu một tập feature mới tối thiểu hoặc giữ một số seed đại diện cho cùng một vùng coverage.

### 3.2. Vì sao phải giữ candidate có chọn lọc?

Nếu lưu mọi đầu vào, corpus tăng rất nhanh. Nhiều đầu vào có thể đi qua cùng một đường thực thi và không tạo thêm thông tin. Corpus quá lớn làm tăng chi phí chọn seed, lưu trữ, đồng bộ và thời gian tối thiểu hóa.

Giữ candidate khi có novelty giúp tập trung vào các đầu vào mở rộng phạm vi đã quan sát. Tuy vậy, một candidate không tạo coverage mới vẫn có thể đáng lưu nếu nó tái hiện một lỗi, kiểm tra một oracle bổ sung hoặc đại diện cho một trường hợp nghiệp vụ quan trọng.

## 4. Chuẩn bị target và harness

Target là thành phần cần kiểm tra. Harness là lớp gọi target, chuẩn bị đầu vào, thiết lập môi trường và thu kết quả. Chất lượng harness ảnh hưởng trực tiếp đến khả năng khám phá.

Một harness tốt cần:

- Gọi đúng API hoặc hàm mục tiêu.
- Đưa dữ liệu fuzz vào đúng vị trí.
- Kiểm soát trạng thái giữa các lần chạy.
- Tránh phụ thuộc vào dịch vụ bên ngoài không ổn định nếu không phải mục tiêu.
- Có timeout và giới hạn tài nguyên.
- Phân biệt lỗi đầu vào dự kiến với crash bất thường.
- Thu thập kết quả đủ để phân tích.
- Không vô tình nuốt mất exception hoặc lỗi cần phát hiện.

### 4.1. Harness quá nông làm coverage dừng sớm

Ví dụ, harness chỉ gọi parser rồi bỏ kết quả:

~~~python
def fuzz_one(data):
    try:
        parse_json(data)
    except ParseError:
        pass
~~~

Nếu parser thành công nhưng các bước xử lý nghiệp vụ không được gọi, fuzzing chỉ khám phá parser. Điều này có thể đúng nếu mục tiêu là parser, nhưng không đủ nếu muốn kiểm tra cả bộ xử lý dữ liệu phía sau.

Harness sâu hơn có thể:

~~~python
def fuzz_one(data):
    try:
        value = parse_json(data)
        validate_schema(value)
        normalize_record(value)
        process_record(value)
    except ExpectedInputError:
        return
~~~

Cần phân biệt exception dự kiến cho đầu vào không hợp lệ với lỗi bất thường. Nếu bắt mọi exception và bỏ qua, harness có thể che mất lỗi mà fuzzing cần phát hiện.

### 4.2. Reset trạng thái giữa các lần chạy

Nếu target giữ trạng thái trong bộ nhớ, một lần chạy có thể ảnh hưởng lần sau. Ví dụ:

- Cache còn dữ liệu từ candidate trước.
- Bộ đếm hoặc singleton không được reset.
- Một request tạo bản ghi mà request sau đọc lại.
- Parser giữ buffer hoặc trạng thái giao thức.
- Một lỗi trước đó làm target ở trạng thái không bình thường.

Có thể dùng process mới cho mỗi lần chạy, hàm reset, fixture độc lập hoặc snapshot. Cách reset phải phù hợp với mục tiêu: nếu đang fuzz giao thức có trạng thái, việc reset sau mỗi thông điệp sẽ phá hủy chuỗi hành vi cần kiểm tra.

### 4.3. Chọn ranh giới target hợp lý

Có thể fuzz một hàm, một parser, một thư viện, một API hoặc một chuỗi dịch vụ. Target càng lớn, càng nhiều tương tác được kiểm tra nhưng tốc độ chạy thường giảm và việc phân tích lỗi khó hơn.

Một chiến lược thường hữu ích:

- Fuzz thành phần nhỏ để tìm lỗi parser và xử lý dữ liệu nhanh.
- Fuzz tích hợp để kiểm tra cách các thành phần phối hợp.
- Fuzz luồng giao thức hoặc trạng thái khi lỗi phụ thuộc vào chuỗi thao tác.
- Dùng regression test ở lớp phù hợp để giữ lại lỗi đã tìm được.

## 5. Xây dựng seed corpus có chất lượng

Seed corpus là điểm khởi đầu cho quá trình biến đổi. Chất lượng seed ảnh hưởng đến vùng mã mà công cụ có thể tiếp cận.

Seed tốt thường bao gồm:

- Đầu vào hợp lệ tối thiểu.
- Đầu vào hợp lệ có nhiều trường hoặc cấu trúc lồng nhau.
- Các lớp dữ liệu khác nhau.
- Giá trị biên và kích thước khác nhau.
- Trường tùy chọn có và không có.
- Dữ liệu chứa Unicode hoặc ký tự đặc biệt.
- Đầu vào không hợp lệ có chủ đích.
- Các trường hợp tái hiện lỗi cũ.
- Mẫu giao thức hoặc trạng thái khác nhau.

Không nên chỉ dùng một seed lớn. Một seed quá lớn có thể khó biến đổi mà vẫn giữ được cấu trúc hữu ích; nhiều seed nhỏ và đa dạng thường giúp khám phá nhiều nhánh hơn.

### 5.1. Seed hợp lệ và seed không hợp lệ

Seed hợp lệ giúp công cụ đi sâu vào xử lý nghiệp vụ. Seed không hợp lệ giúp kiểm tra parser, xác thực và xử lý lỗi.

Ví dụ với API nhận JSON:

| Seed | Nội dung | Mục tiêu |
|---|---|---|
| S1 | Object tối thiểu hợp lệ | Đi qua luồng thành công cơ bản |
| S2 | Object có đủ trường tùy chọn | Đi qua các nhánh xử lý mở rộng |
| S3 | Mảng có nhiều phần tử | Khám phá vòng lặp và xử lý phần tử |
| S4 | Trường sai kiểu | Kiểm tra xác thực và lỗi schema |
| S5 | JSON bị cắt giữa chừng | Kiểm tra parser và xử lý input lỗi |
| S6 | Chuỗi Unicode và ký tự escape | Kiểm tra giải mã và chuẩn hóa |
| S7 | Giá trị sát giới hạn độ dài | Kiểm tra biên và cấp phát bộ nhớ |

Seed cần nhỏ đủ để dễ hiểu và tái hiện. Nếu một seed lớn chứa nhiều trường không liên quan, hãy cân nhắc rút gọn trước khi đưa vào corpus.

### 5.2. Lấy seed từ nhiều nguồn

Có thể thu thập seed từ:

- Ví dụ trong đặc tả API.
- Fixture của test hiện có.
- Dữ liệu tổng hợp an toàn.
- Mẫu giao thức hoặc file chuẩn.
- Test hồi quy đã được xác nhận.
- Dữ liệu lỗi đã được làm sạch và loại thông tin nhạy cảm.
- Bộ dữ liệu công khai phù hợp giấy phép.

Không đưa dữ liệu cá nhân, bí mật, token hoặc bản ghi production nhạy cảm vào corpus nếu chưa có cơ chế phê duyệt và khử định danh phù hợp. Seed phải có thể chia sẻ và tái hiện trong phạm vi được phép.

## 6. Các cách biến đổi đầu vào

Mutation là quá trình tạo candidate mới từ seed. Lựa chọn mutation phụ thuộc định dạng đầu vào và mục tiêu khám phá.

### 6.1. Mutation ở mức byte hoặc bit

Các thao tác thường gặp:

- Lật một hoặc nhiều bit.
- Thay byte bằng giá trị khác.
- Xóa byte.
- Chèn byte.
- Nhân đôi một đoạn.
- Hoán đổi các đoạn.
- Thay đổi độ dài.
- Chèn giá trị ở đầu, giữa hoặc cuối.

Cách này hữu ích với parser nhị phân, decoder và định dạng có cấu trúc đơn giản. Tuy nhiên, nó có thể phá hỏng cấu trúc quá sớm, khiến phần lớn candidate bị từ chối trước khi đi sâu.

### 6.2. Mutation theo giá trị

Một số biến đổi nhắm vào giá trị thường có ý nghĩa với chương trình:

- 0, 1, -1.
- Số nguyên nhỏ nhất hoặc lớn nhất của kiểu.
- Giá trị ngay dưới, đúng tại và ngay trên ngưỡng.
- Chuỗi rỗng, chuỗi dài, chuỗi trắng.
- Null, true, false.
- Giá trị lặp.
- Giá trị gần giới hạn kích thước.
- Các byte hoặc chuỗi đặc biệt thường được dùng làm marker.

Các giá trị này có thể kích hoạt nhánh kiểm tra biên, tràn số, xử lý null hoặc so sánh sai.

### 6.3. Mutation theo dictionary

Dictionary là tập token hoặc giá trị có ý nghĩa đối với định dạng hoặc giao thức, ví dụ:

- Tên trường JSON: name, id, status.
- Từ khóa trong ngôn ngữ truy vấn.
- Header giao thức.
- Giá trị enum.
- Dấu phân cách.
- Magic bytes của file.
- Từ khóa trong định dạng cấu hình.

Dictionary giúp mutation tạo đầu vào có cơ hội vượt qua parser hoặc validator. Nên lấy token từ schema, tài liệu giao thức và code được phép truy cập; tránh đưa bí mật hoặc dữ liệu production vào dictionary.

### 6.4. Mutation có nhận thức cấu trúc

Với đầu vào có cấu trúc như JSON, XML, protobuf hoặc ngôn ngữ truy vấn, mutation có nhận thức cấu trúc có thể:

- Thêm hoặc bỏ trường.
- Đổi kiểu của một trường.
- Thêm hoặc bỏ phần tử mảng.
- Thay đổi giá trị nhưng giữ schema.
- Lồng object sâu hơn.
- Đổi thứ tự trường nếu định dạng cho phép.
- Tạo tham chiếu thiếu hoặc trùng.
- Cố ý làm sai một phần cấu trúc.

Cách này giúp giữ phần lớn đầu vào hợp lệ trong khi khám phá các nhánh sâu hơn. Có thể kết hợp mutation cấu trúc với mutation byte để kiểm tra parser chịu lỗi.

### 6.5. Splicing – Ghép seed

Splicing ghép các đoạn từ hai hoặc nhiều seed để tạo candidate mới. Ví dụ, một seed có trường thông tin hợp lệ và seed khác có mảng lồng nhau; ghép chúng có thể tạo cấu trúc mới.

Splicing hữu ích khi corpus đã có nhiều ví dụ hợp lệ ở các nhánh khác nhau. Tuy nhiên, ghép tùy tiện có thể tạo cấu trúc không hợp lệ. Có thể dùng parser hoặc grammar để ghép ở ranh giới token hoặc node thay vì byte bất kỳ.

## 7. Dùng novelty để quyết định giữ đầu vào

Novelty là mức độ mới của một candidate so với những feature đã quan sát. Trong coverage-guided fuzzing, novelty thường được đánh giá dựa trên feature coverage hoặc hit-count bucket.

Ví dụ:

| Candidate | Coverage quan sát | Quyết định minh họa |
|---|---|---|
| C1 | Chỉ đi qua các cạnh đã thấy với bucket cũ | Có thể không thêm vào corpus |
| C2 | Đi qua một cạnh mới trong xử lý trường optional | Giữ làm seed mới |
| C3 | Đi qua cạnh cũ nhưng tạo bucket hit count mới | Có thể giữ nếu công cụ coi là novelty |
| C4 | Tạo crash mới | Lưu như lỗi cần điều tra |
| C5 | Không có coverage mới nhưng vi phạm invariant | Lưu như phát hiện lỗi theo oracle |

Đây là ví dụ khái niệm. Chính sách chính xác tùy công cụ và mục tiêu chiến dịch.

### 7.1. Novelty không đồng nghĩa đầu vào tốt hơn về mọi mặt

Một candidate mở thêm cạnh mới có thể chỉ đi qua mã xử lý lỗi ít quan trọng. Một candidate khác không thêm coverage nhưng có thể phát hiện lỗi dữ liệu hoặc vi phạm hợp đồng ở một nhánh đã biết.

Do đó, cần theo dõi riêng:

- Novelty về coverage.
- Crash và lỗi runtime.
- Vi phạm oracle hoặc invariant.
- Thời gian thực thi.
- Kích thước input.
- Khả năng tái hiện.
- Mức rủi ro của thành phần được kích hoạt.

### 7.2. Tránh nhầm coverage mới với đường đi hoàn toàn mới

Edge coverage thường ghi nhận các cạnh hoặc feature, không nhất thiết lưu toàn bộ chuỗi đường đi. Hai đầu vào có thể có chuỗi thực thi khác nhau nhưng cùng tập cạnh đã quan sát. Ngược lại, một khác biệt nhỏ về cạnh có thể được coi là novelty dù phần lớn đường đi giống nhau.

Khi báo cáo, hãy dùng đúng thuật ngữ của công cụ: edge coverage, branch coverage, feature count hoặc path coverage. Không gọi mọi feature mới là một đường đi hoàn chỉnh mới nếu công cụ không đo như vậy.

## 8. Chiến lược chọn seed và phân bổ lượt chạy

Khi corpus có nhiều seed, công cụ phải quyết định seed nào được chọn và candidate nào nhận nhiều lượt mutation hơn. Việc này ảnh hưởng đến tốc độ khám phá.

Các yếu tố thường được xem xét:

- Seed tạo nhiều feature mới.
- Seed nhỏ và chạy nhanh.
- Seed có khả năng mở rộng nhánh sâu.
- Seed chưa được chọn trong một thời gian.
- Seed đại diện cho một trạng thái hoặc cấu trúc hiếm.
- Seed có lịch sử tạo ra lỗi.
- Chi phí thực thi và mức độ timeout.

Một số công cụ dùng power schedule để phân bổ thêm lượt cho seed được đánh giá có giá trị. Seed có coverage mới hoặc kích thước nhỏ có thể được ưu tiên; seed chậm hoặc ít đóng góp có thể nhận ít lượt hơn. Cách tính cụ thể phụ thuộc công cụ.

### 8.1. Giữ cân bằng giữa seed nhanh và seed sâu

Seed ngắn thường chạy nhanh và cho phép nhiều vòng mutation. Seed lớn hoặc phức tạp có thể mở đường tới nhánh sâu nhưng làm giảm số lần chạy mỗi giây.

Nếu chỉ ưu tiên seed nhanh, công cụ có thể bỏ qua các luồng phức tạp. Nếu chỉ ưu tiên seed sâu, tổng số candidate được thử có thể quá ít. Hãy theo dõi cả tốc độ thực thi và coverage tăng thêm để đánh giá.

### 8.2. Seed hiếm vẫn có thể quan trọng

Một seed kích hoạt trạng thái ít gặp có thể không tạo nhiều coverage mới trong các vòng gần đây nhưng vẫn cần được giữ. Ví dụ, một mẫu giao thức có handshake đặc biệt hoặc một file có cấu trúc lồng sâu có thể là cửa vào duy nhất tới một vùng mã.

Đừng xóa seed chỉ dựa trên kích thước hoặc tần suất sử dụng. Hãy xem nó đại diện cho feature hoặc trạng thái nào trước khi loại.

## 9. Corpus minimization và quản lý dữ liệu

Corpus minimization là quá trình giảm kích thước hoặc số lượng seed mà vẫn giữ các feature cần thiết. Mục tiêu là giảm chi phí chạy mà không làm mất khả năng khám phá.

Có thể giảm corpus bằng cách:

- Loại seed trùng lặp về feature coverage.
- Rút gọn input nhưng vẫn giữ feature mục tiêu.
- Chọn seed nhỏ nhất đại diện cho một feature.
- Loại trường hoặc phần dữ liệu không cần thiết.
- Giữ lại seed quan trọng cho crash và regression riêng.

### 9.1. Minimization không phải xóa mọi seed lớn

Một seed lớn có thể cần thiết để kích hoạt cấu trúc phức tạp hoặc chuỗi trạng thái. Trước khi loại, hãy xác định feature nào chỉ seed đó mới kích hoạt.

Corpus chính và tập regression lỗi có thể được quản lý riêng:

- **Corpus khám phá:** seed phục vụ mutation và coverage.
- **Regression corpus:** đầu vào tái hiện lỗi đã xác nhận.
- **Reference corpus:** đầu vào mẫu dùng để xác minh hành vi chuẩn.

Một seed có thể xuất hiện ở nhiều nhóm nếu nó có nhiều vai trò. Không để bước minimization xóa mất bằng chứng hồi quy.

### 9.2. Giảm gọn input để tìm nguyên nhân

Khi tìm thấy crash, input có thể rất lớn. Input minimization cố gắng bỏ các phần không cần thiết mà vẫn giữ được lỗi.

Ví dụ, một JSON có hàng trăm trường gây crash. Có thể lần lượt bỏ trường, rút ngắn mảng, giảm độ dài chuỗi và đơn giản hóa số để tìm payload nhỏ nhất còn tái hiện lỗi.

Một input tối thiểu giúp:

- Hiểu điều kiện gây lỗi.
- Tạo test hồi quy dễ đọc.
- Rút ngắn thời gian tái hiện.
- Giảm nhiễu khi debug.
- Chia sẻ bằng chứng dễ hơn.

Không nên chỉ dựa vào một lần giảm gọn. Hãy chạy lại input đã tối giản nhiều lần nếu target có tính không xác định hoặc bất đồng bộ.

## 10. Kết hợp coverage feedback với oracle

Coverage-guided fuzzing trả lời câu hỏi “đầu vào này có mở rộng phạm vi thực thi không?”. Oracle trả lời câu hỏi “hành vi này có đúng không?”. Hai câu hỏi khác nhau.

Các oracle có thể kết hợp:

- Crash bất thường.
- Sanitizer phát hiện truy cập bộ nhớ sai.
- Timeout hoặc tiêu thụ tài nguyên vượt giới hạn.
- Assertion hoặc invariant bị vi phạm.
- Metamorphic relation không được thỏa mãn.
- Differential testing cho kết quả khác giữa các triển khai.
- Schema hoặc hợp đồng bị vi phạm.
- Trạng thái dữ liệu không nhất quán.

### 10.1. Crash và lỗi runtime

Một crash thường là tín hiệu quan trọng, nhưng cần phân biệt:

- Crash do lỗi chương trình.
- Thoát có kiểm soát vì đầu vào không hợp lệ.
- Exception được đặc tả là phản hồi lỗi bình thường.
- Crash của harness hoặc môi trường.
- Lỗi do thiếu tài nguyên hoặc timeout.

Hãy lưu exit code, signal hoặc exception, stack trace, input, cấu hình và phiên bản build. Một log “process exited” không đủ để xác định nguyên nhân.

### 10.2. Sanitizer

Sanitizer là công cụ phát hiện một số lỗi runtime khi chạy chương trình, ví dụ:

- Truy cập ngoài phạm vi bộ nhớ.
- Use-after-free.
- Tràn hoặc truy cập bộ nhớ không hợp lệ.
- Data race trong cấu hình phù hợp.
- Undefined behavior trong một số loại instrumentation.

Sanitizer thường làm chậm chương trình và có thể thay đổi đặc tính thực thi. Nên ghi rõ build và sanitizer được dùng trong chiến dịch. Không phải mọi sanitizer đều phát hiện mọi lỗi; không có cảnh báo không chứng minh chương trình không có lỗi.

### 10.3. Metamorphic và differential oracle

Có thể dùng coverage để tìm đầu vào đi sâu, sau đó kiểm tra quan hệ giữa đầu vào gốc và đầu vào biến đổi. Ví dụ, candidate mới mở nhánh xử lý ảnh; tạo một biến thể thay đổi độ sáng trong phạm vi được xác nhận và kiểm tra nhãn có giữ quan hệ mong đợi không.

Differential testing có thể chạy cùng đầu vào qua hai triển khai hoặc hai phiên bản và so sánh kết quả theo hợp đồng. Cần xác định khác biệt nào là lỗi và khác biệt nào được phép do phiên bản hoặc thuật toán.

## 11. Ví dụ thực hành: fuzzing một API nhận JSON

Giả sử API nhận thông tin đăng ký khóa học:

~~~json
{
  "studentId": "STU-1001",
  "courseId": "COURSE-200",
  "email": "learner@example.test",
  "preferences": {
    "schedule": "evening",
    "notifications": true
  }
}
~~~

Target có các bước:

1. Đọc JSON.
2. Kiểm tra schema.
3. Kiểm tra studentId và courseId.
4. Kiểm tra quyền và trạng thái học viên.
5. Kiểm tra lớp còn chỗ.
6. Tạo đăng ký.
7. Phát sự kiện xác nhận.

### 11.1. Seed corpus ban đầu

Có thể tạo các seed:

| Seed | Biến thể | Nhánh muốn tiếp cận |
|---|---|---|
| S1 | JSON hợp lệ tối thiểu | Parse và xử lý cơ bản |
| S2 | Có đủ preferences | Xử lý object lồng nhau |
| S3 | preferences là null | Nhánh xử lý null hoặc từ chối |
| S4 | studentId thiếu | Xác thực trường bắt buộc |
| S5 | studentId sai kiểu | Kiểm tra schema |
| S6 | notifications là false | Nhánh Boolean khác |
| S7 | Email dài hoặc có Unicode | Chuẩn hóa và kiểm tra định dạng |
| S8 | JSON bị cắt | Nhánh lỗi parser |

### 11.2. Mutation và phản hồi

Bắt đầu từ S1, công cụ có thể tạo:

- S1a: đổi notifications từ true sang false.
- S1b: bỏ courseId.
- S1c: đổi preferences thành mảng.
- S1d: thêm trường unknown.
- S1e: làm studentId thành chuỗi rỗng.
- S1f: thêm nhiều phần tử vào preferences hoặc cấu trúc lồng nhau.

Nếu S1a mở nhánh mới trong xử lý thông báo, nó có thể được giữ trong corpus. Nếu S1b chỉ đi vào nhánh lỗi đã biết, có thể không thêm vào corpus khám phá, nhưng vẫn có thể giữ như regression hoặc test schema. Nếu S1f tạo crash hoặc sanitizer report, lưu candidate và bắt đầu điều tra.

### 11.3. Oracle cần kiểm tra

Ngoài coverage, có thể kiểm tra:

- API không crash với dữ liệu sai định dạng.
- Lỗi đầu vào được trả theo hợp đồng.
- Đăng ký hợp lệ không vượt sức chứa.
- Gửi cùng request với cùng khóa idempotency không tạo đăng ký trùng nếu hợp đồng hỗ trợ.
- Không phát sự kiện xác nhận khi đăng ký bị từ chối.
- Trường không liên quan không làm thay đổi dữ liệu nghiệp vụ ngoài quy tắc.
- Thông tin nhạy cảm không xuất hiện trong log lỗi.

Fuzzing có thể phát hiện một candidate mở nhánh sâu nhưng không đủ để xác nhận kết quả nghiệp vụ. Oracle phải kiểm tra những thuộc tính quan trọng.

## 12. Fuzzing đầu vào có cấu trúc và grammar

Đầu vào có cấu trúc thường bị parser từ chối nếu mutation làm hỏng cú pháp. Để đi sâu hơn, có thể dùng grammar-based hoặc structure-aware fuzzing.

Grammar mô tả các thành phần và cách kết hợp của đầu vào. Ví dụ JSON có object, array, string, number, Boolean và null. Một grammar cho request đăng ký có thể mô tả trường bắt buộc và trường tùy chọn.

Có thể áp dụng hai chiến lược:

- **Grammar-aware generation:** sinh đầu vào từ grammar để giữ cấu trúc hợp lệ.
- **Grammar-aware mutation:** sửa node trong cấu trúc hiện có, ví dụ đổi kiểu, bỏ trường hoặc thêm phần tử.

### 12.1. Giữ cấu trúc để đi sâu

Nếu mục tiêu là logic nghiệp vụ sau parser, nên giữ nhiều candidate hợp lệ để tiếp cận nhánh sâu. Nếu mục tiêu là parser, cần cả dữ liệu sai cú pháp và cấu trúc biên.

Một chiến dịch có thể chia thành:

- Tập đầu vào hợp lệ để kiểm tra logic sâu.
- Tập đầu vào gần hợp lệ để kiểm tra xác thực.
- Tập đầu vào sai cấu trúc để kiểm tra độ bền parser.
- Tập đầu vào lớn hoặc lồng sâu để kiểm tra giới hạn tài nguyên.

### 12.2. Constraint-aware mutation

Một số đầu vào cần thỏa ràng buộc liên trường. Ví dụ, startDate phải trước endDate, courseId phải tồn tại hoặc chữ ký phải khớp payload. Mutation ngẫu nhiên có thể phá ràng buộc khiến target từ chối sớm.

Có thể dùng custom mutator hoặc generator để:

- Cập nhật trường phụ thuộc khi một trường thay đổi.
- Sinh ID tham chiếu có tồn tại trong fixture.
- Tạo cặp ngày hợp lệ.
- Tính lại checksum hoặc length field.
- Giữ chữ ký hoặc token thử nghiệm hợp lệ khi cần đi sâu.

Khi muốn kiểm tra nhánh từ chối do ràng buộc sai, hãy cố ý phá một điều kiện mỗi lần để biết nhánh nào được kích hoạt.

## 13. Fuzzing giao thức và chuỗi trạng thái

Với giao thức hoặc API có trạng thái, một input riêng lẻ có thể không đủ. Hành vi phụ thuộc vào chuỗi thông điệp hoặc trạng thái trước đó.

Ví dụ một phiên đăng ký:

~~~text
CONNECT
AUTHENTICATE
SELECT_COURSE
CREATE_REGISTRATION
PAY
CONFIRM
~~~

Fuzzing có thể biến đổi:

- Thứ tự thông điệp.
- Bỏ một thông điệp.
- Gửi lặp thông điệp.
- Gửi thông điệp không đúng trạng thái.
- Ngắt kết nối giữa hai bước.
- Gửi dữ liệu không hợp lệ trong một thông điệp.
- Tiếp tục phiên sau timeout.

### 13.1. Seed theo chuỗi sự kiện

Corpus có thể lưu cả chuỗi sự kiện thay vì một payload. Coverage feedback sẽ giúp chọn chuỗi mở ra trạng thái hoặc chuyển tiếp mới.

Cần xác định cách reset phiên. Nếu mỗi lần chạy phải bắt đầu từ trạng thái sạch, harness cần tạo phiên mới. Nếu mục tiêu là kiểm tra phục hồi sau lỗi, cần lưu và khôi phục trạng thái đúng theo kịch bản.

### 13.2. Tránh nhầm lỗi môi trường với lỗi giao thức

Khi fuzzing giao thức, kết nối có thể bị đóng do giới hạn server, rate limit hoặc timeout. Hãy phân biệt:

- Phản hồi từ chối hợp lệ.
- Kết nối đóng theo chính sách.
- Lỗi parser hoặc state machine.
- Server crash.
- Môi trường không đáp ứng.
- Giới hạn tài nguyên bị vượt.

Ghi nhận mã phiên, chuỗi thông điệp, thời điểm, cấu hình và log tương quan để tái hiện.

## 14. Theo dõi tiến độ chiến dịch

Một chiến dịch fuzzing cần được theo dõi để biết liệu việc tìm kiếm còn tiến triển hay đã bão hòa.

Các chỉ số hữu ích:

- Số lần thực thi mỗi giây.
- Tổng số lần thực thi.
- Số feature hoặc cạnh coverage đã thấy.
- Coverage tăng thêm theo thời gian.
- Số seed trong corpus.
- Kích thước corpus.
- Số crash duy nhất sau khi phân nhóm.
- Số timeout và lỗi sanitizer.
- Số candidate được giữ lại.
- Thời gian chạy trung bình và phân vị cao.
- Mức sử dụng CPU, bộ nhớ và dung lượng lưu trữ.

Không nên chỉ nhìn tổng số lượt chạy. Một triệu lần chạy có thể lặp đi lặp lại vùng mã đã biết; một chiến dịch ít lượt hơn nhưng tìm được nhánh sâu hoặc lỗi mới có thể hữu ích hơn.

### 14.1. Coverage plateau

Coverage plateau là giai đoạn coverage gần như không tăng trong một khoảng thời gian. Điều này không nhất thiết có nghĩa target đã được kiểm tra đầy đủ.

Nguyên nhân có thể gồm:

- Corpus thiếu seed mở đường tới nhánh mới.
- Mutation phá cấu trúc quá sớm.
- Harness không gọi tới phần mã sâu hơn.
- Điều kiện khó vượt qua như magic value, checksum hoặc token.
- Dependency không được instrument.
- Target có nhánh chỉ đạt được qua chuỗi trạng thái.
- Bộ chọn seed quá thiên lệch về một nhóm đầu vào.

### 14.2. Cách phản ứng khi coverage bão hòa

1. Kiểm tra instrumentation và xác nhận target được đo đúng.
2. Xem các nhánh chưa đạt có thể tiếp cận qua harness không.
3. Bổ sung seed hợp lệ từ schema hoặc test hiện có.
4. Dùng dictionary cho token và giá trị có ý nghĩa.
5. Dùng grammar-aware mutation để giữ cấu trúc.
6. Xem xét custom mutator cho checksum, length hoặc ràng buộc liên trường.
7. Kiểm tra có cần fuzz chuỗi trạng thái thay vì payload đơn không.
8. Chia target thành harness nhỏ hơn nếu vùng xử lý đang bị che bởi nhiều lớp.
9. Xem lại thời gian, kích thước và phân bổ lượt chạy.
10. Ghi rõ vùng chưa tiếp cận và lý do.

Không nên tăng thời gian chạy vô hạn mà không thay đổi giả thuyết hoặc chiến lược khi coverage đã bão hòa.

## 15. Phân tích và giảm gọn lỗi tìm được

Một chiến dịch có thể tìm nhiều crash nhưng một số crash có cùng nguyên nhân. Cần phân nhóm và xác định lỗi duy nhất để ưu tiên xử lý.

### 15.1. Phân nhóm crash

Có thể dùng:

- Stack trace hoặc vị trí lỗi.
- Loại sanitizer.
- Signal hoặc exit code.
- Call stack đã chuẩn hóa.
- Dấu vết coverage quanh lỗi.
- Trạng thái target khi crash.
- Input đã tối giản.

Không chỉ dựa vào thông báo lỗi vì nhiều nguyên nhân có thể tạo cùng thông báo hoặc cùng vị trí crash.

### 15.2. Tối giản input

Quy trình gợi ý:

1. Lưu bản gốc cùng checksum.
2. Tạo bản sao để giảm gọn.
3. Bỏ từng trường hoặc đoạn dữ liệu.
4. Giảm số phần tử trong mảng hoặc chuỗi.
5. Đơn giản hóa giá trị nhưng giữ loại dữ liệu.
6. Chạy lại sau mỗi lần giảm.
7. Giữ thay đổi nếu lỗi vẫn tái hiện.
8. Lặp đến khi không thể giảm thêm theo chiến lược hiện tại.
9. Chạy lại input cuối nhiều lần.
10. Lưu phiên bản tối giản làm regression seed.

Một input nhỏ hơn không nhất thiết là tối thiểu tuyệt đối. Mục tiêu thực tế là đủ nhỏ, dễ hiểu và tái hiện ổn định.

### 15.3. Phân biệt crash mới và crash đã biết

Nhiều input có thể dẫn tới cùng lỗi. Hãy xác định lỗi theo nguyên nhân hoặc nhóm stack trace, không chỉ đếm số file crash. Ghi liên kết giữa các input tái hiện cùng một lỗi để tránh báo cáo trùng và không làm mất các biến thể có ích.

## 16. Tái hiện và chuyển lỗi thành regression test

Fuzzing thường tạo ra đầu vào khó đọc hoặc phụ thuộc trạng thái. Trước khi sửa lỗi, cần tái hiện độc lập.

Thông tin cần lưu:

- Input nguyên gốc và input tối giản.
- Seed cha và lịch sử mutation nếu công cụ hỗ trợ.
- Phiên bản source hoặc binary.
- Cấu hình build và sanitizer.
- Command hoặc cách chạy harness.
- Môi trường và giới hạn timeout.
- Stack trace hoặc log.
- Kết quả tái hiện qua nhiều lần.
- Yêu cầu hoặc rủi ro liên quan.

Sau khi lỗi được xác nhận và sửa:

1. Thêm input tối giản vào regression corpus.
2. Viết assertion hoặc kiểm tra lỗi cụ thể nếu có thể.
3. Chạy regression test trong CI phù hợp.
4. Chạy lại fuzzing để kiểm tra các biến thể lân cận.
5. Ghi nhận lỗi đã sửa và phiên bản chứa bản sửa.
6. Giữ seed regression qua các lần corpus minimization.

Không nên chỉ xóa crash khỏi thư mục sau khi sửa. Nếu không giữ lại input hồi quy, lỗi có thể xuất hiện lại mà không được phát hiện.

## 17. Giới hạn tài nguyên và độ an toàn của chiến dịch

Fuzzing có thể tạo đầu vào rất lớn, lặp nhanh và làm target tiêu thụ tài nguyên. Cần đặt giới hạn để chiến dịch có thể vận hành và kết quả không bị nhầm lẫn.

Xác định:

- Timeout mỗi lần chạy.
- Giới hạn kích thước input.
- Giới hạn bộ nhớ.
- Giới hạn số process hoặc worker.
- Giới hạn dung lượng corpus và crash artifacts.
- Giới hạn thời gian chiến dịch.
- Cơ chế restart target.
- Quy tắc lưu log và dữ liệu.
- Môi trường cô lập nếu target có tác động bên ngoài.

Đối với API có tác động nghiệp vụ, dùng môi trường thử nghiệm và dữ liệu tổng hợp. Không fuzz trực tiếp endpoint production có thể tạo giao dịch, gửi thông báo hoặc thay đổi dữ liệu thật nếu chưa có quy trình kiểm soát được phê duyệt.

### 17.1. Timeout cần được diễn giải đúng

Một input chạy lâu có thể do:

- Vòng lặp vô hạn.
- Thuật toán có độ phức tạp cao.
- Input hợp lệ nhưng kích thước lớn.
- Dịch vụ phụ thuộc chậm.
- Máy chạy fuzz đang quá tải.
- Deadlock hoặc chờ tài nguyên.

Hãy tái chạy trong môi trường kiểm soát, xem CPU, bộ nhớ, stack và trạng thái thread nếu có. Không coi mọi timeout là cùng một lỗi.

## 18. Báo cáo kết quả fuzzing

Báo cáo cần giúp người khác hiểu phạm vi đã kiểm tra, cách tìm kiếm được điều khiển và phần nào còn chưa được bao phủ.

Một báo cáo có thể gồm:

| Mục | Nội dung |
|---|---|
| Target | Thành phần, API hoặc parser được fuzz |
| Harness | Cách đưa đầu vào và reset trạng thái |
| Build | Phiên bản, compiler, instrumentation và sanitizer |
| Seed corpus | Nguồn, số lượng và kích thước |
| Mutation strategy | Byte, dictionary, grammar hoặc custom mutator |
| Feedback | Edge, branch hoặc feature coverage |
| Thời lượng | Khoảng thời gian và tổng lượt chạy |
| Coverage | Feature hoặc coverage tăng thêm |
| Findings | Crash, timeout, sanitizer và oracle violation |
| Regression | Input đã chuyển thành test hồi quy |
| Giới hạn | Vùng chưa tiếp cận, dependency không instrument hoặc oracle chưa có |

### 18.1. Phân biệt coverage với chất lượng

Báo cáo nên nêu riêng:

- Coverage đã đạt theo chỉ số cụ thể.
- Tốc độ tăng coverage.
- Số lỗi duy nhất đã xác nhận.
- Số candidate chưa phân loại.
- Tỷ lệ crash đã được giảm gọn và tái hiện.
- Rủi ro còn lại.

Coverage tăng không đồng nghĩa số lỗi tăng hoặc chất lượng tốt hơn. Coverage không tăng cũng không chứng minh không còn lỗi.

## 19. Quy trình triển khai coverage-guided fuzzing

Có thể áp dụng quy trình sau:

1. **Chọn target:** xác định thành phần, đầu vào và ranh giới cần kiểm tra.
2. **Xây dựng harness:** gọi đúng target, kiểm soát trạng thái và phân biệt lỗi đầu vào dự kiến.
3. **Bật instrumentation:** xác nhận coverage phản ánh mã mục tiêu.
4. **Xây dựng seed corpus:** gồm dữ liệu hợp lệ, không hợp lệ, biên và regression.
5. **Chọn mutation:** byte, giá trị, dictionary, grammar hoặc custom mutator.
6. **Xác định feedback:** chọn edge, branch hoặc feature phù hợp với công cụ.
7. **Kết hợp oracle:** crash, sanitizer, invariant, schema, metamorphic hoặc differential.
8. **Đặt giới hạn:** timeout, kích thước input, bộ nhớ, process và thời gian.
9. **Chạy chiến dịch:** theo dõi lượt chạy, coverage, corpus và lỗi.
10. **Phân tích novelty:** giữ candidate mở rộng phạm vi theo chính sách.
11. **Xử lý plateau:** điều chỉnh seed, harness, grammar hoặc chiến lược.
12. **Phân nhóm và giảm gọn lỗi:** tìm nguyên nhân và input tái hiện nhỏ.
13. **Tạo regression test:** giữ lỗi đã xác nhận trong suite.
14. **Báo cáo:** nêu phạm vi, kết quả, giới hạn và rủi ro còn lại.

### 19.1. Checklist trước khi bắt đầu

- Target và harness đã được xác định rõ chưa?
- Coverage instrumentation có đo đúng mã mục tiêu không?
- Có seed hợp lệ và không hợp lệ không?
- Seed có đa dạng về cấu trúc và giá trị không?
- Mutation strategy có phù hợp định dạng không?
- Có oracle để phát hiện crash hoặc hành vi sai không?
- Có reset trạng thái phù hợp không?
- Có timeout và giới hạn tài nguyên không?
- Có thể tái hiện cùng input trên cùng build không?
- Có cơ chế lưu crash và corpus không?
- Dữ liệu thử nghiệm có an toàn và không chứa bí mật không?

### 19.2. Checklist khi kết thúc chiến dịch

- Coverage và feature count đã được ghi lại cùng định nghĩa công cụ chưa?
- Có biết vùng mã nào chưa được tiếp cận không?
- Crash đã được phân nhóm và giảm gọn chưa?
- Timeout đã được phân biệt theo nguyên nhân chưa?
- Lỗi xác nhận đã có regression seed chưa?
- Corpus đã được sao lưu và quản lý phiên bản chưa?
- Các giả định của harness và oracle đã được ghi chưa?
- Rủi ro còn lại và đề xuất bước tiếp theo đã rõ chưa?

## 20. Những sai sót thường gặp

**Chỉ sinh dữ liệu ngẫu nhiên mà không dùng phản hồi:** Công cụ có thể lặp lại các đầu vào bị từ chối sớm. Hãy dùng coverage hoặc tín hiệu phù hợp để ưu tiên candidate mở rộng phạm vi.

**Tin rằng coverage cao chứng minh hệ thống đúng:** Coverage chỉ phản ánh thực thi. Hãy kết hợp oracle và assertion để xác minh hành vi.

**Instrument sai phạm vi:** Coverage của wrapper không đại diện cho thư viện hoặc service cần kiểm tra. Hãy xác minh instrumentation trên target.

**Harness nuốt mọi exception:** Lỗi bất thường có thể bị coi như đầu vào không hợp lệ. Hãy phân biệt lỗi dự kiến và lỗi cần báo.

**Chỉ dùng seed không hợp lệ:** Parser có thể từ chối sớm và không đi sâu vào logic. Hãy thêm seed hợp lệ và gần hợp lệ.

**Chỉ dùng seed hợp lệ:** Parser và xử lý lỗi có thể không được kiểm tra. Hãy thêm đầu vào sai cấu trúc có chủ đích.

**Mutation phá hỏng cấu trúc quá sớm:** Candidate bị từ chối trước nhánh mục tiêu. Hãy dùng dictionary, grammar hoặc mutation có nhận thức cấu trúc.

**Giữ mọi candidate:** Corpus phình to và làm giảm hiệu quả chọn seed. Hãy dùng novelty và minimization có kiểm soát.

**Xóa seed lớn mà không kiểm tra feature:** Có thể mất đường vào duy nhất tới một nhánh. Hãy đánh giá đóng góp coverage trước khi loại.

**Không kiểm soát trạng thái:** Một lần chạy ảnh hưởng lần sau, khiến kết quả khó tái hiện. Hãy reset hoặc quản lý stateful sequence đúng mục tiêu.

**Bỏ qua timeout và sanitizer:** Chỉ tìm crash thông thường có thể bỏ sót lỗi tài nguyên hoặc bộ nhớ. Hãy cấu hình oracle phù hợp.

**Không giảm gọn input lỗi:** Payload lớn làm khó điều tra và tạo regression test. Hãy minimization và tái hiện độc lập.

**Không giữ lỗi làm regression:** Lỗi đã sửa có thể quay lại. Hãy lưu input tối giản và chạy lại trong CI.

**Không ghi giới hạn chiến dịch:** Coverage plateau hoặc dependency không instrument có thể bị hiểu nhầm là đã kiểm tra đầy đủ. Hãy báo cáo phần chưa tiếp cận.

## Kết luận

Coverage-guided fuzzing dùng phản hồi thực thi để hướng việc sinh và chọn đầu vào mới. Người thiết kế cần instrument đúng target, xây dựng harness đáng tin cậy, chuẩn bị seed đa dạng, chọn mutation phù hợp và giữ candidate có novelty hoặc phát hiện có giá trị. Corpus cần được quản lý và giảm gọn có kiểm soát; crash và timeout cần được tái hiện, phân tích rồi chuyển thành regression test. Khi coverage được kết hợp với oracle, sanitizer, invariant và báo cáo giới hạn, fuzzing trở thành một hoạt động kiểm thử có định hướng, có thể đo lường và truy vết thay vì chỉ tạo thật nhiều dữ liệu ngẫu nhiên.
