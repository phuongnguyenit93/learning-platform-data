# Tái hiện lỗi chia sẻ tham chiếu và thiết kế biện pháp kiểm soát

Trong capstone này, bạn xây dựng một kho giỏ hàng bằng Spring Data KeyValue và Map adapter. Mục tiêu là tái hiện một lỗi khó nhận ra: service đọc một entity, thay đổi object nhận được nhưng không gọi update; lần đọc sau vẫn thấy dữ liệu đã đổi. Nguyên nhân là adapter trong bộ nhớ đang giữ và trả về cùng một Java object reference.

Sau khi tái hiện, bạn thiết kế ranh giới kiểm soát để caller không thể vô tình sửa object đang được lưu. Bài thực hành cũng phân biệt lỗi chia sẻ tham chiếu với race condition khi nhiều luồng cùng cập nhật, vì hai vấn đề cần các biện pháp bảo vệ khác nhau.

## Bối cảnh và mục tiêu

Ứng dụng quản lý giỏ hàng. Một giỏ có nhiều dòng hàng; mỗi dòng chứa SKU và số lượng. Entity và các dòng hàng đều mutable để mô phỏng code nghiệp vụ phổ biến:

- Service tạo giỏ và lưu bằng KeyValueTemplate.
- Service đọc giỏ theo ID.
- Caller nhận object và sửa số lượng.
- Một luồng đọc khác thấy thay đổi dù caller chưa gọi thao tác lưu.

Kết quả mong muốn sau capstone:

1. Hiểu được vì sao Map adapter có thể trả lại cùng object reference đã lưu.
2. Viết test tái hiện lỗi bằng identity assertion và quan sát dữ liệu thay đổi.
3. Thiết kế deep copy ở cả ranh giới ghi và đọc.
4. Kiểm thử rằng thay đổi object bên ngoài không làm đổi dữ liệu trong kho.
5. Phân biệt aliasing với lost update và chọn cơ chế đồng bộ phù hợp.

## Mô hình dữ liệu

Giỏ hàng dùng keyspace riêng và ID làm key. Mỗi dòng hàng là object mutable lồng bên trong:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

import java.util.ArrayList;
import java.util.List;

@KeySpace("shopping-carts")
public class ShoppingCart {

    @Id
    private String id;

    private List<CartLine> lines = new ArrayList<>();

    protected ShoppingCart() {
    }

    public ShoppingCart(String id, List<CartLine> lines) {
        this.id = id;
        setLines(lines);
    }

    public ShoppingCart(ShoppingCart source) {
        this(source.id, source.lines);
    }

    public String getId() {
        return id;
    }

    public List<CartLine> getLines() {
        return lines;
    }

    public void setLines(List<CartLine> lines) {
        this.lines = new ArrayList<>();
        for (CartLine line : lines) {
            this.lines.add(new CartLine(line));
        }
    }
}
~~~

Lớp dòng hàng:

~~~java
public class CartLine {

    private String sku;
    private int quantity;

    protected CartLine() {
    }

    public CartLine(String sku, int quantity) {
        this.sku = sku;
        this.quantity = quantity;
    }

    public CartLine(CartLine source) {
        this(source.sku, source.quantity);
    }

    public String getSku() {
        return sku;
    }

    public int getQuantity() {
        return quantity;
    }

    public void setQuantity(int quantity) {
        this.quantity = quantity;
    }
}
~~~

Constructor sao chép của ShoppingCart tạo list mới và tạo CartLine mới cho từng phần tử. Đây là deep copy đối với object graph hiện tại. Nếu chỉ viết new ArrayList<>(source.getLines()), list sẽ mới nhưng từng CartLine bên trong vẫn là object cũ; thay quantity vẫn làm thay đổi object được chia sẻ.

## Cấu hình Map adapter và KeyValueTemplate

Tạo adapter và template:

~~~java
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.SpelQueryEngine;
import org.springframework.data.map.MapKeyValueAdapter;

@Configuration
public class KeyValueConfiguration {

