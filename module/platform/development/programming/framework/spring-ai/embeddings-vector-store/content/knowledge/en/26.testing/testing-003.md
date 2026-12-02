# Kiểm thử luồng ETL, metadata và định danh của các đoạn

Trong hệ thống RAG dùng Spring AI, chất lượng tìm kiếm phụ thuộc trực tiếp vào dữ liệu đã được nạp vào `VectorStore`. Một câu trả lời kém có thể bắt nguồn từ parser bỏ sót nội dung, bộ chia đoạn cắt sai ngữ cảnh, metadata bị mất, ID thay đổi sau mỗi lần chạy hoặc các đoạn cũ vẫn còn trong kho vector. Vì vậy, kiểm thử cần bao phủ toàn bộ đường đi từ tài liệu nguồn đến các đoạn được lưu và truy xuất.

Bài này tập trung vào ba phần liên kết với nhau:

- **ETL (Extract, Transform, Load):** đọc tài liệu, chuẩn hóa, chia đoạn, làm giàu dữ liệu và nạp vào kho vector.
- **Metadata:** thông tin giúp truy nguyên nguồn, lọc kết quả và áp dụng ranh giới truy cập.
- **Định danh đoạn:** ID ổn định để cập nhật, xóa, chống nạp trùng và theo dõi từng đoạn qua các lần xử lý.

Các ví dụ sử dụng những kiểu dữ liệu phổ biến của Spring AI như `Document`, `TokenTextSplitter` và `VectorStore`. Cấu hình constructor hoặc cách khởi tạo `VectorStore` có thể thay đổi giữa các phiên bản Spring AI và backend; hãy dùng API tương ứng với phiên bản đang được khai báo trong dự án.

## 1. Xác định luồng dữ liệu và hợp đồng cần bảo vệ

Một pipeline nạp dữ liệu thường có các bước sau:

```mermaid
flowchart LR
    A["Tài liệu nguồn"] --> B["Extract: đọc và parse"]
    B --> C["Transform: chuẩn hóa"]
    C --> D["Split: chia thành đoạn"]
    D --> E["Metadata và ID"]
    E --> F["Embedding"]
    F --> G["Load: VectorStore"]
    G --> H["Similarity search"]
```

Mỗi bước nên có đầu vào, đầu ra và hành vi lỗi có thể kiểm tra. Ví dụ, parser nhận một tệp PDF và trả về nội dung cùng thông tin trang; bước chuẩn hóa loại bỏ khoảng trắng thừa nhưng không làm mất dấu tiếng Việt; bộ chia đoạn tạo ra các đoạn có kích thước phù hợp; bước gắn metadata giữ lại `source_id` và `tenant_id`; bước tạo ID sinh cùng một kết quả khi xử lý lại cùng một phiên bản tài liệu.

| Bước | Hợp đồng cần kiểm thử | Lỗi thường gặp |
|---|---|---|
| Extract | Đọc đúng nguồn, nhận diện định dạng, xử lý tài liệu lỗi theo chính sách | Parser bỏ trang, đọc sai encoding, âm thầm trả về nội dung rỗng |
| Transform | Chuẩn hóa có kiểm soát, giữ nội dung và thứ tự có ý nghĩa | Mất dấu, ghép nhầm đoạn, xóa nhầm ký hiệu trong mã nguồn |
| Split | Kích thước và overlap nằm trong giới hạn; đoạn giữ đủ ngữ cảnh | Cắt giữa câu hoặc bảng, bỏ sót nội dung, tạo đoạn rỗng |
| Metadata | Trường bắt buộc tồn tại, đúng kiểu và đúng nguồn | Mất `tenant_id`, sai `source_id`, metadata bị ghi đè |
| Identity | ID ổn định, duy nhất trong phạm vi thiết kế | Sinh UUID mới ở mỗi lần chạy, trùng ID giữa hai nguồn |
| Load | Ghi, cập nhật và xóa đúng tập đoạn | Nạp trùng, còn đoạn cũ, ghi một phần nhưng báo thành công |
| Retrieval | Bộ lọc và dữ liệu trả về đúng hợp đồng | Lẫn dữ liệu tenant, thiếu metadata, truy xuất nội dung lỗi thời |

Nên xác định rõ các bất biến trước khi viết test. Một bộ bất biến thực tế có thể gồm:

