# Giảm rủi ro khi giải tuần tự đối tượng Java không tin cậy

Java native serialization có thể tái tạo một object graph từ byte stream. Khi gọi ObjectInputStream.readObject(), chương trình không chỉ đọc một cấu trúc dữ liệu thụ động: runtime có thể khởi tạo nhiều lớp, khôi phục tham chiếu và gọi các hook serialization do lớp định nghĩa. Nếu byte stream đến từ nguồn không tin cậy, một object graph được tạo có chủ đích có thể kích hoạt hành vi ngoài dự kiến, tiêu thụ quá nhiều tài nguyên hoặc khai thác những lớp có sẵn trong classpath.

Biện pháp an toàn nhất cho dữ liệu lưu trữ lâu dài thường là tránh Java native serialization và dùng định dạng dữ liệu có schema rõ ràng. Nếu phải đọc file serialization cũ, cần giới hạn kích thước đầu vào, cài ObjectInputFilter trước readObject(), chỉ cho phép đúng các lớp DTO cần thiết, giới hạn độ sâu/số tham chiếu/kích thước mảng, rồi xác thực dữ liệu sau khi giải tuần tự. Bộ lọc giảm bề mặt tấn công nhưng không biến deserialization thành sandbox.

Bài học thuộc module DATA_PERSISTENCE_FILE_PERSISTENCE: thiết kế lưu trữ dữ liệu bền vững bằng tệp trong Java qua Path, Files, định dạng bản ghi và tổ chức thư mục. Việc đọc object stream phải phối hợp với kiểm soát toàn vẹn, versioning, giới hạn tài nguyên, phân quyền file, backup và recovery để một file bị thay đổi không thể tùy ý điều khiển quá trình nạp dữ liệu.

Sau bài học, người học có thể:

- Giải thích rủi ro khi deserialize object graph từ file không tin cậy.
- Nhận diện serialization hooks và gadget-chain risk.
- Phân biệt Java native serialization với định dạng dữ liệu có schema.
- Dùng ObjectInputFilter để giới hạn lớp, depth, references, stream bytes và array length.
- Đặt filter trước lần gọi readObject() đầu tiên.
- Kết hợp giới hạn kích thước file với giới hạn trong filter.
- Xác thực kiểu root object, field, length và invariant sau deserialize.
- Thiết kế migration khỏi Java native serialization.
- Viết kiểm thử cho class bị từ chối, graph quá lớn, file hỏng và dữ liệu sai nghiệp vụ.

## 1. Java native serialization làm gì?

Một lớp triển khai Serializable có thể được ghi thành byte stream bằng ObjectOutputStream:

    try (ObjectOutputStream out = new ObjectOutputStream(
            Files.newOutputStream(path))) {
        out.writeObject(snapshot);
    }

Đọc lại bằng ObjectInputStream:

    try (ObjectInputStream in = new ObjectInputStream(
            Files.newInputStream(path))) {
        Object value = in.readObject();
    }

Serialization ghi thông tin cần thiết để khôi phục object graph, gồm class descriptor, field, tham chiếu và quan hệ giữa các object. Khi đọc, runtime tái tạo graph theo metadata trong stream và các quy tắc của lớp.

Đây là cơ chế tiện lợi cho ứng dụng Java nội bộ, nhưng byte stream gắn chặt với mô hình lớp Java và có thể kích hoạt logic của các lớp trong quá trình khôi phục. Không xem file .ser là một blob dữ liệu vô hại chỉ vì nó nằm trong thư mục ứng dụng.

## 2. Vì sao file trên đĩa vẫn có thể là đầu vào không tin cậy?

Nguồn dữ liệu không chỉ là request từ Internet. File có thể bị thay đổi bởi:

- Người dùng có quyền ghi vào thư mục dữ liệu.
- Process khác chạy dưới cùng tài khoản hoặc tài khoản khác.
- Công cụ import/export hoặc migration.
- Backup được khôi phục từ nguồn không xác minh.
- Đồng bộ thư mục qua share hoặc dịch vụ lưu trữ.
- File tạm còn sót sau crash.
- Lỗ hổng khác cho phép attacker ghi file vào vùng dữ liệu.
- Phiên bản ứng dụng cũ hoặc plugin tạo ra dữ liệu ngoài dự kiến.