    @Bean
    KeyValueAdapter keyValueAdapter() {
        return new MapKeyValueAdapter(
                ConcurrentHashMap.class,
                new SpelQueryEngine()
        );
    }

    @Bean
    KeyValueOperations keyValueTemplate(KeyValueAdapter adapter) {
        return new KeyValueTemplate(adapter);
    }
}
~~~

ConcurrentHashMap bảo vệ cấu trúc Map theo hợp đồng của nó. Điều đó không đồng nghĩa object ShoppingCart hoặc CartLine được tự động sao chép, immutable hay thread-safe. Phần còn lại của bài sẽ dùng KeyValueOperations để nhìn rõ ranh giới giữa kho và object Java.

Với ShoppingCart có @Id và @KeySpace, thao tác insert(entity) lấy ID và keyspace từ mapping metadata. Khi đọc bằng findById(id, ShoppingCart.class), template dùng kiểu entity để xác định keyspace và chuyển thao tác xuống adapter.

## Tái hiện lỗi chia sẻ tham chiếu

Map adapter giữ object Java trong Map. Khi put lưu một object mutable và get trả lại value đó, hai biến ở caller và adapter cùng trỏ tới một instance. Hãy viết test sau:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;

import java.util.List;
import java.util.concurrent.ConcurrentHashMap;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.SpelQueryEngine;
import org.springframework.data.map.MapKeyValueAdapter;

class SharedReferenceTest {

    private KeyValueOperations operations;

    @BeforeEach
    void setUp() {
        KeyValueAdapter adapter = new MapKeyValueAdapter(
                ConcurrentHashMap.class,
                new SpelQueryEngine()
        );
        operations = new KeyValueTemplate(adapter);
    }

    @Test
    void mutationOfLoadedObjectChangesStoredValueWithoutUpdate() {
        ShoppingCart original = new ShoppingCart(
                "C-100",
                List.of(new CartLine("SKU-1", 2))
        );

        operations.insert(original);

        ShoppingCart loaded =
                operations.findById("C-100", ShoppingCart.class);

        assertSame(original, loaded);

        loaded.getLines().get(0).setQuantity(99);

        ShoppingCart loadedAgain =
                operations.findById("C-100", ShoppingCart.class);

        assertEquals(99, loadedAgain.getLines().get(0).getQuantity());
        assertSame(loaded, loadedAgain);
    }
}
~~~

Test xác nhận hai điều:

- assertSame cho thấy lần đọc trả đúng instance đã được insert.
- Thay đổi CartLine trên object đã đọc làm lần đọc sau thấy quantity mới dù không có lệnh update.

Đây là aliasing (nhiều nơi giữ tham chiếu tới cùng object). Nó có thể xảy ra ngay cả khi chỉ có một luồng. Không cần có hai thread để tái hiện lỗi.

Hãy chạy test và quan sát rằng nó PASS khi Map adapter trong phiên bản đang dùng giữ trực tiếp object reference. Nếu adapter khác serialize, deserialize hoặc copy value, identity assertion có thể khác; khi đó hành vi phải được xác minh theo hợp đồng của adapter đó.

## Nhận diện bẫy shallow copy

Một cách sửa chưa đủ là chỉ sao chép collection:

~~~java
List<CartLine> copiedLines =
        new ArrayList<>(source.getLines());
~~~

List mới chỉ chứa các tham chiếu cũ. Hai list vẫn trỏ đến cùng các CartLine. Đoạn kiểm tra sau sẽ cho thấy vấn đề:

~~~java
CartLine originalLine = source.getLines().get(0);
List<CartLine> copiedLines = new ArrayList<>(source.getLines());

copiedLines.get(0).setQuantity(50);

assertEquals(50, originalLine.getQuantity());
~~~

Deep copy cần sao chép từng object mutable bên trong. Nếu object graph có thêm địa chỉ, khuyến mãi hoặc metadata mutable, phải quyết định sao chép sâu các thành phần đó nữa. Một copy constructor chỉ đúng khi nó bao phủ toàn bộ phần mutable mà caller có thể truy cập.