1. Mọi đoạn được lưu đều có nội dung không rỗng và thuộc về đúng tài liệu nguồn.
2. Các đoạn của cùng một tài liệu có chung `source_id`, `tenant_id` và phiên bản nguồn.
3. `chunk_index` phản ánh thứ tự sinh đoạn, không bị trùng trong một lần ingest.
4. ID không đổi khi cùng một đầu vào được xử lý lại với cùng chính sách chia đoạn.
5. Khi tài liệu thay đổi hoặc bị xóa, các đoạn cũ được xử lý theo chính sách cập nhật đã chọn.
6. Một truy vấn của tenant chỉ có thể nhận những đoạn mà tenant đó được phép đọc.

## 2. Chia tầng kiểm thử

Không cần gọi mô hình embedding thật trong mọi test. Hãy chia kiểm thử theo phạm vi để xác định nhanh lỗi xuất hiện ở đâu.

| Tầng | Thành phần | Cách kiểm thử | Mục tiêu |
|---|---|---|---|
| Unit | Chuẩn hóa, metadata mapper, ID generator, quy tắc chia đoạn | JUnit, AssertJ; dữ liệu đầu vào cố định | Kiểm tra quy tắc và trường hợp biên nhanh chóng |
| Component | Pipeline từ `Document` nguồn đến danh sách `Document` đã sẵn sàng ghi | Mock hoặc fake các phụ thuộc bên ngoài | Kiểm tra dữ liệu đi qua các bước có được bảo toàn |
| Integration | `VectorStore`, embedding adapter và database | Testcontainers hoặc môi trường kiểm thử cô lập | Kiểm tra schema, kiểu metadata, filter, add, search và delete |
| End-to-end | Nạp tài liệu rồi truy vấn qua luồng ứng dụng | Dữ liệu mẫu và embedding cố định hoặc môi trường staging | Xác nhận hành vi người dùng nhìn thấy |

Unit test nên chiếm phần lớn vì chạy nhanh và chỉ ra lỗi chính xác. Integration test xác nhận hợp đồng với backend thực tế. End-to-end test chỉ cần một số kịch bản đại diện, chẳng hạn tài liệu được nạp, tìm thấy bằng câu hỏi liên quan và không xuất hiện trong kết quả của tenant khác.

## 3. Chuẩn bị fixture có tính đại diện

Fixture là dữ liệu mẫu được kiểm soát để test có thể chạy lặp lại. Không nên chỉ dùng một đoạn văn ngắn, sạch và có cấu trúc hoàn hảo. Hãy tạo một tập nhỏ phản ánh các loại tài liệu mà hệ thống thực sự xử lý:

- Văn bản tiếng Việt có dấu, ký tự Unicode, dấu ngoặc kép và dấu câu.
- Tài liệu dài có tiêu đề, mục con, danh sách và phần chân trang lặp lại.
- Bảng có tiêu đề cột, nhiều dòng và ô chứa nội dung dài.
- Đoạn mã có dấu ngoặc, dấu thụt dòng và chuỗi ký tự đặc biệt.
- Tài liệu rỗng, chỉ có khoảng trắng hoặc chứa trang không trích xuất được.
- Hai tài liệu có nội dung giống nhau nhưng khác `source_id` hoặc `tenant_id`.
- Một tài liệu được cập nhật, rút ngắn hoặc xóa sau lần ingest đầu tiên.

Mỗi fixture nên có kết quả mong đợi ở mức cần thiết: số tài liệu được tạo, các mốc nội dung quan trọng phải còn, metadata bắt buộc và chính sách xử lý lỗi. Với PDF hoặc HTML, lưu fixture nhỏ trong test resources để test không phụ thuộc vào tệp tải từ Internet.

Ví dụ tạo `Document` đầu vào bằng Spring AI:

```java
Document source = Document.builder()
    .id("handbook-42")
    .text("Quy trình triển khai dịch vụ ...")
    .metadata(Map.of(
        "source_id", "handbook-42",
        "tenant_id", "tenant-a",
        "source_version", "v3",
        "source_type", "handbook"
    ))
    .build();
```

Giữ fixture độc lập với dịch vụ embedding bên ngoài. Khi cần kiểm tra cách tính vector, dùng embedding giả có kết quả xác định; dành một nhóm smoke test riêng cho provider thật nếu dự án cần xác minh cấu hình kết nối.

## 4. Kiểm thử Extract và Transform

### 4.1. Kiểm tra kết quả parse