Ranh giới tin cậy phải dựa trên quyền ghi và nguồn gốc đã xác minh, không dựa trên phần mở rộng file, thư mục chứa file hoặc việc file từng được ứng dụng tạo ra.

Nếu attacker có thể thay byte stream trước khi ứng dụng đọc, hãy xử lý stream như dữ liệu không tin cậy. Checksum không khóa hoặc chữ ký không xác minh chỉ phát hiện một số thay đổi; chúng không tự làm object graph an toàn.

## 3. Rủi ro của object graph và gadget chain

Một object graph có thể chứa nhiều lớp lồng nhau. Trong quá trình deserialize, một số lớp có thể thực thi logic qua các hook đặc biệt hoặc tương tác với các lớp khác.

Các điểm cần chú ý:

- readObject() có thể thực thi logic tùy chỉnh khi một object được khôi phục.
- readExternal() được gọi với lớp triển khai Externalizable.
- readResolve() có thể thay object vừa đọc bằng object khác.
- readObjectNoData() có thể được gọi trong một số trường hợp tương thích hierarchy.
- ObjectInputValidation có callback sau khi graph được đọc.
- Dynamic proxy và handler có thể đưa thêm hành vi vào graph.

Gadget chain là chuỗi tương tác giữa các lớp có sẵn trong classpath, trong đó việc khôi phục một object dẫn đến hành vi nguy hiểm. Rủi ro phụ thuộc các lớp có mặt, phiên bản thư viện và đường đi thực thi; không cần lớp gốc của ứng dụng chủ động gọi một API nguy hiểm.

Không đưa mã khai thác hoặc gadget class vào ứng dụng để “kiểm tra thử”. Kiểm thử phòng thủ nên xác nhận lớp ngoài allowlist bị từ chối trước khi object được sử dụng.

## 4. Serializable không có nghĩa là an toàn

Serializable chỉ đánh dấu lớp có thể tham gia cơ chế serialization. Nó không chứng minh:

- Byte stream đến từ writer đáng tin cậy.
- Field nằm trong miền giá trị hợp lệ.
- Object graph có kích thước hợp lý.
- Lớp không có side effect trong hook.
- Phiên bản lớp tương thích.
- Dữ liệu không bị sửa sau khi ghi.

serialVersionUID hỗ trợ kiểm tra tương thích phiên bản serialization. Nó không phải chữ ký số, checksum hoặc cơ chế xác thực nguồn gốc.

Các modifier như transient, private hoặc việc gọi readUnshared() cũng không thay thế filter và validation. Chúng có ý nghĩa riêng trong serialization, không tạo ranh giới bảo mật hoàn chỉnh.

## 5. Không deserialize trước rồi mới kiểm tra lớp root

Mẫu không an toàn:

    Object value = in.readObject();
    if (value instanceof UserSnapshot) {
        use((UserSnapshot) value);
    }

Kiểm tra sau readObject() diễn ra sau khi runtime đã xử lý graph và có thể đã gọi serialization hooks. Nếu graph chứa lớp nguy hiểm, tác động có thể xảy ra trước khi nhánh instanceof chạy.

Kiểm soát phải được thiết lập trên ObjectInputStream trước lần đọc object đầu tiên. Sau đó vẫn cần kiểm tra root type và dữ liệu field như một lớp phòng vệ bổ sung.

## 6. Ưu tiên định dạng dữ liệu có schema

Với dữ liệu lưu trữ bền vững, thường nên dùng một định dạng mô tả dữ liệu thay vì tái tạo object graph Java tùy ý:

- JSON với schema và ánh xạ field rõ ràng.
- Protocol Buffers, Avro hoặc CBOR với quy tắc schema/version.
- Định dạng nhị phân riêng có magic, version, length, checksum và record type.
- Record DTO đơn giản được parse thành kiểu Java đã định nghĩa.

Ưu điểm:

- Parser kiểm soát rõ field nào được chấp nhận.
- Không cần khởi tạo lớp tùy ý theo class descriptor trong file.
- Có thể giới hạn depth, record count, string length và payload size.
- Dễ hỗ trợ nhiều ngôn ngữ hoặc phiên bản.
- Dễ kiểm tra byte format và migration.

Định dạng thay thế vẫn phải được cấu hình an toàn. Ví dụ JSON polymorphic typing cho phép dữ liệu chọn class runtime, YAML constructor có thể tạo object, và parser bất kỳ vẫn có thể bị DoS bởi payload quá sâu hoặc quá lớn. Dùng schema tường minh, DTO allowlist và resource limits; không bật cơ chế tự động nạp class theo tên trong dữ liệu.

## 7. Khi nào cần tiếp tục hỗ trợ Java serialization?

Có thể còn file legacy cần đọc vì:

- Dữ liệu cũ chưa thể migrate ngay.
- Có backup cần phục hồi.
- Nhiều phiên bản ứng dụng đang dùng chung format.
- Một thư viện nội bộ đã công bố format serialization.

Trong trường hợp đó, tạo một điểm đọc legacy riêng, giới hạn quyền truy cập, áp dụng filter nghiêm ngặt và chuyển dữ liệu sang format mới sau khi xác minh. Không dùng ObjectInputStream như parser chung cho mọi file hoặc mọi request.

Nếu không thể xác định đầy đủ các lớp hợp lệ trong graph, không thể đặt allowlist đáng tin cậy. Khi ấy nên từ chối đọc trên đường đi chính và xây dựng công cụ migration trong môi trường cô lập có kiểm soát.

## 8. ObjectInputFilter và JEP 290

ObjectInputFilter được chuẩn hóa trong Java 9 (JEP 290). Filter được gọi trong quá trình deserialize để ứng dụng đánh giá thông tin về lớp và graph đang được đọc.

Các API ObjectInputFilter và setObjectInputFilter được dùng trong bài yêu cầu JDK 9 trở lên. Một số bản cập nhật Java 8 đã backport một phần JEP 290, nhưng không nên giả định mọi bản Java 8 đều có cùng API và hành vi. Nếu runtime không có filter phù hợp, ưu tiên nâng cấp JDK được hỗ trợ hoặc chuyển dữ liệu bằng công cụ migration cô lập; không coi việc tự override resolveClass() là thay thế đầy đủ cho graph/resource filtering.

Filter có thể xem:

- serialClass(): lớp đang được kiểm tra, có thể null ở một số lần gọi.
- depth(): độ sâu hiện tại của graph.
- references(): số tham chiếu đã được xử lý.
- streamBytes(): số byte đã tiêu thụ từ stream.
- arrayLength(): độ dài mảng nếu đang kiểm tra array; giá trị âm khi không áp dụng.

Filter trả về:

- ALLOWED: cho phép đối tượng/lớp ở lần kiểm tra này.
- REJECTED: từ chối stream.
- UNDECIDED: filter chưa đưa ra quyết định; filter factory hoặc filter khác có thể còn tham gia tùy cấu hình.

Với một stream legacy cụ thể, filter theo allowlist nên từ chối mặc định mọi lớp không được liệt kê. Không dùng UNDECIDED cho lớp lạ với kỳ vọng rằng nó sẽ tự an toàn.

## 9. Giới hạn tài nguyên trước và trong deserialize

Allowlist lớp chưa đủ. Một graph chỉ gồm lớp hợp lệ vẫn có thể quá lớn hoặc quá sâu.

Đặt giới hạn cho:

| Giới hạn | Mục đích |
| --- | --- |
| File bytes | Không đọc blob vượt ngân sách |
| Stream bytes | Giới hạn byte ObjectInputStream tiêu thụ |
| Graph depth | Chặn object lồng nhau quá sâu |
| References | Giới hạn số object/tham chiếu |
| Array length | Chặn mảng khổng lồ |
| String length | Giới hạn chuỗi sau khi khôi phục |
| Collection size | Giới hạn số phần tử theo nghiệp vụ |
| Processing time | Ngăn tác vụ parse chiếm worker quá lâu |