## Thiết kế ranh giới sao chép ở service

Tạo service không để object được lưu trữ thoát trực tiếp ra ngoài. Service sao chép khi ghi vào kho và sao chép khi trả dữ liệu cho caller:

~~~java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class ShoppingCartService {

    private final KeyValueOperations operations;

    public ShoppingCartService(KeyValueOperations operations) {
        this.operations = operations;
    }

    public void create(ShoppingCart cart) {
        operations.insert(new ShoppingCart(cart));
    }

    public ShoppingCart findById(String id) {
        ShoppingCart stored =
                operations.findById(id, ShoppingCart.class);

        return stored == null ? null : new ShoppingCart(stored);
    }

    public void update(ShoppingCart cart) {
        operations.update(new ShoppingCart(cart));
    }
}
~~~

Sao chép ở cả hai chiều là cần thiết:

- Khi ghi: nếu lưu trực tiếp input, caller vẫn giữ tham chiếu tới object trong Map và có thể sửa dữ liệu sau khi create/update kết thúc.
- Khi đọc: nếu trả trực tiếp object lấy từ Map, caller có thể sửa dữ liệu đang lưu mà không đi qua service.
- Khi có object lồng nhau: copy phải sâu tới mọi thành phần mutable có thể được truy cập.

Trong thiết kế này, mọi truy cập nghiệp vụ phải đi qua ShoppingCartService. Nếu code khác vẫn inject KeyValueOperations và sửa entity trực tiếp, nó có thể bỏ qua ranh giới sao chép.

## Kiểm thử biện pháp kiểm soát

Test dưới đây xác nhận cả thay đổi trên input sau khi ghi lẫn thay đổi trên object sau khi đọc đều không tác động tới value trong Map:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotSame;

import java.util.List;
import java.util.concurrent.ConcurrentHashMap;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.SpelQueryEngine;
import org.springframework.data.map.MapKeyValueAdapter;

class DefensiveCopyTest {

    private KeyValueOperations operations;
    private ShoppingCartService service;

    @BeforeEach
    void setUp() {
        KeyValueAdapter adapter = new MapKeyValueAdapter(
                ConcurrentHashMap.class,
                new SpelQueryEngine()
        );
        operations = new KeyValueTemplate(adapter);
        service = new ShoppingCartService(operations);
    }

    @Test
    void callerCannotMutateStoredValueThroughInputOrReadResult() {
        ShoppingCart input = new ShoppingCart(
                "C-200",
                List.of(new CartLine("SKU-2", 2))
        );

        service.create(input);
        input.getLines().get(0).setQuantity(70);

        ShoppingCart firstRead = service.findById("C-200");
        assertEquals(2, firstRead.getLines().get(0).getQuantity());

        ShoppingCart secondRead = service.findById("C-200");
        assertNotSame(firstRead, secondRead);
        assertNotSame(firstRead.getLines().get(0), secondRead.getLines().get(0));

        firstRead.getLines().get(0).setQuantity(80);

        ShoppingCart thirdRead = service.findById("C-200");
        assertEquals(2, thirdRead.getLines().get(0).getQuantity());
    }

    @Test
    void explicitUpdatePersistsCopiedValue() {
        service.create(new ShoppingCart(
                "C-201",
                List.of(new CartLine("SKU-3", 1))
        ));

        ShoppingCart changed = service.findById("C-201");
        changed.getLines().get(0).setQuantity(5);
        service.update(changed);

        assertEquals(
                5,
                service.findById("C-201").getLines().get(0).getQuantity()
        );
    }
}
~~~

Kết quả mong đợi:

| Thao tác | Giá trị trong kho |
|---|---:|
| Tạo cart với quantity = 2 | 2 |
| Sửa input caller thành 70 sau create | 2 |
| Đọc cart, sửa kết quả thành 80 | 2 |
| Gọi service.update với quantity = 5 | 5 |