Với mỗi loại nguồn, kiểm tra cả nội dung lẫn thông tin cấu trúc mà các bước sau cần dùng. Một parser PDF có thể trả về văn bản theo trang; parser HTML có thể cần giữ tiêu đề và đường dẫn; parser mã nguồn cần giữ nguyên dấu xuống dòng có ý nghĩa.

Các trường hợp nên có test riêng:

- Tệp hợp lệ trả về nội dung mong đợi và đúng thứ tự.
- Tệp không hỗ trợ định dạng được báo lỗi rõ ràng.
- Tệp hỏng hoặc không đọc được tuân theo chính sách retry, bỏ qua hoặc đưa vào hàng chờ lỗi.
- Tệp không có nội dung có ý nghĩa không tạo ra các đoạn rỗng để embedding.
- Lỗi ở một tài liệu không làm mất dấu những tài liệu khác trong batch, nếu pipeline được thiết kế để xử lý từng tài liệu độc lập.

Đừng chỉ kiểm tra `result` khác `null`. Hãy kiểm tra các cụm từ hoặc mốc nội dung quan trọng, số trang hoặc loại nguồn khi đó là một phần hợp đồng. Nếu parser có thể thay đổi khoảng trắng hoặc dấu phân cách, so sánh nội dung sau chuẩn hóa theo quy tắc đã công bố thay vì so sánh chuỗi thô một cách quá cứng nhắc.

### 4.2. Kiểm tra chuẩn hóa

Chuẩn hóa cần có tính xác định: cùng một đầu vào và cùng cấu hình phải cho cùng kết quả. Một số phép biến đổi phổ biến là chuẩn hóa xuống dòng, bỏ khoảng trắng thừa ở rìa, loại bỏ header/footer đã nhận diện và chuyển các ký tự không hợp lệ về dạng được hỗ trợ.

Không áp dụng quy tắc tổng quát kiểu xóa mọi dấu câu hoặc gộp toàn bộ khoảng trắng. Những thao tác đó có thể phá hỏng mã nguồn, bảng, đường dẫn, số hiệu điều khoản hoặc cấu trúc câu. Hãy viết test chứng minh các ký tự có ý nghĩa vẫn còn sau chuẩn hóa.

Ví dụ, với văn bản tiếng Việt, test cần phát hiện việc biến `bảo mật`, `bảo mật dữ liệu` thành chuỗi mất dấu. Với mã nguồn, test cần bảo đảm dấu `{}`, `()`, dấu nháy và thụt dòng cần thiết không bị xóa. Với bảng, test cần xác định cách biểu diễn ranh giới cột để mô hình còn hiểu được quan hệ giữa giá trị và tiêu đề.

## 5. Kiểm thử chia đoạn

Spring AI cung cấp `TokenTextSplitter` để chia `Document` thành các đoạn theo giới hạn token và một số cấu hình liên quan. Cách khởi tạo và tham số cụ thể cần đối chiếu phiên bản Spring AI của dự án. Dù dùng splitter có sẵn hay splitter tùy chỉnh, hãy kiểm thử hợp đồng đầu ra thay vì chỉ kiểm tra số lượng đoạn.

Ví dụ kiểm tra nhanh với splitter:

```java
TokenTextSplitter splitter = new TokenTextSplitter();
List<Document> chunks = splitter.split(List.of(source));

assertThat(chunks).isNotEmpty();
assertThat(chunks).allSatisfy(chunk -> {
    assertThat(chunk.getText()).isNotBlank();
    assertThat(chunk.getMetadata()).containsEntry("source_id", "handbook-42");
});
```

Đoạn test này chỉ là điểm bắt đầu. Cần bổ sung các kiểm tra theo chính sách chia đoạn của ứng dụng:

**Giới hạn kích thước.** Nếu cấu hình theo token, hãy dùng cùng cách đếm token hoặc cùng splitter để xác minh. Độ dài ký tự không tương đương số token, đặc biệt với tiếng Việt, mã nguồn và nội dung có nhiều ký hiệu. Kiểm tra cả đoạn ở đầu, giữa và cuối tài liệu.

**Overlap.** Nếu các đoạn có phần chồng lấn, kiểm tra rằng phần ngữ cảnh được giữ đủ để hiểu câu ở ranh giới. Overlap quá nhỏ có thể làm mất tham chiếu; overlap quá lớn làm tăng chi phí embedding và tạo nhiều kết quả gần trùng nhau. Chọn một vài câu nằm đúng ranh giới để xác minh hành vi.