Các giới hạn phải dựa trên dữ liệu hợp lệ lớn nhất và ngân sách tài nguyên. Không chọn ngưỡng quá cao chỉ để mọi file đều qua; cũng không đặt quá thấp khiến file hợp lệ bị từ chối.

## 10. Allowlist chính xác theo lớp

Allowlist nên chứa các DTO cụ thể mà format thực sự cần. Ví dụ, một snapshot người dùng có thể chỉ cần:

- UserSnapshot
- String
- Enum cụ thể nếu schema sử dụng enum

Tránh cho phép toàn bộ package rộng như com.example.** hoặc tất cả java.util.* nếu không có lý do. Package có thể chứa lớp mới được thêm trong tương lai; allowlist quá rộng sẽ tự mở rộng bề mặt tấn công khi dependency thay đổi.

Nếu graph cần collection, array hoặc proxy, hãy liệt kê chính xác implementation và component type cần thiết, rồi kiểm thử serialized fixture thực tế. Không cho phép Object, Class, ClassLoader, proxy tùy ý hoặc mọi lớp chỉ để giải quyết lỗi filter.

## 11. Đặt filter trước readObject()

Ví dụ với một DTO rất nhỏ:

    final class UserSnapshot implements Serializable {
        private static final long serialVersionUID = 1L;

        private String id;
        private String displayName;
        private long createdAtEpochMillis;

        // Constructor và accessor được lược bớt.
    }

Filter cho phép đúng root DTO và String, đồng thời giới hạn graph:

    static ObjectInputFilter userSnapshotFilter() {
        return info -> {
            if (info.depth() > 8
                    || info.references() > 64
                    || info.streamBytes() > 1_048_576
                    || info.arrayLength() > 4096) {
                return ObjectInputFilter.Status.REJECTED;
            }

            Class<?> type = info.serialClass();
            if (type == null) {
                return ObjectInputFilter.Status.UNDECIDED;
            }

            if (type == UserSnapshot.class || type == String.class) {
                return ObjectInputFilter.Status.ALLOWED;
            }

            return ObjectInputFilter.Status.REJECTED;
        };
    }

Các ngưỡng trong ví dụ chỉ là giá trị minh họa. Hãy đặt chúng theo kích thước snapshot hợp lệ. Nếu DTO có enum hoặc kiểu khác, thêm từng lớp cụ thể sau khi xác minh nhu cầu.

## 12. Ví dụ Java: đọc file với giới hạn và filter

Đoạn mã dưới đây dùng Java 9 trở lên. Nó kiểm tra kích thước file trước, cài filter ngay sau khi tạo ObjectInputStream và xác minh root type cùng field sau khi đọc:

    static UserSnapshot readSnapshot(Path path)
            throws IOException, ClassNotFoundException {

        final long MAX_FILE_BYTES = 1_048_576;

        try (FileChannel channel = FileChannel.open(
                path, StandardOpenOption.READ)) {

            long fileSize = channel.size();
            if (fileSize <= 0 || fileSize > MAX_FILE_BYTES) {
                throw new IOException("Kích thước snapshot không hợp lệ");
            }

            try (ObjectInputStream in = new ObjectInputStream(
                    Channels.newInputStream(channel))) {

                in.setObjectInputFilter(userSnapshotFilter());

                Object value = in.readObject();
                if (value == null
                        || value.getClass() != UserSnapshot.class) {
                    throw new InvalidObjectException(
                        "Root object không đúng kiểu UserSnapshot"
                    );
                }

                UserSnapshot snapshot = (UserSnapshot) value;
                validateSnapshot(snapshot);
                return snapshot;
            }
        }
    }

Mở FileChannel trước khi kiểm tra size giúp kiểm tra và đọc qua cùng một file handle, tránh một số race do kiểm tra Path rồi mở lại Path. Tuy vậy, file vẫn cần được bảo vệ khỏi việc sửa đồng thời theo giao thức của store, ví dụ immutable generation hoặc lock. Filter giới hạn stream bytes trong lúc deserialize; kiểm tra file size là lớp giới hạn bổ sung.