Thay đổi chỉ được lưu khi caller gọi API ghi rõ ràng. Đây là hợp đồng dễ dự đoán hơn cho domain mutable.

## Biện pháp thay thế: dùng object immutable

Nếu domain phù hợp, immutable object làm giảm mạnh nguy cơ aliasing. Ví dụ một CartLine có thể là record:

~~~java
public record CartLine(String sku, int quantity) {

    public CartLine {
        if (quantity < 0) {
            throw new IllegalArgumentException("quantity must not be negative");
        }
    }
}
~~~

Record chỉ immutable ở mức shallow. Nếu một record chứa List mutable hoặc object mutable, caller vẫn có thể thay đổi object bên trong. Dùng List.copyOf để bảo vệ cấu trúc list, đồng thời bảo đảm các phần tử cũng immutable hoặc được copy sâu trước khi lưu.

Với object immutable, cập nhật tạo instance mới thay vì sửa field. Điều này giúp nhiều thành phần có thể chia sẻ cùng instance an toàn hơn, nhưng không tự giải quyết lost update nếu hai luồng cùng đọc một phiên bản rồi ghi hai instance mới.

## Phân biệt chia sẻ tham chiếu và lost update

Hai lỗi có thể xuất hiện cùng nhau nhưng khác bản chất:

| Vấn đề | Cách tái hiện | Biện pháp chính |
|---|---|---|
| Chia sẻ tham chiếu (aliasing) | Một caller sửa object đã đọc; lần đọc sau thấy đổi dù không update | Immutable value hoặc deep copy ở read/write boundary |
| Lost update | Hai luồng cùng đọc một snapshot rồi ghi hai kết quả mới; lần ghi sau ghi đè lần trước | Lock, atomic update hoặc optimistic concurrency được backend hỗ trợ |
| Data race trên field | Nhiều luồng cùng sửa field mutable trên cùng instance | Không chia sẻ mutable object; đồng bộ hoặc immutable |
| Ghi qua nhiều instance | Hai JVM cùng cập nhật một key nhưng lock cục bộ riêng | Distributed lock, compare-and-set hoặc transaction backend |

ConcurrentHashMap bảo vệ thao tác trên cấu trúc Map. Nó không tự bảo vệ field quantity trong CartLine và không biến chuỗi findById, sửa object, update thành một thao tác nguyên tử.

## Kiểm soát cập nhật đồng thời trong một JVM

Sau khi tạo copy boundary, nếu nhiều request vẫn có thể cùng cập nhật một cart, cần đồng bộ read-modify-write. Ví dụ dùng striped locks để khóa theo ID trong một tiến trình:

~~~java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;
import java.util.stream.IntStream;

import org.springframework.data.keyvalue.core.KeyValueOperations;

public class LockedShoppingCartService {

    private final KeyValueOperations operations;

    private final Lock[] locks = IntStream.range(0, 64)
            .mapToObj(index -> new ReentrantLock())
            .toArray(Lock[]::new);

    public LockedShoppingCartService(KeyValueOperations operations) {
        this.operations = operations;
    }

    public void changeFirstLineQuantity(String cartId, int quantity) {
        Lock lock = locks[Math.floorMod(cartId.hashCode(), locks.length)];
        lock.lock();

        try {
            ShoppingCart stored =
                    operations.findById(cartId, ShoppingCart.class);

            if (stored == null) {
                throw new IllegalArgumentException("Cart not found: " + cartId);
            }

            ShoppingCart changed = new ShoppingCart(stored);
            changed.getLines().get(0).setQuantity(quantity);
            operations.update(changed);
        } finally {
            lock.unlock();
        }
    }
}
~~~

Lock bao trùm toàn bộ chuỗi đọc, copy, sửa và ghi. Striped lock cho phép các cart khác nhau chạy song song phần lớn thời gian, nhưng một số ID có thể dùng chung stripe. Mọi writer trong tiến trình phải tuân theo cùng cơ chế này; một đường ghi trực tiếp qua repository hoặc operations sẽ bỏ qua lock.