**Độ bao phủ và thứ tự.** Các ý quan trọng trong tài liệu phải xuất hiện trong ít nhất một đoạn. Kiểm tra thứ tự các đoạn theo tài liệu nguồn và phát hiện đoạn bị lặp ngoài mức overlap dự kiến. Với splitter có thể thay đổi cách đặt ranh giới giữa các phiên bản, ưu tiên kiểm tra các bất biến nội dung thay vì khóa cứng toàn bộ chuỗi kết quả.

**Trường hợp biên.** Kiểm tra tài liệu rỗng, tài liệu ngắn hơn giới hạn, tài liệu dài, một từ hoặc một dòng dài bất thường, ký tự Unicode, bảng và mã nguồn. Xác định rõ pipeline bỏ qua, báo lỗi hay tạo một đoạn cho từng trường hợp.

**Metadata sau khi split.** Nhiều splitter sao chép metadata từ `Document` nguồn sang các đoạn, nhưng ứng dụng vẫn cần kiểm tra điều đó. Đặc biệt, đừng mặc định rằng mọi metadata tùy chỉnh đều được giữ nguyên khi thay splitter hoặc nâng cấp thư viện.

## 6. Kiểm thử metadata

Metadata mô tả nguồn gốc và ngữ cảnh của một đoạn. Nó thường được dùng để lọc theo tenant, loại tài liệu, phiên bản, quyền truy cập hoặc vị trí trong tài liệu. Metadata sai có thể làm kết quả tìm kiếm sai hoặc làm lộ dữ liệu giữa các nhóm người dùng.

Một tập trường tham khảo:

| Trường | Ý nghĩa | Quy tắc kiểm thử |
|---|---|---|
| `source_id` | Định danh tài liệu nguồn | Không rỗng; mọi đoạn thuộc cùng tài liệu có cùng giá trị |
| `tenant_id` | Phạm vi sở hữu dữ liệu | Bắt buộc nếu hệ thống đa tenant; không được mất khi split |
| `source_version` | Phiên bản hoặc revision của nguồn | Thay đổi khi nội dung nguồn được cập nhật |
| `chunk_index` | Vị trí đoạn trong tài liệu | Là số nguyên, bắt đầu theo quy ước thống nhất và không trùng |
| `chunk_count` | Tổng số đoạn của phiên bản | Phù hợp với số đoạn thực tế sau khi chia |
| `source_type` | Loại nguồn như PDF, HTML hoặc handbook | Nằm trong tập giá trị được ứng dụng hỗ trợ |
| `page_number` / `section` | Vị trí trong tài liệu | Chính xác khi parser cung cấp được thông tin đó |
| `content_hash` | Dấu vân tay nội dung đã chuẩn hóa | Thay đổi khi nội dung đoạn thay đổi |
| `chunker_version` | Phiên bản chính sách chia đoạn | Đổi khi thay đổi thuật toán hoặc cấu hình có ảnh hưởng đến kết quả |

Không phải backend vector nào cũng hỗ trợ mọi kiểu metadata hoặc biểu thức filter giống nhau. Hãy thống nhất kiểu dữ liệu và tên trường trước khi ghi. Ví dụ, `chunk_index` nên luôn là số nguyên; đừng ghi lúc là chuỗi `"2"`, lúc là số `2`. Chỉ lưu các trường mà ứng dụng thực sự cần lọc, hiển thị hoặc truy nguyên. Tránh đưa toàn bộ đối tượng parser, nội dung nhạy cảm hoặc dữ liệu nhị phân vào metadata.

Các test metadata nên xác minh:

1. Trường bắt buộc có mặt và không rỗng.
2. Giá trị được ánh xạ từ đúng tài liệu nguồn, không bị lấy nhầm từ tài liệu trước trong batch.
3. Metadata nguồn được giữ qua bước chia đoạn; metadata riêng của đoạn như `chunk_index` được thêm đúng.
4. Quy tắc ghi đè rõ ràng: dữ liệu do hệ thống kiểm soát như `tenant_id` không thể bị metadata do người tải lên tự cung cấp ghi đè.
5. Trường không hợp lệ được từ chối, chuẩn hóa hoặc bỏ qua theo một chính sách nhất quán.
6. Metadata dùng để lọc có thể được backend lưu và truy vấn đúng kiểu.