ObjectInputStream đóng stream được tạo từ channel; try-with-resources bên ngoài đóng channel lần nữa, thao tác close lặp lại là an toàn. Trong code thực tế, có thể tổ chức owner cho tài nguyên để cách đóng rõ ràng hơn.

## 13. Vì sao cần kiểm tra cả file size và streamBytes?

Files.size() hoặc FileChannel.size() cho biết kích thước file tại thời điểm kiểm tra. Nó giúp từ chối sớm file quá lớn trước khi khởi tạo parser.

ObjectInputFilter.streamBytes() theo dõi byte đã tiêu thụ trong quá trình deserialize. Nó bổ sung giới hạn trong lúc parser hoạt động, nhất là khi nguồn có thể thay đổi hoặc stream không phải file thường.

Hai giới hạn không thay thế nhau:

- File size cap bảo vệ trước khi parse và giúp đặt ngân sách đầu vào.
- Stream byte cap bảo vệ quá trình đọc object graph.
- Depth/reference/array limits bảo vệ cấu trúc graph.
- Field validation bảo vệ miền giá trị nghiệp vụ.

Nếu file có thể bị sửa đồng thời, dùng lock hoặc immutable source. Không coi lần kiểm tra size là bằng chứng file không thay đổi trong suốt quá trình đọc.

## 14. Filter theo pattern và các giới hạn

Java cũng hỗ trợ tạo filter từ chuỗi pattern:

    ObjectInputFilter filter = ObjectInputFilter.Config.createFilter(
        "maxdepth=8;maxrefs=64;maxbytes=1048576;"
        + "maxarray=4096;"
        + "com.example.storage.UserSnapshot;"
        + "java.lang.String;!*"
    );

Pattern giúp cấu hình ngắn gọn, nhưng phải hiểu cú pháp và thứ tự pattern. Dùng tên lớp chính xác; tránh wildcard package rộng. Pattern !* cuối cùng từ chối lớp không khớp quy tắc cho phép trước đó.

Với format nhạy cảm, filter lập trình bằng Class<?> so sánh chính xác thường dễ review hơn. Dù dùng cách nào, hãy kiểm thử filter bằng fixture hợp lệ và fixture chứa lớp ngoài allowlist.

## 15. Filter per-stream và filter toàn cục

ObjectInputStream.setObjectInputFilter() cho phép đặt filter trên một stream cụ thể. Đây thường là lựa chọn dễ kiểm soát cho một loại file legacy có DTO và giới hạn riêng.

ObjectInputFilter.Config.setSerialFilter() cấu hình filter toàn cục cho JVM. Cách này có thể bảo vệ nhiều đường deserialize, nhưng ảnh hưởng toàn bộ ứng dụng và thư viện. Cần kiểm tra tương tác với các filter khác, container hoặc framework.

Không đặt filter toàn cục một cách tùy tiện trong thư viện dùng chung. Ứng dụng chủ nên sở hữu policy toàn cục; module lưu trữ có thể đặt filter per-stream phù hợp với format của nó.

Filter per-stream phải được đặt trước khi đọc object. Không chờ đến khi đọc xong root object mới cấu hình.

## 16. Filter không phải sandbox

Filter kiểm tra lớp và resource metadata trong quá trình deserialize. Nó không:

- Chạy object graph trong một sandbox riêng.
- Tự xác minh chữ ký hoặc nguồn gốc file.
- Kiểm tra mọi invariant nghiệp vụ.
- Bảo đảm lớp được allowlist không có side effect.
- Ngăn mọi lỗi trong code custom serialization của lớp được cho phép.
- Bảo vệ khỏi mọi lỗ hổng JVM hoặc thư viện.

Một lớp nằm trong allowlist vẫn có thể có readObject() tùy chỉnh nguy hiểm hoặc logic xử lý dữ liệu không an toàn. Vì vậy allowlist phải gồm các DTO đơn giản, có thể review, không có hook không cần thiết và không kéo theo dependency phức tạp.

Không dùng filter như lý do để deserialize dữ liệu tùy ý từ người dùng trong process chính.

## 17. DTO an toàn nên đơn giản