Lock trong JVM không phối hợp giữa nhiều replica. Khi ứng dụng chạy nhiều instance, cần backend cung cấp conditional write/CAS, transaction hoặc distributed lock phù hợp. Chỉ thêm @Version vào entity cũng không đủ nếu adapter không thực thi optimistic locking theo cách nguyên tử.

## Thiết kế adapter có copy boundary

Nếu muốn mọi caller của KeyValueOperations đều nhận semantics copy, có thể đặt copy/serialization boundary ở adapter tùy chỉnh:

- put: lưu một representation độc lập với object đầu vào.
- get: trả một object mới hoặc deserialize value thành object mới.
- getAllOf/entries: không để lộ các mutable reference nội bộ.
- update: thay value bằng representation mới theo chính sách đồng bộ.

Adapter kiểu này phải áp dụng nhất quán cho mọi đường đọc và ghi. Chỉ copy trong get nhưng không copy trong put vẫn cho phép caller sửa input sau khi lưu. Chỉ copy ở put nhưng trả reference nội bộ khi đọc vẫn để lộ aliasing.

Serialization/deserialization có thể tạo ranh giới tham chiếu rõ ràng, nhưng tăng chi phí CPU và allocation. Cần kiểm tra kiểu dữ liệu được hỗ trợ, schema/versioning, xử lý lỗi và hiệu năng trước khi chọn cách này.

## Bài tập mở rộng

Sau khi hai test chính hoạt động, hãy thực hiện các thay đổi sau:

1. Thêm một nested mutable object thứ hai, ví dụ Discount, rồi chứng minh shallow copy vẫn để lọt aliasing.
2. Viết copy constructor sâu cho Discount và thêm assertion identity cho từng object lồng.
3. Thử thay CartLine bằng record và kiểm tra list cùng các phần tử có thực sự immutable không.
4. Tạo hai thread cùng cập nhật một cart và dùng CountDownLatch để ép chúng đọc cùng trạng thái trước khi ghi.
5. So sánh kết quả khi không có lock và khi mọi writer dùng cùng striped lock.
6. Thử gọi operations trực tiếp từ một service khác để xác nhận nó có thể bỏ qua copy boundary hoặc lock.
7. Đo allocation khi deep copy một cart có nhiều dòng; so sánh với cách serialize/deserialize nếu có adapter thử nghiệm.

## Tiêu chí nghiệm thu

Capstone đạt yêu cầu khi:

- Test đầu tiên chứng minh Map adapter trả cùng object reference trong cấu hình đang dùng.
- Thay đổi object lấy từ adapter làm thay đổi value được đọc lại mà không cần update.
- Test copy boundary chứng minh sửa input sau create không làm đổi dữ liệu lưu.
- Test copy boundary chứng minh sửa object đã đọc không làm đổi dữ liệu lưu.
- Copy constructor tạo bản sao sâu cho mọi phần mutable được expose.
- Gọi update tường minh lưu được trạng thái mới.
- Bài viết phân biệt aliasing, data race và lost update.
- Cơ chế lock nêu rõ phạm vi một JVM và giới hạn khi có nhiều instance.
- Không coi ConcurrentHashMap hoặc @Version là bảo đảm nguyên tử cho mọi adapter.

## Kết luận

Map adapter có thể lưu trực tiếp object reference, vì vậy caller và kho có thể cùng nhìn vào một instance mutable. Thay đổi qua reference đó làm dữ liệu đổi ngay cả khi không gọi update. Capstone tái hiện hành vi bằng assertSame, sau đó kiểm soát bằng deep copy ở cả lúc ghi và lúc đọc hoặc dùng object immutable thực sự. Khi có nhiều luồng, tiếp tục xử lý lost update bằng lock hoặc cơ chế nguyên tử do backend hỗ trợ; copy object chỉ giải quyết aliasing, không tự tuần tự hóa các cập nhật cạnh tranh.