Một lỗi dễ bỏ qua là dùng chung một `Map` mutable cho nhiều đoạn. Nếu bước sau sửa map, metadata của các đoạn khác có thể bị thay đổi ngoài ý muốn. Khi bổ sung metadata theo từng đoạn, tạo bản sao map của đoạn đó rồi thêm các trường riêng.

## 7. Thiết kế và kiểm thử định danh đoạn

ID của đoạn là khóa mà `VectorStore` dùng để phân biệt các bản ghi. Sinh UUID ngẫu nhiên mới mỗi lần ingest thường khiến một tài liệu được nạp lại thành nhiều bản ghi. ID xác định giúp pipeline nhận diện bản ghi cần cập nhật hoặc xóa.

Một chiến lược có thể dùng các thành phần sau để tạo ID:

```text
tenant_id
+ source_id
+ source_version
+ chunker_version
+ chunk_index
+ content_hash
```

Sau đó băm chuỗi đã chuẩn hóa bằng SHA-256 để tạo ID có độ dài cố định. Không đưa tên người dùng, đường dẫn riêng tư hoặc thông tin nhạy cảm trực tiếp vào ID lưu trữ. `content_hash` nên được tính từ nội dung đã chuẩn hóa theo cùng quy tắc ở mọi lần chạy.

Ví dụ minh họa một hàm tạo khóa xác định:

```java
String identityMaterial = String.join("\n",
    tenantId,
    sourceId,
    sourceVersion,
    chunkerVersion,
    Integer.toString(chunkIndex),
    contentHash
);

String chunkId = sha256(identityMaterial);
```

`sha256` ở đây đại diện cho hàm băm của ứng dụng. Trong triển khai thật, cần mã hóa đầu vào có phân tách rõ ràng hoặc dùng cấu trúc dữ liệu được serialize ổn định để tránh hai tập trường khác nhau tạo ra cùng một chuỗi ghép. Chuẩn hóa chữ hoa/thường và Unicode phải được quy định nhất quán nếu chúng ảnh hưởng đến identity.

### 7.1. Những thuộc tính phải kiểm thử

- **Tính xác định:** cùng tenant, nguồn, phiên bản, chính sách chia đoạn, vị trí và nội dung phải sinh cùng ID.
- **Tính phân biệt:** hai tenant khác nhau hoặc hai tài liệu nguồn khác nhau không được vô tình dùng chung ID trong cùng namespace của kho vector.
- **Tính nhạy với thay đổi:** nội dung hoặc phiên bản nguồn thay đổi phải tạo ra identity mới theo chiến lược đã chọn.
- **Tính ổn định theo cấu hình:** thay đổi `chunker_version` phải được phản ánh khi cấu hình mới làm thay đổi ranh giới hoặc nội dung đoạn.
- **Tính duy nhất trong một lần ingest:** không có hai đoạn khác nhau cùng ID.
- **Tính lặp an toàn:** chạy lại cùng một lần ingest không làm tăng số bản ghi ngoài dự kiến.

Ví dụ unit test cho identity generator của ứng dụng:

```java
@Test
void sameChunkInputProducesSameId() {
    String first = identity.create(
        "tenant-a", "handbook-42", "v3", "split-v1", 0, "hash-abc");
    String second = identity.create(
        "tenant-a", "handbook-42", "v3", "split-v1", 0, "hash-abc");

    assertThat(first).isEqualTo(second);
}

@Test
void differentTenantsProduceDifferentIds() {
    String tenantA = identity.create(
        "tenant-a", "handbook-42", "v3", "split-v1", 0, "hash-abc");
    String tenantB = identity.create(
        "tenant-b", "handbook-42", "v3", "split-v1", 0, "hash-abc");

    assertThat(tenantA).isNotEqualTo(tenantB);
}
```

Đây là ví dụ về hợp đồng của lớp identity do ứng dụng định nghĩa; tên lớp và chữ ký phương thức cần khớp với thiết kế thực tế.

### 7.2. Chọn chính sách khi tài liệu thay đổi

ID xác định chỉ giải quyết việc nhận diện. Pipeline còn phải quyết định cách thay thế tập đoạn cũ. Có hai cách phổ biến:

**Xóa rồi nạp lại theo nguồn.** Tìm các ID thuộc `source_id` và `tenant_id`, xóa tập cũ, sau đó thêm tập mới. Cách này dễ hiểu và phù hợp khi backend hỗ trợ thao tác đủ tin cậy. Cần kiểm thử trường hợp xóa thành công nhưng thêm mới thất bại để tránh nguồn bị mất toàn bộ dữ liệu.