Một DTO lưu trữ nên:

- Chỉ chứa field dữ liệu cần thiết.
- Dùng kiểu primitive, String và enum đã xác định.
- Không chứa service, socket, file handle, class loader hoặc object thực thi.
- Không dùng dynamic proxy.
- Không triển khai Externalizable nếu không thật sự cần.
- Tránh custom readObject/readResolve/readExternal.
- Có giới hạn độ dài và miền giá trị rõ ràng.
- Có schema/version và migration policy.

Tách model lưu trữ khỏi domain object phức tạp. Sau khi parse DTO, validate rồi chuyển sang domain model bằng constructor/factory do ứng dụng kiểm soát.

## 18. Xác thực dữ liệu sau deserialize

Filter chỉ xác nhận lớp và giới hạn graph; nó không biết id có hợp lệ hay createdAtEpochMillis có nằm trong miền nghiệp vụ không.

Ví dụ:

    static void validateSnapshot(UserSnapshot value)
            throws InvalidObjectException {

        if (value.id == null
                || value.id.trim().isEmpty()
                || value.id.length() > 64) {
            throw new InvalidObjectException("id không hợp lệ");
        }

        if (value.displayName == null
                || value.displayName.length() > 200) {
            throw new InvalidObjectException("displayName không hợp lệ");
        }

        if (value.createdAtEpochMillis < 0) {
            throw new InvalidObjectException("createdAt không hợp lệ");
        }
    }

Validation thực tế cần kiểm tra:

- Nullability và độ dài chuỗi.
- Số lượng phần tử và kích thước nested data.
- Enum và identifier có được hỗ trợ.
- Offset, path và reference không vượt vùng cho phép.
- Quan hệ giữa các field.
- Invariant nghiệp vụ.
- Schema version và trạng thái migration.

Không publish object vào state đang hoạt động trước khi toàn bộ validation hoàn tất. Nếu một object graph có nhiều record, hãy validate cả tập dữ liệu theo transaction boundary.

## 19. Xử lý lỗi deserialize

Các lỗi thường gặp:

| Lỗi | Ý nghĩa có thể có | Xử lý |
| --- | --- | --- |
| InvalidClassException | Filter từ chối lớp hoặc serial version không tương thích | Từ chối file; phân biệt filter reject với version mismatch |
| StreamCorruptedException | Header/stream format sai hoặc dữ liệu hỏng | Giữ file và kiểm tra nguồn |
| EOFException | File bị cắt hoặc stream không đầy đủ | Không tự coi là optional field |
| OptionalDataException | Primitive data hoặc block data không như parser mong đợi | Kiểm tra format/writer version |
| ClassNotFoundException | Class descriptor không có trong runtime | Dùng migration/runtime tương thích; không tải class tùy ý |
| InvalidObjectException | Validation hoặc object invariant thất bại | Từ chối publish và ghi lỗi có kiểm soát |
| OutOfMemoryError | Có thể đã cấp phát quá nhiều tài nguyên | Giới hạn trước; không chỉ bắt lỗi sau khi heap cạn |

Không bắt mọi exception rồi trả về object mặc định. Điều đó che giấu corruption và có thể khiến ứng dụng ghi đè file gốc bằng dữ liệu rỗng.

## 20. Không tải lớp theo tên lấy từ dữ liệu

Tránh code tự đọc tên class từ file rồi gọi:

    Class.forName(className)

hoặc dùng reflection để tạo instance tùy ý theo metadata không tin cậy. Điều đó mở rộng dữ liệu đầu vào thành quyền chọn lớp runtime.

Nếu format cần nhiều loại record, dùng registry tường minh:

    switch (recordType) {
        case USER_SNAPSHOT:
            return parseUserSnapshot(payload);
        case INDEX_ENTRY:
            return parseIndexEntry(payload);
        default:
            throw new IOException("Record type không hỗ trợ");
    }

Registry chỉ ánh xạ mã record đã định nghĩa sang parser cụ thể. Vẫn phải kiểm tra length, version, checksum và field trước khi tạo object.

## 21. Classpath và dependency cũng là một phần của bề mặt tấn công

Gadget risk phụ thuộc những lớp có sẵn trong runtime. Thêm một dependency có thể đưa thêm serialization hooks hoặc gadget classes vào classpath dù code nghiệp vụ không thay đổi.

Thực hành:

- Giữ dependency tối thiểu.
- Cập nhật thư viện và JDK theo quy trình bảo mật.
- Không deserialize dữ liệu không tin cậy bằng classpath chứa plugin tùy ý.
- Kiểm tra allowlist khi nâng cấp dependency.
- Không mở rộng allowlist chỉ để một file lạ đọc được.
- Ghi nhận format và runtime version trong log chẩn đoán.

Nếu một file chỉ đọc được khi thêm một thư viện không rõ nguồn gốc vào classpath, dừng lại để đánh giá format và nguồn file.

## 22. Migration khỏi Java native serialization

Một lộ trình thực tế:

1. Xác định các loại file legacy và nguồn tạo file.
2. Liệt kê chính xác root class và toàn bộ nested class hợp lệ.
3. Xây dựng filter per-format với giới hạn tài nguyên.
4. Đọc file legacy trong chế độ read-only.
5. Validate DTO và chuyển sang model trung gian.
6. Serialize sang định dạng schema rõ ràng.
7. Đọc lại output bằng parser mới và kiểm tra invariant.
8. Publish generation mới bằng atomic replace hoặc manifest/pointer.
9. Giữ file legacy theo retention để rollback/điều tra.
10. Tắt đường ghi native serialization sau khi migration hoàn tất.

Không migrate bằng cách deserialize rồi ghi ngay vào file đích đang hoạt động. Nếu process chết giữa chừng, file mới có thể không hoàn chỉnh. Dùng temp file/generation, force, validate và commit point.

## 23. Versioning và serialVersionUID

serialVersionUID giúp Java xác định tính tương thích của phiên bản lớp trong serialization protocol. Khi thay đổi class, hãy quyết định có hỗ trợ đọc file cũ hay không và kiểm thử bằng fixture thật.

Không tự động thay đổi serialVersionUID để “sửa” lỗi InvalidClassException. Việc ép UID có thể khiến runtime cố đọc stream theo layout không tương thích.

Với định dạng mới, version hóa schema độc lập với class name và serialVersionUID. File nên có magic, format version, payload length và checksum để ứng dụng xác định format trước khi parse.

## 24. Bảo vệ đường dẫn và file nguồn

Deserialization thường là một phần của pipeline đọc file. Trước khi mở:

- Xác minh path nằm trong storage root cho phép.
- Từ chối path traversal.
- Xác định chính sách symbolic link.
- Kiểm tra quyền file và owner theo mô hình triển khai.
- Giới hạn kích thước file.
- Dùng immutable generation hoặc lock để tránh writer thay file trong lúc đọc.
- Không ghi đè file nguồn nếu parse hoặc validation thất bại.

Nếu file được lấy từ backup hoặc remote share, xác minh manifest/checksum và nguồn gốc theo protocol của hệ thống. Hash chỉ phát hiện thay đổi so với giá trị tin cậy; hash lưu cạnh file và có thể bị sửa cùng file không chứng minh nguồn gốc.

## 25. Kiểm thử filter và parser

Tạo fixture hợp lệ cho từng schema/version và các fixture lỗi có chủ đích:

| Fixture | Kết quả mong đợi |
| --- | --- |
| Root DTO hợp lệ | Đọc và validate thành công |
| Lớp ngoài allowlist | Filter reject trước khi sử dụng object |
| Graph quá sâu | Filter reject theo max depth |
| Quá nhiều references | Filter reject |
| Stream vượt byte limit | Filter reject hoặc bounded input từ chối |
| Array vượt giới hạn | Filter reject |
| File vượt MAX_FILE_BYTES | Từ chối trước khi deserialize |
| Root object sai kiểu | Từ chối sau readObject, không publish |
| Field null/sai độ dài | Validation reject |
| Enum/record version không hỗ trợ | Từ chối theo schema policy |
| File bị truncate | Báo corruption, không áp dụng default tùy tiện |
| File checksum sai | Từ chối trước publish |