**Nạp theo phiên bản rồi chuyển phiên bản đang hoạt động.** Ghi các đoạn của phiên bản mới, xác minh đã ghi đủ, cập nhật trạng thái phiên bản đang dùng rồi dọn phiên bản cũ. Cách này hữu ích khi cần giảm khoảng trống dữ liệu trong lúc cập nhật, nhưng cần quản lý trạng thái và dọn dữ liệu cũ rõ ràng.

Trong cả hai cách, test phải bao gồm tài liệu dài bị rút ngắn. Nếu phiên bản mới chỉ có hai đoạn trong khi phiên bản cũ có năm đoạn, ba đoạn cũ phải được xóa hoặc không còn được truy xuất. Chỉ kiểm tra các đoạn mới đã được thêm là chưa đủ.

## 8. Kiểm thử bước Load với VectorStore

Spring AI cung cấp abstraction `VectorStore` để ứng dụng thêm, tìm kiếm và xóa `Document` mà không phải gắn toàn bộ logic nghiệp vụ với một backend cụ thể. Pipeline nên tạo ra danh sách `Document` hoàn chỉnh trước khi gọi `add`, bao gồm ID và metadata đã được kiểm tra.

Một số thao tác cần xác minh ở tầng component:

```java
vectorStore.add(chunks);

List<Document> matches = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query("quy trình triển khai dịch vụ")
        .topK(5)
        .build()
);

vectorStore.delete(List.of(chunkId));
```

Ví dụ trên minh họa các thao tác phổ biến; filter expression, overload và cấu hình cụ thể phụ thuộc phiên bản Spring AI cùng vector store được sử dụng.

Ở component test, có thể mock `VectorStore` để kiểm tra pipeline gửi đúng số đoạn, đúng ID, đúng metadata và không gọi `add` khi dữ liệu đầu vào không đạt điều kiện. Dùng `ArgumentCaptor` để lấy danh sách `Document` được truyền vào rồi kiểm tra từng trường. Khi kiểm tra batch, xác minh thứ tự nếu thứ tự là một phần hợp đồng; nếu không, so sánh theo ID để test tránh phụ thuộc vào thứ tự không được đảm bảo.

Các kịch bản Load quan trọng:

- Nạp lần đầu tạo đúng số bản ghi.
- Nạp lại cùng nguồn và cùng phiên bản tuân theo chính sách idempotency.
- Cập nhật nội dung không để lại đoạn lỗi thời.
- Xóa nguồn chỉ xóa dữ liệu thuộc nguồn và tenant tương ứng.
- Một batch có bản ghi lỗi tuân theo chính sách all-or-nothing hoặc partial success đã định nghĩa.
- Lỗi embedding hoặc lỗi ghi kho vector được báo về đúng tầng xử lý; không đánh dấu nguồn đã hoàn tất khi dữ liệu chưa được ghi đầy đủ.
- Retry không nhân đôi dữ liệu và không bỏ sót bước dọn dữ liệu cũ.

Đừng giả định mọi backend có cùng ngữ nghĩa upsert, transaction hoặc delete. Integration test phải xác minh hành vi thực tế của backend được cấu hình trong ứng dụng.

## 9. Integration test với PostgreSQL và PGvector

Nếu dự án dùng PGvector, hãy chạy integration test với PostgreSQL thật trong môi trường cô lập, chẳng hạn Testcontainers và image PostgreSQL đã cài extension `vector`. Test cần xác nhận extension, bảng, chỉ mục và kiểu vector được tạo theo cấu hình của dự án. Cấu hình bean `PgVectorStore` có thể khác giữa các phiên bản Spring AI, vì vậy nên tái sử dụng cấu hình ứng dụng và chỉ thay datasource cùng embedding model bằng cấu hình test.

Để test không gọi dịch vụ embedding bên ngoài, có thể cung cấp embedding model giả trả về vector xác định, đúng số chiều mà schema đang khai báo. Như vậy test vẫn kiểm tra được việc ghi vector, đọc lại, lọc metadata và xóa bản ghi. Một nhóm smoke test riêng mới cần gọi provider embedding thật bằng secret lấy từ biến môi trường hoặc secret store của môi trường kiểm thử.

Nên có các kịch bản sau:

1. Khởi tạo database mới và xác nhận schema/vector extension sẵn sàng.
2. Thêm một vài `Document`, tìm kiếm và xác nhận kết quả chứa đúng ID cùng metadata.
3. Tìm kiếm với filter theo `tenant_id` hoặc `source_id`, xác nhận chỉ nhận các bản ghi phù hợp.
4. Xóa một ID và xác nhận ID đó không còn xuất hiện.
5. Nạp lại cùng dữ liệu để kiểm tra chính sách chống trùng của ứng dụng và backend.
6. Gửi metadata có kiểu không được hỗ trợ hoặc vector sai số chiều để xác nhận lỗi được phát hiện rõ ràng.
7. Khởi động lại context hoặc kết nối mới để xác nhận dữ liệu đã ghi thực sự tồn tại trong database, không chỉ nằm trong bộ nhớ test.

Không nên khẳng định test đã xác minh semantic ranking chỉ vì một bản ghi được trả về. Với vector giả, mục tiêu chính là xác minh hợp đồng lưu trữ và filter. Muốn đánh giá chất lượng embedding và thứ hạng ngữ nghĩa, cần một tập truy vấn có nhãn và một quy trình đánh giá riêng.

## 10. Kiểm thử filter và ranh giới tenant

Trong ứng dụng đa tenant, metadata như `tenant_id` thường tham gia vào điều kiện truy vấn. Đây là một phần của kiểm soát truy cập dữ liệu. Test cần xác minh filter được áp dụng ở mọi đường truy vấn, kể cả truy vấn mặc định, truy vấn có filter nghiệp vụ và truy vấn dùng để lấy dữ liệu nguồn phục vụ cập nhật hoặc xóa.

Tạo tối thiểu hai tenant với nội dung dễ phân biệt. Nạp một đoạn chỉ thuộc tenant A và một đoạn chỉ thuộc tenant B. Khi truy vấn dưới danh tính tenant A, kết quả không được chứa ID, nội dung hoặc metadata của tenant B. Lặp lại test cho các đường tìm kiếm khác nhau và trường hợp filter rỗng.

Không dựa vào việc prompt yêu cầu mô hình “không tiết lộ dữ liệu” để bảo vệ tenant. Việc giới hạn dữ liệu phải được thực hiện trong tầng truy xuất và được kiểm thử như một quy tắc bắt buộc. Nếu backend hỗ trợ filter expression, hãy kiểm tra cú pháp và kiểu trường trên backend thật; đồng thời kiểm tra ứng dụng không nhận filter do người dùng gửi rồi ghép trực tiếp vào biểu thức mà không xác thực.

## 11. Kiểm thử lỗi, retry và tính nhất quán

ETL thường gồm nhiều thao tác nối tiếp và có thể thất bại giữa chừng. Cần xác định trạng thái nguồn sau mỗi lỗi: chưa xử lý, đang xử lý, hoàn tất, hoàn tất một phần hay cần retry. Trạng thái này nên được lưu ở nơi phù hợp với kiến trúc của ứng dụng và có thể đối chiếu với các bản ghi đã nạp.

Các tình huống nên mô phỏng:

- Parser lỗi trước khi có đoạn nào được tạo.
- Một tài liệu trong batch lỗi nhưng các tài liệu khác hợp lệ.
- Embedding provider timeout hoặc trả về vector không hợp lệ.
- Vector store từ chối một batch hoặc mất kết nối sau khi nhận yêu cầu.
- Worker chạy lại cùng một sự kiện ingest do message được gửi nhiều lần.
- Hai lần ingest cùng nguồn diễn ra gần như đồng thời.
- Quá trình cập nhật bị dừng sau khi đã ghi phiên bản mới nhưng chưa dọn phiên bản cũ.

Với mỗi tình huống, xác minh log và trạng thái nghiệp vụ đủ để điều tra, retry không tạo dữ liệu trùng, và truy vấn không trả về tập dữ liệu nửa cũ nửa mới ngoài chính sách đã chọn. Nếu backend không hỗ trợ transaction bao trùm cả embedding và ghi vector, cần có cơ chế bù trừ hoặc quy trình reconcile để phát hiện và sửa trạng thái dở dang.

## 12. Đánh giá chất lượng truy xuất sau ingest

Kiểm thử ETL không kết thúc khi `VectorStore.add` không ném exception. Cần xác nhận dữ liệu được lưu có thể phục vụ truy vấn. Chuẩn bị một tập câu hỏi nhỏ gắn với các đoạn nguồn mong đợi. Với mỗi câu hỏi, ghi nhận ID hoặc `source_id` liên quan và kiểm tra kết quả nằm trong top-k theo tiêu chí đã chọn.