Kiểm tra rằng filter được cài trước lần readObject() đầu tiên. Dùng test hook hoặc instrumentation để xác nhận class ngoài allowlist không đi vào bước sử dụng nghiệp vụ.

## 26. Kiểm thử giới hạn tài nguyên và failure handling

Kiểm thử thêm:

- File rỗng hoặc chỉ có serialization header.
- Header hợp lệ nhưng payload bị cắt.
- String rất dài.
- Collection có số phần tử vượt giới hạn nghiệp vụ.
- Nhiều tham chiếu lặp hoặc graph sâu.
- Nhiều object nhỏ tạo tổng references lớn.
- Filter từ chối giữa graph.
- Hết dung lượng khi ghi output migration.
- Process crash trước/sau publish.
- Hai tiến trình cùng thử migration một file.

Kết quả mong đợi:

- Không publish object hoặc file dở dang.
- File gốc vẫn còn nguyên khi migration chưa commit.
- Lỗi được phân loại, không biến thành dữ liệu mặc định.
- Bộ nhớ và CPU có giới hạn phù hợp.
- Retry không làm mất hoặc nhân đôi dữ liệu.

## 27. Logging và giám sát an toàn

Log nên ghi:

- File/store ID và generation.
- Format/schema version nếu đã xác minh.
- Root type dự kiến.
- Filter outcome và loại giới hạn bị vi phạm.
- Parser/runtime version.
- Kích thước file và số byte stream đã đọc.
- Transaction/migration ID.

Không log toàn bộ serialized bytes, object graph, credential hoặc dữ liệu cá nhân. Không ghi stack trace chứa dữ liệu nhạy cảm nếu exception message có thể chứa nội dung đầu vào.

Metric hữu ích:

- Số lần deserialize legacy.
- Số filter reject theo class/limit.
- Số file quá kích thước.
- Số validation failure.
- Thời gian deserialize và migration.
- Số file đã chuyển sang format mới.
- Số lần rollback/recovery.

Nhiều lần filter reject có thể cho thấy file hỏng, writer sai version hoặc hành vi dò tìm; cần điều tra nguồn thay vì nới allowlist ngay lập tức.

## 28. Checklist trước khi đọc object stream

- [ ] Xác định nguồn file và quyền ghi vào storage root.
- [ ] Chỉ dùng native serialization cho dữ liệu legacy đã có lý do rõ ràng.
- [ ] Ưu tiên schema format và DTO tường minh cho dữ liệu mới.
- [ ] Giới hạn file bytes trước khi tạo ObjectInputStream.
- [ ] Mở nguồn ổn định qua cùng file handle; dùng lock/generation nếu có writer.
- [ ] Cài ObjectInputFilter trước readObject().
- [ ] Allowlist đúng lớp cần thiết; từ chối mặc định lớp khác.
- [ ] Đặt max depth, references, stream bytes và array length.
- [ ] Tránh lớp có custom serialization hooks không cần thiết.
- [ ] Kiểm tra root type sau deserialize.
- [ ] Validate field, length, enum và invariant nghiệp vụ.
- [ ] Không publish object trước khi toàn bộ validation hoàn tất.
- [ ] Không tải class theo tên lấy từ file.
- [ ] Giữ file nguồn nếu parse/filter/validation thất bại.
- [ ] Có migration và atomic publish sang format mới.
- [ ] Kiểm thử lớp lạ, graph lớn, file hỏng và crash.

Giải tuần tự đối tượng Java là thao tác xử lý dữ liệu có thể kích hoạt logic của nhiều lớp trong runtime. Khi nguồn file không được tin cậy, hãy ưu tiên định dạng có schema; nếu phải hỗ trợ native serialization, giới hạn file và object graph, allowlist lớp chính xác bằng ObjectInputFilter trước readObject(), rồi validate DTO trước khi sử dụng. Filter là một lớp phòng vệ quan trọng, nhưng tính an toàn cuối cùng vẫn phụ thuộc vào lớp được cho phép, format, quyền truy cập file và quy trình migration/recovery.