Một số chỉ số hữu ích:

- **Recall@k:** trong k kết quả đầu, có bao nhiêu tài liệu/đoạn liên quan được tìm thấy.
- **Precision@k:** trong k kết quả đầu, tỷ lệ kết quả thực sự liên quan.
- **MRR (Mean Reciprocal Rank):** vị trí xuất hiện của kết quả liên quan đầu tiên qua nhiều truy vấn.
- **Tỷ lệ truy xuất rỗng:** số truy vấn có nội dung liên quan nhưng không tìm thấy kết quả.
- **Tỷ lệ metadata hợp lệ:** số kết quả có đủ trường nguồn và trường lọc cần thiết.

Không nên khóa cứng một thứ hạng duy nhất khi dùng embedding provider thật, vì model, dữ liệu và cấu hình có thể làm điểm tương đồng dao động. Dùng ngưỡng và tập dữ liệu đánh giá có kiểm soát; ghi nhận model, phiên bản splitter, cấu hình embedding và phiên bản nguồn để so sánh giữa các lần thay đổi.

## 13. Tổ chức test trong dự án Spring Boot

Một cấu trúc đơn giản có thể tách test theo trách nhiệm:

```text
src/test/java/...
  ingestion/
    TextNormalizationTest.java
    ChunkSplittingTest.java
    MetadataMappingTest.java
    ChunkIdentityTest.java
    IngestionPipelineTest.java
  vectorstore/
    VectorStoreRepositoryTest.java
    PgVectorStoreIntegrationTest.java
  retrieval/
    TenantFilterIntegrationTest.java
    RetrievalEvaluationTest.java
src/test/resources/
  fixtures/
    handbook-vi.txt
    handbook-table.md
    sample-code.java
```

Unit test có thể chạy trong mọi lần build. Integration test dùng profile riêng và Testcontainers để tạo database dùng một lần. Test gọi provider bên ngoài nên được tách khỏi luồng CI mặc định, có giới hạn chi phí và không ghi secret vào log. Dữ liệu test cần được dọn sau mỗi test hoặc dùng namespace riêng để test chạy song song không ảnh hưởng nhau.

Tránh test phụ thuộc vào thứ tự thực thi, dữ liệu còn sót từ lần chạy trước hoặc vector store dùng chung giữa nhiều developer. Mỗi test phải tự tạo trạng thái cần thiết và có thể chạy độc lập.

## 14. Checklist trước khi đưa pipeline vào vận hành

- [ ] Parser có test cho định dạng hợp lệ, lỗi, rỗng và nội dung tiếng Việt.
- [ ] Chuẩn hóa giữ nguyên thông tin có ý nghĩa trong văn bản, bảng và mã nguồn.
- [ ] Splitter được kiểm tra về giới hạn token, overlap, thứ tự, độ bao phủ và trường hợp biên.
- [ ] Metadata bắt buộc được giữ qua các bước; kiểu dữ liệu và tên trường nhất quán.
- [ ] Metadata do hệ thống kiểm soát không bị dữ liệu đầu vào ghi đè.
- [ ] ID ổn định khi chạy lại, phân biệt tenant/nguồn và thay đổi theo chính sách phiên bản.
- [ ] Ingest lặp lại không tạo bản ghi trùng ngoài dự kiến.
- [ ] Cập nhật tài liệu rút ngắn hoặc thay đổi cấu trúc không để lại đoạn cũ có thể truy xuất.
- [ ] Lỗi parse, embedding, ghi và retry có trạng thái xử lý rõ ràng.
- [ ] Integration test xác minh add, search, metadata filter và delete trên backend thực tế.
- [ ] Tenant filter được áp dụng trên mọi đường truy xuất dữ liệu.
- [ ] Có tập truy vấn đánh giá chất lượng retrieval và theo dõi thay đổi theo phiên bản.

Một pipeline ETL đáng tin cậy phải tạo ra dữ liệu có thể truy nguyên, cập nhật và truy xuất một cách nhất quán. Khi kiểm thử riêng từng hợp đồng của parser, splitter, metadata, identity và `VectorStore`, nhóm phát triển có thể khoanh vùng lỗi nhanh hơn, phát hiện sớm dữ liệu cũ hoặc sai phạm vi truy cập, đồng thời nâng cấp cấu hình Spring AI mà vẫn giữ được hành vi ingest đã cam kết.
